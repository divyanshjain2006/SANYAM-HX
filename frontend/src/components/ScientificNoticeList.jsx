export function ScientificNoticeList({ notices = [], title = 'Scientific warnings & notices' }) {
  if (!notices || notices.length === 0) return null;

  return (
    <section aria-label={title} className="notice-box notice-box--warn stack-sm">
      <div style={{ fontWeight: 700 }}>{title}</div>
      <ul style={{ margin: 0, paddingLeft: '18px' }}>
        {notices.map((notice, idx) => (
          <li key={`${notice.code}-${idx}`}>
            <span className="mono">[{notice.code}]</span> {notice.message}
            {notice.field ? <span className="mono"> (field: {notice.field})</span> : null}
            {notice.requirement_id ? (
              <span className="mono"> [{notice.requirement_id}]</span>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
