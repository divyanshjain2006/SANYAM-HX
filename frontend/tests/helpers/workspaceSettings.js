import { fireEvent, screen } from '@testing-library/react';

export function openWorkspaceSettings() {
  if (!screen.queryByRole('dialog', { name: 'Workspace settings' })) {
    fireEvent.click(screen.getByRole('button', { name: 'Settings', exact: true }));
  }
}

export function closeWorkspaceSettings() {
  fireEvent.click(screen.getByRole('button', { name: 'Close settings', exact: true }));
}
