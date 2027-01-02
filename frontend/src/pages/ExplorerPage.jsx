import { WorkspacePageHeader } from '@/components/WorkspacePageHeader.jsx';
import { useGroupedRun } from '@/features/experiments/experimentContext.js';
import { PartialPageNotice } from '@/components/PartialPageNotice.jsx';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRunSelection } from '@/hooks/useRunSelection.js';
import { useApiClient } from '@/hooks/useApiClient.js';
import { createLatestRequestGuard } from '@/services/apiClient.js';
import { ApiClientError, isAbortError } from '@/services/apiErrors.js';
import { parseBboxInput } from '@/maps/coordinates.js';
import { ObservationMap } from '@/maps/ObservationMap.jsx';
import { ObservationInspector } from '@/features/explorer/ObservationInspector.jsx';
import { AssociationsPanel } from '@/features/explorer/AssociationsPanel.jsx';
import { DispositionsPanel } from '@/features/explorer/DispositionsPanel.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { EmptyState } from '@/components/EmptyState.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { InstrumentGlyph } from '@/components/InstrumentGlyph.jsx';
import { PaginationControls } from '@/components/PaginationControls.jsx';
import { CatalogControls } from '@/components/CatalogControls.jsx';
import { usePagedCatalog } from '@/hooks/usePagedCatalog.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import {
  formatAcquisitionTime,
  formatFrpMeasurement,
  formatNativeConfidence,
  shortId,
} from '@/utils/formatters.js';

const REGION_BOUNDS = [
  { label: 'Global', bounds: '-180,-90,180,90' },
  { label: 'Americas', bounds: '-170,-60,-30,85' },
  { label: 'Africa and Europe', bounds: '-30,-40,65,75' },
  { label: 'Asia and Pacific (crosses the antimeridian)', bounds: '65,-55,-125,75' },
];

const SYNTHETIC_QUERY_FORM = {
  dataset_id: 'dataset:synthetic-006',
  instrument: '',
  platform: '',
  acquired_from: '2000-01-01T00:00:00Z',
  acquired_to: '2000-01-01T00:01:00Z',
  bboxText: '',
  geometry: '',
  limit: '2',
  nativeConfidencePreset: false,
};

const LIVE_INITIAL_FORM = {
  dataset_id: null,
  instrument: '',
  platform: '',
  acquired_from: '',
  acquired_to: '',
  bboxText: '',
  geometry: '',
  limit: '50',
  nativeConfidencePreset: false,
};

const INSPECTOR_TABS = [
  { id: 'observation', tabId: 'tab-observation', panelId: 'tabpanel-observation' },
  { id: 'associations', tabId: 'tab-associations', panelId: 'tabpanel-associations' },
  { id: 'dispositions', tabId: 'tab-dispositions', panelId: 'tabpanel-dispositions' },
];

function buildApiQueryFromForm(form) {
  if (!form.dataset_id) {
    return { query: null, validationError: 'Select an accessible dataset revision first.', parsedBbox: null };
  }
  const query = {
    dataset_id: form.dataset_id,
  };
  if (form.instrument) query.instrument = form.instrument;
  if (form.platform) query.platform = form.platform;
  if (form.acquired_from) query.acquired_from = form.acquired_from;
  if (form.acquired_to) query.acquired_to = form.acquired_to;
  if (form.geometry) query.geometry = form.geometry;
  if (form.limit) {
    const parsedLimit = Number(form.limit);
    if (!Number.isInteger(parsedLimit) || parsedLimit < 1 || parsedLimit > 200) {
      return { query: null, validationError: 'Page limit must be an integer between 1 and 200.', parsedBbox: null };
    }
    query.limit = parsedLimit;
  }

  const parsedBbox = parseBboxInput(form.bboxText);
  if (parsedBbox.error) {
    return { query: null, validationError: parsedBbox.error, parsedBbox };
  }
  if (parsedBbox.bbox) {
    query.bbox = parsedBbox.bbox;
  }

  if (form.nativeConfidencePreset) {
    query.descriptor_id =
      'descriptor:3257d997e40cefb08f26cabc7c0d18ac8910389fd8079c0eb1db1f8c1b8def10';
    query.native_confidence = {
      descriptor_id:
        'descriptor:3257d997e40cefb08f26cabc7c0d18ac8910389fd8079c0eb1db1f8c1b8def10',
      scheme: 'fixture-modis',
      operator: 'AT_LEAST',
      value: 20,
    };
  }

  return { query, validationError: null, parsedBbox };
}

