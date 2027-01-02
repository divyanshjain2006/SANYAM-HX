import { StrictMode } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import L from 'leaflet';
import { afterEach, expect, it, vi } from 'vitest';
import { ObservationMap } from '@/maps/ObservationMap.jsx';

const west = { observation_id: 'west', position: [179, 1], descriptor_id: 'modis' };
const east = { observation_id: 'east', position: [-179, 2], descriptor_id: 'viirs' };
const nearby = { observation_id: 'nearby', position: [178, 2], descriptor_id: 'viirs' };
const nativeAny3d = L.Browser.any3d;
const products = { modis: { instrument: 'MODIS' }, viirs: { instrument: 'VIIRS' } };

afterEach(() => {
  L.Browser.any3d = nativeAny3d;
  vi.restoreAllMocks();
  vi.useRealTimers();
});

it('disposes real Leaflet maps during zoom, remounts under StrictMode and keeps marker selection', () => {
  vi.useFakeTimers();
  L.Browser.any3d = true;
  const mapFactory = vi.spyOn(L, 'map');
  const remove = vi.spyOn(L.Map.prototype, 'remove');
  const select = vi.fn();
  const view = (observations) => (
    <StrictMode>
      <ObservationMap observations={observations} productsByDescriptor={products}
        onSelectObservation={select} />
    </StrictMode>
  );
  const app = render(view([nearby]));
  const rounds = 5;
  for (let i = 0; i < rounds; i += 1) {
    app.rerender(view([west, nearby]));
    fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    // Allow the animation frame to begin, then leave before its fallback timer.
    act(() => vi.advanceTimersByTime(20));
    app.rerender(<StrictMode><h1>Research Studio</h1></StrictMode>);
    act(() => vi.runOnlyPendingTimers());
    expect(document.querySelectorAll('.leaflet-map-pane')).toHaveLength(0);
    app.rerender(view([nearby]));
    expect(document.querySelectorAll('.leaflet-map-pane')).toHaveLength(1);
  }
  const marker = screen.getByRole('button', { name: 'VIIRS nearby' });
  fireEvent.keyDown(marker, { key: 'ArrowDown' });
  fireEvent.keyDown(marker, { key: 'Enter' });
  fireEvent.click(marker);
  expect(select.mock.calls).toEqual([['nearby'], ['nearby']]);
  app.unmount();
  expect(mapFactory.mock.calls.length).toBeGreaterThan(rounds);
  expect(remove).toHaveBeenCalledTimes(mapFactory.mock.calls.length);
});

it('replaces display layers after an observation or filter change and suppresses seam edges', () => {
  const geometry = { quality: '<b>literal</b>', geometry: {
    type: 'Polygon', coordinates: [[[179, 1], [180, 1], [180, 2], [179, 1]]],
  } };
  const edges = [east, nearby].map((obs) => ({
    edge_id: obs.observation_id, modis_observation_id: west.observation_id,
    viirs_observation_id: obs.observation_id, outcome: 'ELIGIBLE',
  }));
  const props = { productsByDescriptor: products, geometriesByObsId: { west: geometry }, associations: edges };
  const app = render(<ObservationMap observations={[west, east, nearby]} {...props} />);
  expect(screen.getByTestId('antimeridian-edges-notice')).toHaveTextContent('1 candidate edge');
  expect(screen.getByText(/Geometry touches or crosses/)).toBeVisible();
  const paths = app.container.querySelectorAll('path');
  fireEvent.mouseOver([...paths].find((path) => path.getAttribute('stroke') === '#39c5cf'));
  expect(screen.getByRole('tooltip')).toHaveTextContent('<b>literal</b>');
  expect(screen.getByRole('tooltip').querySelector('b')).toBeNull();
  app.rerender(<ObservationMap observations={[nearby]} bboxFilter={[170, -2, 179, 3]} {...props} />);
  expect(screen.queryByTestId('antimeridian-edges-notice')).toBeNull();
  expect(app.container.querySelector('[stroke="#8ce09b"]')).toBeNull();
  expect(app.container.querySelector('[stroke="#79c0ff"]')).toBeInTheDocument();
  app.unmount();
});

