import { useEffect, useId, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {
  bboxToLeafletRectangles,
  crs84PolygonToLeafletRings,
  crs84ToLatLng,
  hasAntimeridianSeam,
  isValidCrs84Point,
  segmentCrossesAntimeridian,
} from './coordinates.js';
import { InstrumentGlyph } from '@/components/InstrumentGlyph.jsx';
import { shortId } from '@/utils/formatters.js';

/**
 * Construct a literal text DOM node for Leaflet tooltips so untrusted API strings
 * are never parsed by Leaflet's innerHTML assignment.
 */
function createSafeTextTooltipNode(text) {
  const span = document.createElement('span');
  span.textContent = String(text ?? '');
  return span;
}

function createMarkerIcon(instrument, isSelected) {
  const ring = isSelected ? 'stroke="#ffffff" stroke-width="2.5"' : 'stroke="#0b1017" stroke-width="1.5"';
  let svg;
  if (instrument === 'MODIS') {
    svg = `<svg width="20" height="20" viewBox="0 0 20 20" xmlns="http://www.w3.org/2000/svg"><rect x="3" y="3" width="14" height="14" fill="#f0a24b" ${ring}/></svg>`;
  } else if (instrument === 'VIIRS') {
    svg = `<svg width="20" height="20" viewBox="0 0 20 20" xmlns="http://www.w3.org/2000/svg"><circle cx="10" cy="10" r="7" fill="#4cc9f0" ${ring}/></svg>`;
  } else {
    svg = `<svg width="20" height="20" viewBox="0 0 20 20" xmlns="http://www.w3.org/2000/svg"><polygon points="10,2 18,17 2,17" fill="#8b949e" ${ring}/></svg>`;
  }

  return L.divIcon({
    html: svg,
    className: 'sanyam-obs-marker',
    iconSize: [20, 20],
    iconAnchor: [10, 10],
  });
}

function addOfflineGraticule(layerGroup) {
  for (let lat = -60; lat <= 60; lat += 30) {
    L.polyline(
      [
        [lat, -180],
        [lat, 180],
      ],
      { color: '#51766b', weight: 1, dashArray: '3 5', interactive: false }
    ).addTo(layerGroup);
  }
  for (let lon = -150; lon <= 180; lon += 30) {
    L.polyline(
      [
        [-85, lon],
        [85, lon],
      ],
      { color: '#51766b', weight: 1, dashArray: '3 5', interactive: false }
    ).addTo(layerGroup);
  }
  L.polyline(
    [
      [0, -180],
      [0, 180],
    ],
    { color: '#78a192', weight: 1.2, interactive: false }
  ).addTo(layerGroup);
  L.polyline(
    [
      [-85, 0],
      [85, 0],
    ],
    { color: '#78a192', weight: 1.2, interactive: false }
  ).addTo(layerGroup);
}

function restoreInitialView(map, bounds) {
  if (bounds?.isValid()) {
    map.fitBounds(bounds, { maxZoom: 6, padding: [32, 32], animate: false });
  } else {
    map.setView([0, 0], 4, { animate: false });
  }
}

export function ObservationMap({
  observations = [],
  productsByDescriptor = {},
  geometriesByObsId = {},
  associations = [],
  selectedObservationId = null,
  onSelectObservation,
  bboxFilter = null,
  layerVisibility = { observations: true, geometries: true, associations: true },
}) {
  const viewportId = useId();
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layersRef = useRef(null);
  const initialBounds = useRef(null);
  const [mapInitError, setMapInitError] = useState(null);

  const positionedObservations = useMemo(
    () => observations.filter((obs) => isValidCrs84Point(obs.position)),
    [observations]
  );

  const unpositionedObservations = useMemo(
    () => observations.filter((obs) => !isValidCrs84Point(obs.position)),
    [observations]
  );

  const positionsById = useMemo(() => {
    const map = new Map();
    for (const obs of positionedObservations) {
      map.set(obs.observation_id, obs.position);
    }
    return map;
  }, [positionedObservations]);

  const antimeridianGeometryCount = useMemo(() =>
    layerVisibility.geometries ? observations.filter((observation) =>
      hasAntimeridianSeam(geometriesByObsId[observation.observation_id]?.geometry)
    ).length : 0,
  [geometriesByObsId, layerVisibility.geometries, observations]);

  const suppressedAntimeridianEdges = useMemo(() => {
    if (!layerVisibility.associations) return [];
    const suppressed = [];
    for (const edge of associations) {
      const modisPos = positionsById.get(edge.modis_observation_id);
      const viirsPos = positionsById.get(edge.viirs_observation_id);
      if (modisPos && viirsPos && segmentCrossesAntimeridian(modisPos, viirsPos)) {
        suppressed.push(edge.edge_id);
      }
    }
    return suppressed;
  }, [associations, positionsById, layerVisibility.associations]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return undefined;

    let map;
    let active = true;
    function resizeMap() {
      if (active && mapRef.current === map) map?.invalidateSize();
    }
    function dispose() {
      window.removeEventListener('resize', resizeMap);
      mapRef.current = null;
      layersRef.current = null;
      initialBounds.current = null;
      map?.remove();
      map = null;
    }

    try {
      map = L.map(el, {
        minZoom: 1,
        maxZoom: 16,
        attributionControl: false,
        zoomControl: true,
        // Leaflet 1.9.4 can leave gesture timers, frames or document handlers
        // running after remove(). Keep direct drag and non-animated zoom controls.
        zoomAnimation: false,
        inertia: false,
        scrollWheelZoom: false,
        touchZoom: false,
        boxZoom: false,
        trackResize: false,
      });
      restoreInitialView(map);

      const graticuleGroup = L.layerGroup().addTo(map);
      addOfflineGraticule(graticuleGroup);

      const dynamicGroup = L.layerGroup().addTo(map);
      mapRef.current = map;
      layersRef.current = dynamicGroup;
      window.addEventListener('resize', resizeMap);
    } catch {
      dispose();
      queueMicrotask(() => {
        if (active) setMapInitError('Offline Leaflet canvas unavailable in this environment.');
      });
    }

    return () => {
      active = false;
      dispose();
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const layerGroup = layersRef.current;
    if (!map || !layerGroup) return;

    const activeElement = document.activeElement;
    const focusedObservationId = containerRef.current.contains(activeElement)
      ? activeElement.dataset.observationId
      : undefined;
    layerGroup.clearLayers();
    const fitCoords = [];
    let markerToRefocus;

    if (Array.isArray(bboxFilter) && bboxFilter.length === 4) {
      for (const rect of bboxToLeafletRectangles(bboxFilter)) {
        L.rectangle(rect, {
          color: '#79c0ff',
          weight: 1.5,
          dashArray: '6 4',
          fillOpacity: 0.05,
          interactive: false,
        }).addTo(layerGroup);
      }
    }

    if (layerVisibility.geometries) {
      for (const obs of observations) {
        const geomRecord = geometriesByObsId[obs.observation_id];
        const geo = geomRecord?.geometry;
        if (!geo) continue;

        if (geo.type === 'Polygon') {
          const rings = crs84PolygonToLeafletRings(geo.coordinates);
          L.polygon(rings, {
            color: '#39c5cf',
            weight: 2,
            dashArray: '4 3',
            fillOpacity: 0.14,
          })
            .bindTooltip(
              createSafeTextTooltipNode(`Geometry (${geomRecord.quality}) — NOT burned area`)
            )
            .addTo(layerGroup);
          fitCoords.push(...rings[0]);
        } else if (geo.type === 'MultiPolygon') {
          for (const poly of geo.coordinates) {
            const rings = crs84PolygonToLeafletRings(poly);
            L.polygon(rings, {
              color: '#39c5cf',
              weight: 2,
              dashArray: '4 3',
              fillOpacity: 0.14,
            })
              .bindTooltip(
                createSafeTextTooltipNode(`Polygon part (${geomRecord.quality}) — NOT burned area`)
              )
              .addTo(layerGroup);
            fitCoords.push(...rings[0]);
          }
        }
      }
    }

    if (layerVisibility.associations) {
      for (const edge of associations) {
        const modisPos = positionsById.get(edge.modis_observation_id);
        const viirsPos = positionsById.get(edge.viirs_observation_id);
        if (!modisPos || !viirsPos) continue;
        if (segmentCrossesAntimeridian(modisPos, viirsPos)) continue;

        const from = crs84ToLatLng(modisPos);
        const to = crs84ToLatLng(viirsPos);
        const color =
          edge.outcome === 'ELIGIBLE'
            ? '#8ce09b'
            : edge.outcome === 'REJECTED'
              ? '#f85149'
              : '#d29922';

        L.polyline([from, to], {
          color,
          weight: 2,
          dashArray: '5 5',
          opacity: 0.85,
        })
          .bindTooltip(
            createSafeTextTooltipNode(
              `Candidate edge (${edge.outcome}) — NOT a confirmed physical fire`
            )
          )
          .addTo(layerGroup);
      }
    }

    if (layerVisibility.observations) {
      for (const obs of positionedObservations) {
        const latLng = crs84ToLatLng(obs.position);
        const prod = productsByDescriptor[obs.descriptor_id];
        const instrument = prod?.instrument || 'UNKNOWN';
        const isSelected = obs.observation_id === selectedObservationId;

        const marker = L.marker(latLng, {
          icon: createMarkerIcon(instrument, isSelected),
          title: `${instrument} ${shortId(obs.observation_id)}`,
        });

        marker.on('click keydown', (event) => {
          if (mapRef.current !== map) return;
          if (event.type === 'keydown') {
            const key = event.originalEvent.key;
            if (key !== 'Enter' && key !== ' ') return;
            L.DomEvent.stop(event.originalEvent);
          }
          onSelectObservation?.(obs.observation_id);
        });

        marker.bindTooltip(
          createSafeTextTooltipNode(
            `${instrument} (${prod?.platform || 'UNKNOWN'}) · ${shortId(obs.observation_id)} · [${obs.position[0]}, ${obs.position[1]}]`
          )
        );
        marker.addTo(layerGroup);
        const element = marker.getElement();
        if (element) {
          element.dataset.observationId = obs.observation_id;
          if (obs.observation_id === focusedObservationId) markerToRefocus = element;
        }
        fitCoords.push(latLng);
      }
    }

    const bounds = L.latLngBounds(fitCoords);
    initialBounds.current = bounds;
    if (bounds.isValid()) restoreInitialView(map, bounds);
    // Restore the same observation only when reconstruction removed its focused marker.
    markerToRefocus?.focus({ preventScroll: true });
  }, [
    observations,
    positionedObservations,
    productsByDescriptor,
    geometriesByObsId,
    associations,
    positionsById,
    selectedObservationId,
    onSelectObservation,
    bboxFilter,
    layerVisibility,
  ]);

  function resetView() {
    const map = mapRef.current;
    if (map) {
      map.stop();
      restoreInitialView(map, initialBounds.current);
    }
  }

  const wrapsAntimeridian =
    Array.isArray(bboxFilter) && bboxFilter.length === 4 && bboxFilter[0] > bboxFilter[2];

  return (
    <div className="stack-sm observation-map">
      {!mapInitError && (
        <div className="map-view-actions">
          <button type="button" className="btn btn--sm" aria-controls={viewportId} onClick={resetView}>
            Reset view
          </button>
        </div>
      )}
      <div className="map-container" id={viewportId} aria-label="Offline spatial observation map">
        {mapInitError ? (
          <div className="panel" style={{ margin: '16px' }}>
            <strong>Spatial map canvas fallback:</strong> {mapInitError}
          </div>
        ) : (
          <div ref={containerRef} className="map-canvas" data-testid="leaflet-map-canvas" />
        )}

        <div className="map-overlay-notice" data-testid="no-basemap-notice">
          <strong>Offline CRS84 view:</strong> No geographic basemap tiles loaded. Coordinates are
          sensor locations, not flame perimeters or burned areas.
          {' '}Drag to pan and use + or − to zoom.
        </div>
      </div>

      <div className="map-legend" aria-label="Map symbol legend">
        <InstrumentGlyph instrument="MODIS" />
        <InstrumentGlyph instrument="VIIRS" />
        <span className="row-wrap" style={{ gap: '6px' }}>
          <span
            aria-hidden="true"
            style={{
              display: 'inline-block',
              width: '18px',
              borderTop: '2px dashed var(--accent-primary)',
            }}
          />
          <span>Candidate edge (unconfirmed pair hypothesis)</span>
        </span>
        <span className="row-wrap" style={{ gap: '6px' }}>
          <span
            aria-hidden="true"
            style={{
              display: 'inline-block',
              width: '14px',
              height: '10px',
              border: '2px dashed var(--viirs-color)',
            }}
          />
          <span>Approximate geometry (not burned area)</span>
        </span>
      </div>

      {wrapsAntimeridian ? (
        <div className="notice-box notice-box--info" role="note">
          <strong>Antimeridian query active:</strong> Bounding box spans ±180° (west{' '}
          <span className="mono">{bboxFilter[0]}</span> &gt; east{' '}
          <span className="mono">{bboxFilter[2]}</span>). Split into two CRS84 rectangles.
        </div>
      ) : null}

      {antimeridianGeometryCount > 0 ? (
        <div className="notice-box notice-box--info" role="note">
          Geometry touches or crosses the antimeridian for {antimeridianGeometryCount} observation(s).
          Supplied polygon parts are shown as provided.
        </div>
      ) : null}

      {suppressedAntimeridianEdges.length > 0 ? (
        <div className="notice-box notice-box--info" role="note" data-testid="antimeridian-edges-notice">
          <strong>Antimeridian edge rendering notice:</strong> {suppressedAntimeridianEdges.length}{' '}
          candidate edge(s) cross the ±180° seam and are omitted from planar map lines to avoid
          misleading whole-globe lines; inspect them in the Associations panel.
        </div>
      ) : null}

      {unpositionedObservations.length > 0 ? (
        <div
          className="notice-box notice-box--warn stack-sm"
          role="note"
          data-testid="unpositioned-observations-notice"
        >
          <strong>
            {unpositionedObservations.length} observation(s) omitted from map due to missing
            standardized position:
          </strong>
          <div className="row-wrap">
            {unpositionedObservations.map((obs) => (
              <button
                key={obs.observation_id}
                type="button"
                className="btn btn--sm"
                onClick={() => onSelectObservation?.(obs.observation_id)}
              >
                Inspect {shortId(obs.observation_id)} (
                {obs.missing_reasons?.['/position'] || 'MISSING'})
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