export function ExplorerPage() {
  const { client, isSynthetic, scenarioId } = useApiClient();
  const { runId: activeOverlayRunId, draftId: overlayRunDraft, blocked: overlayBlocked,
    selectRun: selectOverlay, discoveryId } = useRunSelection();
  const groupedRun = useGroupedRun();
  const transportScope = client.scopeKey;

  const [queryGuard] = useState(() => createLatestRequestGuard());
  const tabRefs = useRef({});

  const scenario = isSynthetic ? scenarioId : null;
  const datasets = usePagedCatalog(client, 'listDatasets', scenario);
  const products = usePagedCatalog(client, 'listProducts', scenario);
  const productsByDescriptor = useMemo(() => Object.fromEntries(
    products.items.map((product) => [product.descriptor_id, product])
  ), [products.items]);

  const initialLiveDatasetId = !isSynthetic ? groupedRun?.datasetId ?? datasets.items[0]?.id : null;
  const initialLiveQuery = useMemo(() => initialLiveDatasetId
    ? buildApiQueryFromForm({ ...LIVE_INITIAL_FORM, dataset_id: initialLiveDatasetId }).query : null,
  [initialLiveDatasetId]);
  const [draftForm, setForm] = useState(() => isSynthetic ? SYNTHETIC_QUERY_FORM : LIVE_INITIAL_FORM);
  // Only the initial live form can adopt a default revision. A blank choice stays blank.
  const chosenDatasetId = draftForm.dataset_id ?? initialLiveDatasetId;
  const selectedDatasetId = datasets.items.find(({ id }) => id === chosenDatasetId)?.id ?? '';
  const form = { ...draftForm, dataset_id: selectedDatasetId };
  const [{ query, generation }, setObservationQuery] = useState(() => ({
    query: isSynthetic ? buildApiQueryFromForm(SYNTHETIC_QUERY_FORM).query : null,
    generation: 0,
  }));
  const requestedQuery = generation === 0 && !isSynthetic ? initialLiveQuery : query;
  const activeApiQuery = datasets.items.some(({ id }) => id === requestedQuery?.dataset_id)
    ? requestedQuery : null;
  const startFirstPage = useCallback((query) => {
    queryGuard.abort();
    setSelectedObsId(null);
    setObservationQuery((previous) => ({ query, generation: previous.generation + 1 }));
  }, [queryGuard]);
  const [formError, setFormError] = useState(null);

  const activeDatasetId = activeApiQuery?.dataset_id || '';
  const queryScopeKey = `${transportScope}::${activeApiQuery ? JSON.stringify(activeApiQuery) : 'NONE'}`;
  const pageScopeKey = `${queryScopeKey}::${generation}`;

  const [datasetDetailState, setDatasetDetailState] = useState({
    scopeKey: `${transportScope}::${activeDatasetId}`,
    detail: null,
  });

  const [obsPageState, setObsPageState] = useState({
    scopeKey: pageScopeKey,
    items: [],
    pageItemCount: null,
    nextCursor: null,
    pageNumber: 1,
    loading: Boolean(activeApiQuery),
    error: null,
  });

  const [selectedObsId, setSelectedObsId] = useState(null);
  const detailScopeKey = `${transportScope}::${activeDatasetId}::${selectedObsId || ''}`;
  const [obsDetailState, setObsDetailState] = useState({
    scopeKey: detailScopeKey,
    detail: null,
    loading: false,
    error: null,
  });

  // Key geometry cache by `${transportScope}::${datasetId}::${observationId}` (never obsId alone)
  const [geometriesByScopedKey, setGeometriesByScopedKey] = useState({});

  const overlayScopeKey = `${transportScope}::${activeDatasetId}::${activeOverlayRunId}::${discoveryId ?? ''}`;
  const [overlayState, setOverlayState] = useState({
    scopeKey: overlayScopeKey,
    associations: [],
    assocLoading: false,
    assocError: null,
    dispositions: [],
    dispLoading: false,
    dispError: null,
    compatibilityError: null,
  });

  const [activeTab, setActiveTab] = useState('observation');
  const [displayFilters, setDisplayFilters] = useState({
    showModis: true,
    showViirs: true,
    observations: true,
    geometries: true,
    associations: true,
  });

  // Load dataset detail scoped to (transportScope, activeDatasetId)
  useEffect(() => {
    if (!activeDatasetId) return undefined;
    let active = true;
    const controller = new AbortController();
    const targetScope = `${transportScope}::${activeDatasetId}`;

    client
      .getDataset(activeDatasetId, { signal: controller.signal })
      .then((detail) => {
        if (active && !controller.signal.aborted) {
          setDatasetDetailState({ scopeKey: targetScope, detail: detail.item.id === activeDatasetId ? detail : null });
        }
      })
      .catch(() => {
        if (active && !controller.signal.aborted) {
          setDatasetDetailState({ scopeKey: targetScope, detail: null });
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [client, activeDatasetId, transportScope]);

  // Load run overlays only after verifying run/dataset compatibility
  useEffect(() => {
    if (!activeOverlayRunId || !activeDatasetId) return undefined;
    let active = true;
    const controller = new AbortController();
    const targetScope = overlayScopeKey;

    async function loadOverlays() {
      setOverlayState({
        scopeKey: targetScope,
        associations: [],
        assocLoading: true,
        assocError: null,
        dispositions: [],
        dispLoading: true,
        dispError: null,
        compatibilityError: null,
      });

      try {
        const runView = await client.getRun(activeOverlayRunId, { signal: controller.signal });
        if (!active || controller.signal.aborted) return;

        if (runView.dataset_id !== activeDatasetId) {
          setOverlayState({
            scopeKey: targetScope,
            associations: [],
            assocLoading: false,
            assocError: null,
            dispositions: [],
            dispLoading: false,
            dispError: null,
            compatibilityError: `Run ${activeOverlayRunId} targets dataset "${runView.dataset_id}", which does not match active dataset "${activeDatasetId}".`,
          });
          return;
        }
      } catch (err) {
        if (active && !isAbortError(err) && !controller.signal.aborted) {
          setOverlayState({
            scopeKey: targetScope,
            associations: [],
            assocLoading: false,
            assocError: err,
            dispositions: [],
            dispLoading: false,
            dispError: err,
            compatibilityError: null,
          });
        }
        return;
      }

      const [edgeResult, dispResult] = await Promise.allSettled([
        client.listAssociations(activeOverlayRunId, {}, { signal: controller.signal }),
        client.listDispositions(activeOverlayRunId, {}, { signal: controller.signal }),
      ]);

      if (!active || controller.signal.aborted) return;

      const assocOk = edgeResult.status === 'fulfilled';
      const dispOk = dispResult.status === 'fulfilled';

      if (
        (!assocOk && isAbortError(edgeResult.reason)) ||
        (!dispOk && isAbortError(dispResult.reason))
      ) {
        return;
      }

      setOverlayState({
        scopeKey: targetScope,
        associations: assocOk ? edgeResult.value.items || [] : [],
        associationCursor: assocOk ? edgeResult.value.next_cursor : null,
        assocLoading: false,
        assocError: assocOk ? null : edgeResult.reason,
        dispositions: dispOk ? dispResult.value.items || [] : [],
        dispositionCursor: dispOk ? dispResult.value.next_cursor : null,
        dispLoading: false,
        dispError: dispOk ? null : dispResult.reason,
        compatibilityError: null,
      });
    }

    loadOverlays();
    return () => {
      active = false;
      controller.abort();
    };
  }, [client, activeOverlayRunId, activeDatasetId, overlayScopeKey]);

  // Each first-page refresh owns a new generation, including an identical query.
  useEffect(() => {
    if (!activeApiQuery) return undefined;
    let active = true;
    const { seq, signal, isCurrent } = queryGuard.next();
    const targetScope = pageScopeKey;

    client
      .listObservations(activeApiQuery, { signal })
      .then((page) => {
        if (!active || !isCurrent(seq)) return;
        setObsPageState({
          scopeKey: targetScope,
          items: page.items || [],
          pageItemCount: page.items.length,
          nextCursor: page.next_cursor ?? null,
          pageNumber: 1,
          loading: false,
          error: null,
        });
        setSelectedObsId(page.items?.[0]?.observation_id ?? null);
      })
      .catch((err) => {
        if (active && !isAbortError(err) && isCurrent(seq)) {
          setObsPageState({
            scopeKey: targetScope,
            items: [],
            pageItemCount: null,
            nextCursor: null,
            pageNumber: 1,
            loading: false,
            error: err,
          });
          setSelectedObsId(null);
        }
      });

    return () => {
      active = false;
      queryGuard.abort();
    };
  }, [client, queryGuard, activeApiQuery, pageScopeKey]);

  // Fetch observation detail scoped to (transportScope, activeDatasetId, selectedObsId)
  useEffect(() => {
    if (!selectedObsId || !activeDatasetId) return undefined;

    let active = true;
    const controller = new AbortController();
    const targetScope = detailScopeKey;

    client
      .getObservation(selectedObsId, activeDatasetId, { signal: controller.signal })
      .then((detail) => {
        if (!active || controller.signal.aborted) return;
        if (detail.observation.observation_id !== selectedObsId ||
            detail.source_record.record_id !== detail.observation.source_record_id ||
            (detail.geometry && detail.geometry.observation_id !== selectedObsId)) {
          throw new ApiClientError({
            code: 'OBSERVATION_IDENTITY_CONFLICT', message: 'Source detail does not match the selected observation.',
          });
        }
        setObsDetailState({
          scopeKey: targetScope,
          detail,
          loading: false,
          error: null,
        });
        if (detail.geometry) {
          const geomKey = `${transportScope}::${activeDatasetId}::${detail.observation.observation_id}`;
          setGeometriesByScopedKey((prev) => ({
            ...prev,
            [geomKey]: detail.geometry,
          }));
        }
      })
      .catch((err) => {
        if (!active || isAbortError(err) || controller.signal.aborted) return;
        setObsDetailState({
          scopeKey: targetScope,
          detail: null,
          loading: false,
          error: err,
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [client, selectedObsId, activeDatasetId, transportScope, detailScopeKey]);

  const effectiveObsPage =
    obsPageState.scopeKey === pageScopeKey
      ? obsPageState
      : {
          scopeKey: pageScopeKey,
          items: [],
          pageItemCount: null,
          nextCursor: null,
          pageNumber: 1,
          loading: Boolean(activeApiQuery),
          error: null,
        };

  const effectiveDatasetDetail =
    datasetDetailState.scopeKey === `${transportScope}::${activeDatasetId}`
      ? datasetDetailState.detail
      : null;

  const effectiveObsDetail =
    obsDetailState.scopeKey === detailScopeKey
      ? obsDetailState
      : {
          scopeKey: detailScopeKey,
          detail: null,
          loading: Boolean(selectedObsId && activeDatasetId),
          error: null,
        };

  const effectiveOverlay =
    activeOverlayRunId && activeDatasetId && overlayState.scopeKey === overlayScopeKey
      ? overlayState
      : {
          scopeKey: overlayScopeKey,
          associations: [],
          assocLoading: false,
          assocError: null,
          dispositions: [],
          dispLoading: false,
          dispError: null,
          compatibilityError: null,
        };

  const activeGeometriesByObsId = useMemo(() => {
    if (!activeDatasetId) return {};
    const prefix = `${transportScope}::${activeDatasetId}::`;
    const result = {};
    for (const [k, geom] of Object.entries(geometriesByScopedKey)) {
      if (k.startsWith(prefix)) {
        result[k.slice(prefix.length)] = geom;
      }
    }
    return result;
  }, [geometriesByScopedKey, transportScope, activeDatasetId]);

  function handleApplyQuery(e) {
    e.preventDefault();
    const { query, validationError } = buildApiQueryFromForm(form);
    if (validationError) {
      setFormError(validationError);
      return;
    }
    setFormError(null);
    startFirstPage(query);
  }

  function restartDatasetCatalog() {
    setForm((form) => ({ ...form, dataset_id: '' }));
    setFormError(null);
    startFirstPage(null);
    datasets.restart();
  }

  function applyFixturePreset(presetName) {
    if (!isSynthetic) return;
    let nextForm;
    if (presetName === 'default_paginated') {
      nextForm = { ...SYNTHETIC_QUERY_FORM };
    } else if (presetName === 'empty_antimeridian_bbox') {
      nextForm = {
        ...SYNTHETIC_QUERY_FORM,
        acquired_from: '',
        acquired_to: '',
        limit: '',
        bboxText: '179,-1,-179,1',
      };
    } else if (presetName === 'unsupported_confidence') {
      nextForm = {
        ...SYNTHETIC_QUERY_FORM,
        acquired_from: '',
        acquired_to: '',
        limit: '',
        bboxText: '',
        nativeConfidencePreset: true,
      };
    } else {
      return;
    }
    setForm(nextForm);
    setFormError(null);
    startFirstPage(buildApiQueryFromForm(nextForm).query);
  }

  const handleNextPage = useCallback(async () => {
    if (!activeApiQuery || !effectiveObsPage.nextCursor || effectiveObsPage.loading) return;
    const cursorToUse = effectiveObsPage.nextCursor;
    const targetScope = pageScopeKey;
    const nextPageNumber = effectiveObsPage.pageNumber + 1;
    const { seq, signal, isCurrent } = queryGuard.next();

    setObsPageState((prev) => ({
      ...prev,
      scopeKey: targetScope,
      loading: true,
      error: null,
    }));

    try {
      const page = await client.listObservations(
        { ...activeApiQuery, cursor: cursorToUse },
        { signal }
      );
      if (!isCurrent(seq)) return;
      setObsPageState((prev) => {
        if (prev.scopeKey !== targetScope) return prev;
        return {
          scopeKey: targetScope,
          items: [...prev.items, ...(page.items || [])],
          pageItemCount: page.items.length,
          nextCursor: page.next_cursor ?? null,
          pageNumber: nextPageNumber,
          loading: false,
          error: null,
        };
      });
    } catch (err) {
      if (!isAbortError(err) && isCurrent(seq)) {
        setObsPageState((prev) =>
          prev.scopeKey === targetScope ? { ...prev, loading: false, error: err } : prev
        );
      }
    }
  }, [activeApiQuery, effectiveObsPage.nextCursor, effectiveObsPage.loading, effectiveObsPage.pageNumber, pageScopeKey, queryGuard, client]);

  function handleResetPages() {
    if (activeApiQuery) startFirstPage(activeApiQuery);
  }

  function handleTabKeyDown(e, currentIndex) {
    let nextIndex = null;
    if (e.key === 'ArrowRight') {
      nextIndex = (currentIndex + 1) % INSPECTOR_TABS.length;
    } else if (e.key === 'ArrowLeft') {
      nextIndex = (currentIndex - 1 + INSPECTOR_TABS.length) % INSPECTOR_TABS.length;
    } else if (e.key === 'Home') {
      nextIndex = 0;
    } else if (e.key === 'End') {
      nextIndex = INSPECTOR_TABS.length - 1;
    }
    if (nextIndex !== null) {
      e.preventDefault();
      const nextTab = INSPECTOR_TABS[nextIndex];
      setActiveTab(nextTab.id);
      tabRefs.current[nextTab.id]?.focus();
    }
  }

  const visibleObservations = useMemo(() => {
    return effectiveObsPage.items.filter((obs) => {
      const inst = productsByDescriptor[obs.descriptor_id]?.instrument;
      if (inst === 'MODIS' && !displayFilters.showModis) return false;
      if (inst === 'VIIRS' && !displayFilters.showViirs) return false;
      return true;
    });
  }, [
    effectiveObsPage.items,
    productsByDescriptor,
    displayFilters.showModis,
    displayFilters.showViirs,
  ]);

  const selectedObservation = useMemo(
    () => effectiveObsPage.items.find((o) => o.observation_id === selectedObsId) || null,
    [effectiveObsPage.items, selectedObsId]
  );

  const loadedCount = effectiveObsPage.items.length;
  const visibleCount = visibleObservations.length;
  const hasApiPage = effectiveObsPage.pageItemCount !== null;

  const selectedProduct = selectedObservation
    ? productsByDescriptor[selectedObservation.descriptor_id] || null
    : null;

  return (
    <div className="stack-md">
      <WorkspacePageHeader title="Fire Explorer"
        actions={<div className="row-wrap explorer-jumps">
          <a className="btn" href="#query-controls-heading" onClick={(event) => {
            event.preventDefault();
            document.getElementById('query-controls-heading')?.focus();
          }}>Filters</a>
          <a className="btn" href="#obs-table-heading" onClick={(event) => {
            event.preventDefault();
            document.getElementById('obs-table-heading')?.focus();
          }}>Observations</a>
        </div>}>
        Filter and inspect MODIS and VIIRS observations, geometry, and candidate associations.
      </WorkspacePageHeader>

      {products.nextCursor !== null || products.error ? (
        <CatalogControls catalog={products} label="product descriptors" />
      ) : null}

      <div className="explorer-workspace">
        <section className="panel stack-sm explorer-map-panel" aria-labelledby="map-section-heading">
          <div className="panel__header">
            <h3 id="map-section-heading" className="panel__title">
              Observation map (CRS84)
            </h3>
            <div className="row-wrap" role="group" aria-label="Display layer toggles">
              <label className="row-wrap" style={{ gap: '4px', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={displayFilters.showModis}
                  onChange={(e) =>
                    setDisplayFilters((d) => ({ ...d, showModis: e.target.checked }))
                  }
                />
                MODIS
              </label>
              <label className="row-wrap" style={{ gap: '4px', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={displayFilters.showViirs}
                  onChange={(e) =>
                    setDisplayFilters((d) => ({ ...d, showViirs: e.target.checked }))
                  }
                />
                VIIRS
              </label>
              <label className="row-wrap" style={{ gap: '4px', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={displayFilters.geometries}
                  onChange={(e) =>
                    setDisplayFilters((d) => ({ ...d, geometries: e.target.checked }))
                  }
                />
                Geometries
              </label>
              <label className="row-wrap" style={{ gap: '4px', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={displayFilters.associations}
                  onChange={(e) =>
                    setDisplayFilters((d) => ({ ...d, associations: e.target.checked }))
                  }
                />
                Candidate Edges
              </label>
            </div>
          </div>

          {datasets.items.find((dataset) => dataset.id === activeDatasetId)?.data_origin === 'SYNTHETIC' ? (
            <p className="field__hint">Synthetic dataset · Simulated observation positions.</p>
          ) : null}
          {displayFilters.associations ? (
            <PartialPageNotice cursor={effectiveOverlay.associationCursor} collection="Candidate associations" />
          ) : null}
          <ObservationMap
            observations={visibleObservations}
            productsByDescriptor={productsByDescriptor}
            geometriesByObsId={activeGeometriesByObsId}
            associations={effectiveOverlay.associations}
            selectedObservationId={selectedObsId}
            onSelectObservation={(id) => {
              setSelectedObsId(id);
              setActiveTab('observation');
            }}
            bboxFilter={activeApiQuery?.bbox || null}
            layerVisibility={displayFilters}
          />

          {(hasApiPage || effectiveObsPage.loading) && (
            <PaginationControls
              pageNumber={effectiveObsPage.pageNumber}
              nextCursor={effectiveObsPage.nextCursor}
              loading={effectiveObsPage.loading}
              pendingFirstPage={!hasApiPage}
              onNextPage={handleNextPage}
              onReset={handleResetPages}
            />
          )}
        </section>

        <aside className="panel stack-sm explorer-inspector" aria-label="Scientific inspection panel">
          <div role="tablist" aria-label="Inspection views" className="tabs">
            {INSPECTOR_TABS.map((tab, index) => {
              const isSelected = activeTab === tab.id;
              const label =
                tab.id === 'observation'
                  ? 'Observation Inspector'
                  : tab.id === 'associations'
                    ? `Associations (${effectiveOverlay.associations.length})`
                    : `Dispositions (${effectiveOverlay.dispositions.length})`;
              return (
                <button
                  key={tab.id}
                  ref={(el) => {
                    tabRefs.current[tab.id] = el;
                  }}
                  type="button"
                  role="tab"
                  id={tab.tabId}
                  tabIndex={isSelected ? 0 : -1}
                  aria-selected={isSelected}
                  aria-controls={tab.panelId}
                  className="tab-btn"
                  onClick={() => setActiveTab(tab.id)}
                  onKeyDown={(e) => handleTabKeyDown(e, index)}
                >
                  {label}
                </button>
              );
            })}
          </div>

          {activeTab === 'observation' ? (
            <div
              role="tabpanel"
              id="tabpanel-observation"
              aria-labelledby="tab-observation"
              tabIndex={0}
            >
              <ObservationInspector
                observation={selectedObservation}
                product={selectedProduct}
                detail={selectedObsId ? effectiveObsDetail.detail : null}
                detailLoading={selectedObsId ? effectiveObsDetail.loading : false}
                detailError={selectedObsId ? effectiveObsDetail.error : null}
              />
            </div>
          ) : null}

          {activeTab === 'associations' ? (
            <div
              role="tabpanel"
              id="tabpanel-associations"
              aria-labelledby="tab-associations"
              tabIndex={0}
            >
              <PartialPageNotice cursor={effectiveOverlay.associationCursor} collection="Candidate associations" />
              {!activeOverlayRunId ? (
                <p className="field__hint">
                  No overlay run selected. Enter an Association Overlay Run ID above to inspect
                  candidate edges.
                </p>
              ) : (
                <AssociationsPanel
                  associations={effectiveOverlay.associations}
                  loading={effectiveOverlay.assocLoading}
                  error={effectiveOverlay.assocError}
                  selectedObservationId={selectedObsId}
                  onSelectObservation={(id) => {
                    setSelectedObsId(id);
                    setActiveTab('observation');
                  }}
                />
              )}
            </div>
          ) : null}

          {activeTab === 'dispositions' ? (
            <div
              role="tabpanel"
              id="tabpanel-dispositions"
              aria-labelledby="tab-dispositions"
              tabIndex={0}
            >
              <PartialPageNotice cursor={effectiveOverlay.dispositionCursor} collection="Observation dispositions" />
              {!activeOverlayRunId ? (
                <p className="field__hint">
                  No overlay run selected. Enter an Association Overlay Run ID above to inspect
                  dispositions.
                </p>
              ) : (
                <DispositionsPanel
                  dispositions={effectiveOverlay.dispositions}
                  loading={effectiveOverlay.dispLoading}
                  error={effectiveOverlay.dispError}
                  selectedObservationId={selectedObsId}
                  onSelectObservation={(id) => {
                    setSelectedObsId(id);
                    setActiveTab('observation');
                  }}
                />
              )}
            </div>
          ) : null}
        </aside>

        {/* API query controls */}
        <section className="panel stack-sm explorer-query" aria-labelledby="query-controls-heading">
          <div className="panel__header">
            <h3 id="query-controls-heading" tabIndex={-1} className="panel__title">
              Observation filters
            </h3>
            {isSynthetic ? (
              <details className="technical-details explorer-fixtures">
                <summary>Fixture scenarios</summary>
                <div className="row-wrap">
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => applyFixturePreset('default_paginated')}
                >
                  Default 00:00–00:01Z (limit 2)
                </button>
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => applyFixturePreset('empty_antimeridian_bbox')}
                >
                  Empty antimeridian bbox
                </button>
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => applyFixturePreset('unsupported_confidence')}
                >
                  Unsupported confidence filter (422)
                </button>
                </div>
              </details>
            ) : null}
          </div>

          <form onSubmit={handleApplyQuery} className="stack-sm">
            <div className="form-grid">
              <div className="field">
                <label htmlFor="explorer-dataset">Dataset Revision</label>
                <select
                  id="explorer-dataset"
                  value={form.dataset_id}
                  onChange={(e) => setForm((f) => ({ ...f, dataset_id: e.target.value }))}
                  disabled={datasets.items.length === 0}
                >
                  {!selectedDatasetId && <option value="" disabled>Select a dataset revision</option>}
                  {datasets.items.map((ds) => (
                    <option key={ds.id} value={ds.id}>
                      {ds.label} ({ds.id})
                    </option>
                  ))}
                </select>
                <CatalogControls catalog={datasets} label="datasets" onRestart={restartDatasetCatalog} />
              </div>

              <div className="field explorer-instrument">
                <label htmlFor="explorer-instrument">Instrument (API query)</label>
                <select
                  id="explorer-instrument"
                  value={form.instrument}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, instrument: e.target.value, nativeConfidencePreset: false }))
                  }
                >
                  <option value="">Any instrument</option>
                  <option value="MODIS">MODIS</option>
                  <option value="VIIRS">VIIRS</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="explorer-acquired-from">Acquired From (UTC inclusive)</label>
                <input
                  id="explorer-acquired-from"
                  type="text"
                  value={form.acquired_from}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, acquired_from: e.target.value, nativeConfidencePreset: false }))
                  }
                  placeholder="2000-01-01T00:00:00Z"
                />
              </div>

              <div className="field">
                <label htmlFor="explorer-acquired-to">Acquired To (UTC exclusive)</label>
                <input
                  id="explorer-acquired-to"
                  type="text"
                  value={form.acquired_to}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, acquired_to: e.target.value, nativeConfidencePreset: false }))
                  }
                  placeholder="2000-01-01T00:01:00Z"
                />
              </div>

            </div>

            <details className="technical-details">
              <summary>Advanced query filters</summary>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="explorer-platform">Platform (API query)</label>
                  <select
                    id="explorer-platform"
                    value={form.platform}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, platform: e.target.value, nativeConfidencePreset: false }))
                    }
                  >
                    <option value="">Any platform</option>
                    <option value="TERRA">TERRA</option>
                    <option value="AQUA">AQUA</option>
                    <option value="SUOMI_NPP">SUOMI_NPP</option>
                    <option value="NOAA_20">NOAA_20</option>
                    <option value="NOAA_21">NOAA_21</option>
                  </select>
                </div>

                {!isSynthetic && (
                  <div className="field">
                    <label htmlFor="explorer-region">Study region bounds</label>
                    <select id="explorer-region" value={REGION_BOUNDS.some(({ bounds }) => bounds === form.bboxText) ? form.bboxText : ''}
                      aria-describedby="explorer-region-hint"
                      onChange={(event) => setForm((draft) => ({ ...draft, bboxText: event.target.value, nativeConfidencePreset: false }))}>
                      <option value="">Custom bounds or no region</option>
                      {REGION_BOUNDS.map(({ label, bounds }) => <option key={bounds} value={bounds}>{label}</option>)}
                    </select>
                    <span className="field__hint" id="explorer-region-hint">Presets fill rectangular query bounds. They do not define coverage.</span>
                  </div>
                )}
                <div className="field">
                  <label htmlFor="explorer-bbox">CRS84 BBox (west,south,east,north)</label>
                  <input
                    id="explorer-bbox"
                    type="text"
                    value={form.bboxText}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, bboxText: e.target.value, nativeConfidencePreset: false }))
                    }
                    placeholder="e.g. 179,-1,-179,1"
                  />
                </div>

                <div className="field">
                  <label htmlFor="explorer-geometry">Geometry Support (API query)</label>
                  <select
                    id="explorer-geometry"
                    value={form.geometry}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, geometry: e.target.value, nativeConfidencePreset: false }))
                    }
                  >
                    <option value="">Any geometry</option>
                    <option value="POINT_ONLY">POINT_ONLY</option>
                    <option value="FOOTPRINT_AVAILABLE">FOOTPRINT_AVAILABLE</option>
                    <option value="NONE">NONE</option>
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="explorer-limit">Page Limit (1–200)</label>
                  <input
                    id="explorer-limit"
                    type="number"
                    min="1"
                    max="200"
                    value={form.limit}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, limit: e.target.value, nativeConfidencePreset: false }))
                    }
                  />
                </div>
              </div>
            </details>

            <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
              <div className="field__hint">
                Display toggles filter only the loaded view and never alter scientific run configurations.
              </div>
              <button
                type="submit"
                className="btn btn--primary"
                disabled={!form.dataset_id}
              >
                Execute Observation Query
              </button>
            </div>
          </form>

          {/* Overlay Run selection (required in live mode because OpenAPI v1 has no listRuns operation) */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              selectOverlay(String(new FormData(e.currentTarget).get('runId')).trim());
            }}
            className="row-wrap"
            style={{ paddingTop: '6px', borderTop: '1px solid var(--border-subtle)' }}
          >
            <div className="field" style={{ flex: '1 1 300px' }}>
              <label htmlFor="explorer-overlay-run">Association Overlay Run ID</label>
              <input
                id="explorer-overlay-run"
                name="runId"
                type="text"
                className="mono"
                key={overlayRunDraft}
                defaultValue={overlayRunDraft}
                placeholder="run:xxxxxxxx-xxxx-4xxx-xxxx-xxxxxxxxxxxx (leave blank for none)"
              />
            </div>
            <button type="submit" className="btn btn--sm" style={{ alignSelf: 'end' }}>
              Apply Overlay Run
            </button>
            {activeOverlayRunId ? (
              <button
                type="button"
                className="btn btn--sm"
                style={{ alignSelf: 'end' }}
                onClick={() => selectOverlay('')}
              >
                Clear Overlay
              </button>
            ) : null}
          </form>
          {overlayBlocked ? <p className="field__hint">Confirm the run ID for this connection by selecting Apply Overlay Run.</p> : null}

          {formError ? (
            <div role="alert" className="notice-box notice-box--error">
              <strong>Invalid query parameter:</strong> {formError}
            </div>
          ) : null}
        </section>

      </div>

      {effectiveOverlay.compatibilityError ? (
        <div role="alert" className="notice-box notice-box--warn" data-testid="overlay-mismatch-notice">
          <strong>Overlay run mismatch:</strong> {effectiveOverlay.compatibilityError}
        </div>
      ) : null}

      {effectiveDatasetDetail?.warnings?.length > 0 ? (
        <ScientificNoticeList
          notices={effectiveDatasetDetail.warnings}
          title={`Dataset warnings (${effectiveDatasetDetail.item.id})`}
        />
      ) : null}

      {effectiveObsPage.error ? (
        <ErrorBanner
          error={effectiveObsPage.error}
          onRetry={handleResetPages}
          contextLabel="Observation query failed"
        />
      ) : null}

      {/* Accessible observation list */}
      <div className="explorer-layout">
        <div className="stack-md">
          <section className="panel stack-sm" aria-labelledby="obs-table-heading">
            <div className="panel__header">
              <h3 id="obs-table-heading" tabIndex={-1} className="panel__title">
                Accessible Observation List ({loadedCount} loaded)
              </h3>
              {effectiveObsPage.loading ? <StatusBadge status="RUNNING" label="Loading…" /> : null}
            </div>
            {hasApiPage && (
              <p className="field__hint">
                Showing {visibleCount} after display filters. API page {effectiveObsPage.pageNumber} returned{' '}
                {effectiveObsPage.pageItemCount} observation(s).
              </p>
            )}

            {!activeApiQuery && !datasets.loading && !datasets.error ? (
              <EmptyState
                title="No dataset query active"
                description="Select an accessible dataset revision above to query observations."
              />
            ) : loadedCount > 0 && visibleCount === 0 ? (
              <EmptyState
                title="Display filters hide all loaded observations"
                description="Enable a sensor layer to show its loaded observations. Display filters do not change the API query."
                safetyReminder={null}
              />
            ) : hasApiPage && loadedCount === 0 && !effectiveObsPage.loading && !effectiveObsPage.error ? (
              <EmptyState
                title={effectiveObsPage.nextCursor
                  ? 'No observations returned so far'
                  : 'Zero observations matched the current query'}
                description={effectiveObsPage.nextCursor
                  ? 'The API returned an empty page and supplied a cursor for the next page.'
                  : 'The API returned no observations across the completed query pages.'}
              />
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Sensor</th>
                      <th>Observation ID</th>
                      <th>Acquisition UTC</th>
                      <th>CRS84 Position</th>
                      <th>Native FRP</th>
                      <th>Native Confidence</th>
                      <th>Select</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleObservations.map((obs) => {
                      const prod = productsByDescriptor[obs.descriptor_id];
                      const acq = formatAcquisitionTime(obs.acquisition);
                      const frp = formatFrpMeasurement(obs.native_measurements);
                      const conf = formatNativeConfidence(obs.native_confidence);
                      const isSelected = obs.observation_id === selectedObsId;

                      return (
                        <tr
                          key={obs.observation_id}
                          className={isSelected ? 'row-selected' : ''}
                        >
                          <td>
                            <InstrumentGlyph
                              instrument={prod?.instrument}
                              platform={prod?.platform}
                            />
                            {!isSynthetic && obs.data_origin === 'SYNTHETIC' ? (
                              <StatusBadge status="SYNTHETIC" />
                            ) : null}
                          </td>
                          <td className="mono">{shortId(obs.observation_id)}</td>
                          <td>
                            <div className="mono">{acq.utcDisplay}</div>
                            <div className="field__hint">{acq.precision}</div>
                          </td>
                          <td className="mono">
                            {Array.isArray(obs.position)
                              ? `[${obs.position[0]}, ${obs.position[1]}]`
                              : `null (${obs.missing_reasons?.['/position'] || 'MISSING'})`}
                          </td>
                          <td>{frp.display}</td>
                          <td>{conf.display}</td>
                          <td>
                            <button
                              type="button"
                              className={`btn btn--sm ${isSelected ? 'btn--primary' : ''}`}
                              onClick={() => {
                                setSelectedObsId(obs.observation_id);
                                setActiveTab('observation');
                              }}
                              aria-pressed={isSelected}
                            >
                              {isSelected ? 'Selected' : 'Inspect'}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

      </div>
    </div>
  );
}