it('disposes a partially initialized map before StrictMode retries the same container', async () => {
  vi.spyOn(L, 'polyline').mockImplementationOnce(() => { throw new Error('Graticule unavailable'); });
  const remove = vi.spyOn(L.Map.prototype, 'remove');
  const app = render(<StrictMode><ObservationMap observations={[west]} productsByDescriptor={products} /></StrictMode>);
  expect(await screen.findByRole('button', { name: 'MODIS west' })).toBeVisible();
  expect(screen.queryByText(/Spatial map canvas fallback/)).toBeNull();
  expect(remove).toHaveBeenCalledOnce();
  app.unmount();
  expect(remove).toHaveBeenCalledTimes(2);
});

it('allows page scrolling and resize without delayed Leaflet work after teardown', () => {
  vi.useFakeTimers();
  const app = render(<ObservationMap observations={[west]} productsByDescriptor={products} />);
  const mapCanvas = screen.getByTestId('leaflet-map-canvas');
  const allowedPageScroll = fireEvent.wheel(mapCanvas, { deltaY: 100, cancelable: true });
  fireEvent(window, new Event('resize'));
  app.unmount();
  expect(() => act(() => vi.runOnlyPendingTimers())).not.toThrow();
  expect(allowedPageScroll).toBe(true);
});

it.each(['Enter', ' '])('restores the same marker focus after %j activation and leaves external focus alone', (key) => {
  const select = vi.fn();
  const view = (selectedObservationId) => (
    <>
      <button type="button">Query filters</button>
      <ObservationMap observations={[west, nearby]} productsByDescriptor={products}
        selectedObservationId={selectedObservationId} onSelectObservation={select} />
    </>
  );
  const app = render(view(null));
  const marker = screen.getByRole('button', { name: 'VIIRS nearby' });
  marker.focus();
  fireEvent.keyDown(marker, { key });
  expect(select).toHaveBeenCalledExactlyOnceWith('nearby');
  app.rerender(view('nearby'));
  expect(marker).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'VIIRS nearby' })).toHaveFocus();

  const filters = screen.getByRole('button', { name: 'Query filters' });
  filters.focus();
  fireEvent.click(screen.getByRole('button', { name: 'MODIS west' }));
  expect(select).toHaveBeenLastCalledWith('west');
  app.rerender(view('west'));
  expect(filters).toHaveFocus();
});

it('resets the view to the current layer extent without replacing or selecting a marker', () => {
  const createMap = vi.spyOn(L, 'map');
  const select = vi.fn();
  const bbox = [170, -2, 179, 3];
  const app = render(
    <ObservationMap observations={[west, nearby]} productsByDescriptor={products}
      selectedObservationId="nearby" bboxFilter={bbox} onSelectObservation={select} />
  );
  const map = createMap.mock.results[0].value;
  const center = map.getCenter();
  const zoom = map.getZoom();
  const marker = screen.getByRole('button', { name: 'VIIRS nearby' });
  const bboxLayer = app.container.querySelector('[stroke="#79c0ff"]');
  act(() => map.setView([20, 30], 10, { animate: false }));
  expect(map.getCenter().equals(center)).toBe(false);
  expect(map.getZoom()).not.toBe(zoom);

  const reset = screen.getByRole('button', { name: 'Reset view' });
  reset.focus();
  fireEvent.click(reset);
  expect(map.getCenter().equals(center)).toBe(true);
  expect(map.getZoom()).toBe(zoom);
  expect(reset).toHaveFocus();
  expect(screen.getByRole('button', { name: 'VIIRS nearby' })).toBe(marker);
  expect(app.container.querySelector('[stroke="#79c0ff"]')).toBe(bboxLayer);
  expect(select).not.toHaveBeenCalled();
});

it('uses the original default camera when the current view has no mapped positions', () => {
  const createMap = vi.spyOn(L, 'map');
  const app = render(<ObservationMap observations={[nearby]} productsByDescriptor={products} />);
  const map = createMap.mock.results[0].value;
  app.rerender(<ObservationMap observations={[]} productsByDescriptor={products} />);
  act(() => map.setView([20, 30], 10, { animate: false }));

  fireEvent.click(screen.getByRole('button', { name: 'Reset view' }));
  expect(map.getCenter().equals(L.latLng(0, 0))).toBe(true);
  expect(map.getZoom()).toBe(4);
});
