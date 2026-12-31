import { useEffect, useRef, useState } from 'react';
import { CatalogControls } from '@/components/CatalogControls.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { Identifier } from '@/components/Identifier.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { usePagedCatalog } from '@/hooks/usePagedCatalog.js';
import { ApiClientError, isAbortError } from '@/services/apiErrors.js';

function ProductSource({ product }) {
  function displayNullable(field) {
    const reason = product.missing_reasons?.[`/${field}`];
    return product[field] ?? (reason ? `Unavailable (${reason})` : 'Unavailable');
  }

  return (
    <div className="panel panel--elevated stack-sm">
      <strong>{product.instrument} · {product.platform} · {product.product_code}</strong>
      <dl className="kv-list">
        <dt>Descriptor revision</dt>
        <dd><Identifier value={product.descriptor_id} label="Product descriptor ID" /></dd>
        <dt>Source namespace</dt><dd>{product.source_namespace}</dd>
        <dt>Source origin</dt><dd>{product.data_origin}</dd>
        <dt>Processing mode</dt><dd>{product.processing_mode}</dd>
        <dt>Processing level</dt><dd>{product.processing_level}</dd>
        <dt>Collection</dt><dd>{displayNullable('collection')}</dd>
        <dt>Processing version</dt><dd>{displayNullable('processing_version')}</dd>
        <dt>Descriptor verification</dt><dd>{product.verification}</dd>
        <dt>Capability notes</dt><dd>{product.capability_notes}</dd>
      </dl>
    </div>
  );
}

function DatasetDetail({ client, dataset, scenario }) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  const products = usePagedCatalog(client, 'listProducts', scenario);
  const { id: datasetId, data_origin: origin, manifest: { ref, sha256 } } = dataset;
  const status = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    client.getDataset(datasetId, { signal: controller.signal })
      .then((detail) => {
        if (controller.signal.aborted) return;
        const item = detail.item;
        if (item.id !== datasetId || item.data_origin !== origin || item.manifest.ref !== ref ||
            item.manifest.sha256 !== sha256) {
          throw new ApiClientError({
            code: 'DATASET_MISMATCH', message: 'Dataset detail conflicts with the selected catalog revision.',
          });
        }
        setResult({ client, attempt, detail, error: null });
      })
      .catch((error) => {
        if (!controller.signal.aborted && !isAbortError(error)) {
          setResult({ client, attempt, detail: null, error });
        }
      });
    return () => controller.abort();
  }, [client, datasetId, origin, ref, sha256, attempt]);

  const current = result?.client === client && result.attempt === attempt ? result : null;
  const published = current?.detail?.item ?? dataset;
  return (
    <div className="stack-sm catalog-metadata">
      <div role="status" className="field__hint" ref={status} tabIndex={-1}>
        {!current ? 'Loading dataset detail…' : current.error
          ? 'Showing the catalog record. Dataset detail warnings are unavailable.' : 'Dataset detail loaded.'}
      </div>
      <ErrorBanner error={current?.error} contextLabel="Could not load dataset detail" />
      {current?.error ? (
        <button type="button" className="btn btn--sm"
          onClick={(event) => {
            if (event.currentTarget === document.activeElement) status.current?.focus();
            setAttempt((previous) => previous + 1);
          }}>Retry dataset detail</button>
      ) : null}
      <dl className="kv-list">
        <dt>Dataset revision</dt><dd><Identifier value={published.id} label="Dataset revision ID" /></dd>
        <dt>Dataset manifest reference</dt><dd>{published.manifest.ref}</dd>
        <dt>Dataset manifest SHA-256</dt><dd className="mono">{published.manifest.sha256}</dd>
        <dt>Coverage note</dt><dd>{published.source_coverage_note ?? 'Unavailable'}</dd>
      </dl>
      <ScientificNoticeList notices={current?.detail?.warnings} title="Dataset detail warnings" />
      <h4 className="panel__title">Product provenance</h4>
      {published.product_descriptor_ids.length === 0 ? <p className="field__hint">The dataset lists no product descriptors.</p> :
        published.product_descriptor_ids.map((id) => {
          const product = products.items.find((item) => item.descriptor_id === id);
          if (product && product.data_origin === published.data_origin) {
            return <ProductSource key={id} product={product} />;
          }
          const message = product ? 'Product origin conflicts with the dataset origin.'
            : products.loading || products.nextCursor !== null ? 'Product metadata has not been loaded.'
              : 'Product metadata is unavailable in the returned catalog.';
          return <div className="field__hint" key={id}>{message} <Identifier value={id} label="Product descriptor ID" /></div>;
        })}
      <CatalogControls catalog={products} label="product descriptors" />
    </div>
  );
}

export function DatasetProvenance({ client, dataset, scenario }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="panel panel--elevated stack-sm">
      <div className="row-wrap">
        <StatusBadge status={dataset.data_origin} />
        <span className="field__hint">Geometry index {dataset.geometry_index_available ? 'available' : 'unavailable'}</span>
      </div>
      <details className="technical-details" onToggle={(event) => setExpanded(event.currentTarget.open)}>
        <summary>Dataset provenance and product metadata</summary>
        {expanded ? <DatasetDetail client={client} dataset={dataset} scenario={scenario} /> : null}
      </details>
    </div>
  );
}
