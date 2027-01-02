import { WorkspacePageHeader } from '@/components/WorkspacePageHeader.jsx';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { StatusBadge } from '@/components/StatusBadge.jsx';

const weekdayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const monthLabel = new Intl.DateTimeFormat('en', { month: 'long', year: 'numeric', timeZone: 'UTC' });

function calendarWeeks(month) {
  if (!/^\d{4}-\d{2}$/.test(month)) return null;
  const start = new Date(`${month}-01T00:00:00Z`);
  if (!Number.isFinite(start.getTime())) return null;
  const end = new Date(start);
  end.setUTCMonth(end.getUTCMonth() + 1, 0);
  const leading = (start.getUTCDay() + 6) % 7;
  const days = Array.from({ length: Math.ceil((leading + end.getUTCDate()) / 7) * 7 }, (_, column) => {
    const day = column - leading + 1;
    return day >= 1 && day <= end.getUTCDate() ? day : null;
  });
  return { label: monthLabel.format(start), days };
}

export function HistoricalActivityPage() {
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const calendar = calendarWeeks(month);

  return (
    <div className="stack-md">
      <WorkspacePageHeader title="Historical Activity"
        actions={<Link className="btn" to="/explorer">Inspect individual observations</Link>}>
        Plan a study window in UTC and check which scientific summaries are available.
      </WorkspacePageHeader>
      <div className="notice-box notice-box--info" role="note" id="calendar-policy">
        API v1 does not publish historical aggregates or coverage for a chosen region and day.
        The calendar is a planning view. Each day shows the availability of activity data.
      </div>
      <div className="history-layout">
        <section className="panel stack-sm" aria-labelledby="activity-calendar-heading">
          <div className="panel__header">
            <h3 id="activity-calendar-heading" className="panel__title">Reporting window</h3>
            <StatusBadge status="NOT_IMPLEMENTED" label="Observations unavailable" />
          </div>
          <fieldset className="planning-fields form-grid">
            <legend>Plan a reporting window</legend>
            <div className="field"><label htmlFor="activity-month">Month (UTC)</label>
              <input id="activity-month" type="month" value={month} onChange={(event) => setMonth(event.target.value)} />
            </div>
            <div className="field"><label htmlFor="activity-region">Study region (draft)</label>
              <input id="activity-region" type="text" maxLength={120} placeholder="Region name" />
            </div>
            <div className="field"><label htmlFor="activity-instrument">Sensor (draft)</label>
              <select id="activity-instrument"><option>MODIS and VIIRS</option><option>MODIS</option><option>VIIRS</option></select>
            </div>
          </fieldset>
          {calendar ? (
            <table className="activity-calendar" aria-describedby="calendar-policy">
              <caption>{calendar.label} · UTC</caption>
              <thead><tr>{weekdayLabels.map((day) => <th key={day} scope="col">{day}</th>)}</tr></thead>
              <tbody>
                {Array.from({ length: calendar.days.length / 7 }, (_, week) => (
                  <tr key={week}>
                    {calendar.days.slice(week * 7, week * 7 + 7).map((day, index) => (
                      <td key={weekdayLabels[index]}>
                        {day !== null && (
                          <>
                            <time dateTime={`${month}-${String(day).padStart(2, '0')}`}>{day}</time>
                            <span className="calendar-unavailable" aria-hidden="true">—</span>
                            <span className="visually-hidden">Activity data unavailable</span>
                          </>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p role="status">Choose a valid month to display the calendar.</p>}
        </section>
        <aside className="panel stack-sm" aria-labelledby="activity-requirements-heading">
          <h3 id="activity-requirements-heading" className="panel__title">What the summaries need</h3>
          <dl className="blocked-metrics">
            <dt>Daily and temporal counts</dt><dd>Qualified history and observation coverage for each time window.</dd>
            <dt>Sensor comparisons</dt><dd>Comparable time windows, consistent areas, and separate sensor coverage.</dd>
            <dt>FRP summaries</dt><dd>Qualified measurements and aggregation rules. Missing FRP and valid zero FRP must stay distinct.</dd>
          </dl>
        </aside>
      </div>
    </div>
  );
}
