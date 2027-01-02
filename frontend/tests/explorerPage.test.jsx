import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { AppRoutes } from '@/App.jsx';

function renderAtRoute(route = '/explorer') {
  return render(
    <ApiClientProvider>
      <MemoryRouter initialEntries={[route]}>
        <AppRoutes />
      </MemoryRouter>
    </ApiClientProvider>
  );
}

describe('Baseline Explorer & Observation Inspector', () => {
  it('loads default paginated observations, omits unpositioned obs from map, and supports cursor continuation with 0 vs missing FRP', async () => {
    const user = userEvent.setup();
    renderAtRoute('/explorer');

    // Persistent synthetic banner & no-basemap notice
    expect(screen.getByTestId('transport-mode-banner')).toHaveTextContent(/SYNTHETIC FIXTURE MODE/);
    expect(screen.getByTestId('no-basemap-notice')).toHaveTextContent(/No geographic basemap tiles loaded/);

    // Page 1 has 2 VIIRS observations (one unpositioned obs:46dc..., one valid FRP=5 obs:a6d1...)
    expect(await screen.findByText(/Accessible Observation List \(2 loaded\)/)).toBeInTheDocument();
    expect(screen.getByTestId('unpositioned-observations-notice')).toHaveTextContent(
      /1 observation\(s\) omitted from map/
    );

    // Inspector shows first selected observation (obs:46dc...) with missing FRP & missing position
    const inspector = screen.getByTestId('observation-inspector');
    expect(within(inspector).getByTestId('inspector-frp')).toHaveTextContent(/Missing \(MISSING/);
    expect(within(inspector).getByTestId('inspector-position')).toHaveTextContent(/Unavailable \(NOT_PROVIDED\)/);
    expect(within(inspector).getByTestId('inspector-confidence')).toHaveTextContent(/"n" \(categorical\)/);
    expect(within(inspector).getByText('MINUTE')).toBeInTheDocument();

    // Follow cursor to Page 2 (MODIS observations: obs:b04f... with 0 MW valid zero FRP, obs:bf80... with Missing FRP)
    await user.click(screen.getByRole('button', { name: /Load next page/i }));
    expect(await screen.findByText(/Accessible Observation List \(4 loaded\)/)).toBeInTheDocument();

    // Select obs:b04f... (row with 0 MW (valid zero)) to trigger getObservation detail
    const rows = screen.getAllByRole('row');
    const modisZeroRow = rows.find((r) => r.textContent?.includes('0 MW (valid zero)'));
    expect(modisZeroRow).toBeDefined();
    await user.click(within(modisZeroRow).getByRole('button', { name: /Inspect/i }));

    expect(within(inspector).getByTestId('inspector-frp')).toHaveTextContent('0 MW (valid zero)');
    expect(within(inspector).getByTestId('inspector-confidence')).toHaveTextContent('25 (numeric)');
    expect(await within(inspector).findByText(/fixture-comma-utf8-header-v1/)).toBeInTheDocument();
    expect(within(inspector).getByText(/POINT_ONLY/)).toBeInTheDocument();

    // Follow cursor to Page 3 -> next_cursor becomes null
    await user.click(screen.getByRole('button', { name: /Load next page/i }));
    expect(await screen.findByText(/Accessible Observation List \(5 loaded\)/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /No more pages/i })).toBeDisabled();
  });

  it('displays many-to-many candidate associations and UNMATCHED / NOT_EVALUATED dispositions', async () => {
    const user = userEvent.setup();
    renderAtRoute('/explorer');

    await screen.findByText(/Accessible Observation List \(2 loaded\)/);

    await user.click(screen.getByRole('tab', { name: /Associations/i }));
    const assocPanel = await screen.findByTestId('associations-panel');
    expect(assocPanel).toHaveTextContent(/never confirmed physical fire events/i);
    expect(assocPanel).toHaveTextContent(/association_probability is null/i);

    await user.click(screen.getByRole('tab', { name: /Dispositions/i }));
    const dispPanel = await screen.findByTestId('dispositions-panel');
    expect(within(dispPanel).getAllByText('UNMATCHED').length).toBeGreaterThanOrEqual(2);
    expect(within(dispPanel).getAllByText('NOT_EVALUATED').length).toBeGreaterThanOrEqual(2);
    expect(within(dispPanel).getByText('COMPLETE_ELIGIBLE_SEARCH_EMPTY')).toBeInTheDocument();
    expect(within(dispPanel).getByText('MISSING_STANDARD_POSITION')).toBeInTheDocument();
  });

  it('renders empty state with safety warning on antimeridian empty bbox and explicit error on unsupported filter', async () => {
    const user = userEvent.setup();
    renderAtRoute('/explorer');

    await screen.findByText(/Accessible Observation List \(2 loaded\)/);

    // Antimeridian empty bbox fixture
    await user.click(screen.getByText('Fixture scenarios'));
    await user.click(screen.getByRole('button', { name: /Empty antimeridian bbox/i }));
    expect(await screen.findByText(/Zero observations matched the current query/i)).toBeInTheDocument();
    expect(
      screen.getAllByText(/Absence of detected hotspots does not establish the absence of fire/i).length
    ).toBeGreaterThan(0);

    // Unsupported native confidence filter (422 UNSUPPORTED_FILTER)
    await user.click(screen.getByText('Fixture scenarios'));
    await user.click(screen.getByRole('button', { name: /Unsupported confidence filter/i }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/UNSUPPORTED_FILTER/);
    expect(alert).toHaveTextContent(/HTTP 422/);
  });
});
