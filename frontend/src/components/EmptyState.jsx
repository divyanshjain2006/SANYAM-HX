export function EmptyState({
  title = 'No records returned',
  description,
  safetyReminder = 'Absence of detected hotspots does not establish the absence of fire or that an area is safe.',
  action,
}) {
  return (
    <div className="panel panel--elevated stack-sm" role="status">
      <strong>{title}</strong>
      {description ? <p style={{ margin: 0, color: 'var(--text-secondary)' }}>{description}</p> : null}
      {safetyReminder ? (
        <div className="notice-box notice-box--info" style={{ fontSize: '0.82rem' }}>
          <strong>Scientific &amp; operational note:</strong> {safetyReminder}
        </div>
      ) : null}
      {action ? <div>{action}</div> : null}
    </div>
  );
}
