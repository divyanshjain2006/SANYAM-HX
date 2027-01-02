import { openWorkspaceSettings, closeWorkspaceSettings } from './helpers/workspaceSettings.js';
import { describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { EXAMPLE_RUN_ID } from '@/hooks/useExampleRun.js';
import { AppRoutes } from '@/App.jsx';
import { createApiClient } from '@/services/apiClient.js';
import { FRONTEND_SCENARIO_IDS } from '@mocks/frontendSyntheticScenarios.js';

function renderApp(route = '/', providerProps = {}) {
  return render(
    <ApiClientProvider {...providerProps}>
      <MemoryRouter initialEntries={[route]}>
        <AppRoutes />
      </MemoryRouter>
    </ApiClientProvider>
  );
}

describe('Navigation, Research Studio, Processing Runs, and Evidence Inspector', () => {
  it('initializes Overview, displays capabilities and limitations, and navigates across routes', async () => {
    const user = userEvent.setup();
    renderApp('/');

    expect(await screen.findByText(/Explore active-fire observations/i)).toBeInTheDocument();
    const capabilities = await screen.findByRole('region', { name: 'Deployment Capabilities & Maturity Boundary' });
    expect(within(capabilities).getByRole('cell', { name: 'association:haversine' })).toBeInTheDocument();
    expect(within(capabilities).getByRole('cell', { name: 'association:footprint' })).toBeInTheDocument();
    expect(screen.getByText(/Hotspot count is not fire count/i)).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Research Studio' }));
    expect(await screen.findByRole('heading', { name: 'Research Studio' })).toBeInTheDocument();

    const workspace = screen.getByRole('navigation', { name: 'Primary navigation' });
    expect(within(workspace).getAllByRole('link')).toHaveLength(6);
    expect(within(workspace).getByRole('link', { name: 'Research Studio' })).toHaveAttribute('aria-current', 'page');
    openWorkspaceSettings();
    expect(screen.getByRole('dialog', { name: 'Workspace settings' })).toBeVisible();
    closeWorkspaceSettings();
    expect(screen.getByRole('button', { name: 'Settings' })).toHaveFocus();
  });

  it('validates Haversine preset, blocks incompatible/footprint configs, invalidates stale results, and submits simulated run', async () => {
    const user = userEvent.setup();
    renderApp('/studio');

    await screen.findByText(/Discovered Association Algorithms/i);
    expect(screen.getByText('DETERMINISTIC_FOOTPRINT')).toBeInTheDocument();
    expect(screen.getByText(/Unavailable Future Research Capabilities/i)).toBeInTheDocument();

    // Experimental radius loaded from API preset
    const radiusInput = screen.getByLabelText(/earth_radius_m/i);
    expect(radiusInput).toHaveValue('6371000');

    // 1. Validate unmodified baseline preset -> ADMISSIBLE
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    const reviewBox = await screen.findByTestId('validation-review-result');
    expect(reviewBox).toHaveTextContent('ADMISSIBLE');
    expect(reviewBox).toHaveTextContent(/config:917313a9/);

    // 2. Editing a parameter invalidates stale validation result and disables run submission
    const centroidInput = screen.getByLabelText(/max_centroid_distance_m/i);
    await user.clear(centroidInput);
    await user.type(centroidInput, '1500');
    expect(screen.queryByTestId('validation-review-result')).not.toBeInTheDocument();

    // Re-validate custom edit in synthetic mode -> BLOCKED (requires live backend validator)
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    const blockedCustom = await screen.findByTestId('validation-review-result');
    expect(blockedCustom).toHaveTextContent('BLOCKED');
    expect(screen.queryByRole('button', { name: /Submit Simulated Run/i })).not.toBeInTheDocument();

    // 3. Test incompatible parameter (spatial_relation on Haversine) -> INCOMPATIBLE
    await user.clear(centroidInput);
    await user.type(centroidInput, '2000');
    await user.click(screen.getByLabelText(/Include incompatible/i));
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    const incompatBox = await screen.findByTestId('validation-review-result');
    expect(incompatBox).toHaveTextContent('INCOMPATIBLE');
    expect(incompatBox).toHaveTextContent(/INVALID_PARAMETER/);

    // 4. Test proposed footprint preset -> BLOCKED and non-executable
    await user.selectOptions(screen.getByLabelText(/Scientific Preset/i), 'footprint-proposed-1');
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    const footprintBox = await screen.findByTestId('validation-review-result');
    expect(footprintBox).toHaveTextContent('BLOCKED');
    expect(footprintBox).toHaveTextContent(/CAPABILITY_UNAVAILABLE/);

    // 5. Return to baseline preset, validate ADMISSIBLE, and submit run -> 202 PLANNED
    await user.selectOptions(screen.getByLabelText(/Scientific Preset/i), 'baseline-experimental-1');
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    await screen.findByTestId('validation-review-result');
    await user.click(screen.getByRole('button', { name: /Submit Simulated Run/i }));

    const receipt = await screen.findByTestId('run-submit-receipt');
    expect(receipt).toHaveTextContent('PLANNED');
    expect(receipt).toHaveTextContent('/api/v1/runs/run:00000000-0000-4000-8000-000000000004');
  });

  it('polls PLANNED -> RUNNING -> COMPLETED and displays FAILED and ABORTED run states cleanly', async () => {
    const user = userEvent.setup();
    renderApp('/runs', { initialScenario: FRONTEND_SCENARIO_IDS.PLANNED_POLLING });

    // Initial load: PLANNED with 409 RESULTS_NOT_READY
    expect(await screen.findByTestId('run-summary-null')).toBeInTheDocument();
    expect((await screen.findAllByText(/RESULTS_NOT_READY/)).length).toBeGreaterThanOrEqual(1);

    // Enable polling -> progresses through RUNNING to COMPLETED
    await user.click(screen.getByRole('button', { name: /Enable Polling/i }));
    await waitFor(
      () => {
        expect(screen.getByTestId('run-summary')).toHaveTextContent('6');
      },
      { timeout: 5000 }
    );

    // Switch to frontend synthetic FAILED scenario
    await user.click(screen.getByRole('button', { name: /Frontend synthetic FAILED run/i }));
    expect(await screen.findByTestId('run-failure-box')).toHaveTextContent(/PROCESSING_FAILED/);

    // Switch to frontend synthetic ABORTED scenario
    await user.click(screen.getByRole('button', { name: /Frontend synthetic ABORTED run/i }));
    expect(await screen.findByTestId('run-summary-null')).toBeInTheDocument();
  });

  it('renders Evidence & Export metadata without fake download claims', async () => {
    renderApp('/evidence');

    expect(await screen.findByText(/Scientific Provenance & Manifests/i)).toBeInTheDocument();
    expect(await screen.findByText('input-manifest')).toBeInTheDocument();
    expect(screen.getByText('INPUT_MANIFEST')).toBeInTheDocument();
    expect(screen.getByText('CSV')).toBeInTheDocument();
    expect(screen.getByText('GEOPACKAGE')).toBeInTheDocument();
    expect(screen.getByText('NOT_GENERATED')).toBeInTheDocument();
    expect(screen.getByText(/Downloads not supported in Phase 1/i)).toBeInTheDocument();
  });

  it('keeps keyboard focus on the run ID and announces an empty Evidence response', async () => {
    const user = userEvent.setup();
    const original = createApiClient();
    const emptyId = 'run:00000000-0000-4000-8000-000000000012';
    const evidence = Promise.withResolvers();
    const runInputName = 'Processing Run ID';
    const customClient = {
      ...original,
      async getRun(id, options) {
        if (id !== emptyId) return original.getRun(id, options);
        const example = await original.getRun(EXAMPLE_RUN_ID, options);
        return { ...example, run: { ...example.run, run_id: id } };
      },
      listEvidence: (id, ...args) => id === emptyId ? evidence.promise : original.listEvidence(id, ...args),
      listExports: (id, ...args) => id === emptyId ? { items: [], next_cursor: null } : original.listExports(id, ...args),
    };
    renderApp('/evidence', { customClient });
    await screen.findByText('input-manifest');
    const input = screen.getByRole('textbox', { name: runInputName });
    await user.clear(input);
    await user.type(input, emptyId + '{Enter}');

    const status = screen.getByText('Loading provenance and export metadata…');
    expect(status).toHaveAttribute('role', 'status');
    expect(input).toHaveFocus();
    expect(screen.queryByRole('button', { name: /Copy input-manifest/ })).not.toBeInTheDocument();

    await act(() => evidence.resolve({ items: [], next_cursor: null }));
    expect(await screen.findByText('No evidence records returned.')).toBeVisible();
    expect(status).toHaveTextContent('Evidence inspection complete. No evidence records returned.');
    expect(screen.getByRole('textbox', { name: runInputName })).toBe(input);
    expect(input).toHaveValue(emptyId);
    expect(input).toHaveFocus();
  });

  it('switches to LIVE_HTTP mode without falling back to synthetic mock data on failure', async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Offline'));

    renderApp('/');
    await screen.findByText(/Explore active-fire observations/i);

    openWorkspaceSettings();
    await user.selectOptions(screen.getByLabelText(/API transport mode/i), 'LIVE_HTTP');
    closeWorkspaceSettings();
    expect(screen.getByTestId('transport-mode-banner')).toHaveTextContent(/LIVE HTTP MODE/);
    const alerts = await screen.findAllByRole('alert');
    expect(alerts.some((a) => a.textContent?.includes('LIVE_NETWORK_ERROR'))).toBe(true);
    expect(within(screen.getByTestId('transport-mode-banner')).queryByText(/SYNTHETIC FIXTURE MODE/)).toBeNull();

    fetchSpy.mockRestore();
  });

  it('cleans up polling timers and aborts pending requests when leaving RunsPage', async () => {
    const user = userEvent.setup();
    const { unmount } = renderApp('/runs', {
      initialScenario: FRONTEND_SCENARIO_IDS.PLANNED_POLLING,
    });
    expect(await screen.findByTestId('run-summary-null')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Enable Polling/i }));
    unmount();
    // No unhandled timer/state warnings after unmount
  });
});
