import { useState } from 'react';
import { BASELINE, CELLS, DISTANCES, METRICS, TIMES, memberPublicationStatus } from './experimentContract.js';

function label(member, result, metric) {
  if (!member) return 'Configuration';
  if (member.result_state === 'PENDING') return 'Pending';
  if (member.result_state === 'UNAVAILABLE') return 'Unavailable';
  if (result?.error) return 'Unreadable';
  return result?.view?.summary?.[metric] ?? 'Awaiting summary';
}

export function ExperimentComparison({ group, summaries = {}, selected = BASELINE, onSelect, reading = false }) {
  const [metric, setMetric] = useState('association_count');
  const [showHeatmap, setShowHeatmap] = useState(false);
  const members = group?.members ?? [];
  const cells = group?.manifest.cells ?? CELLS;
  const byCell = (index) => label(members[index], summaries[index + 1], metric);
  const values = cells.map((_cell, index) => byCell(index)).filter((value) => typeof value === 'number');
  const max = values.length ? Math.max(...values) : 0;

  function drawCell(cell, value, enabled, state = '') {
    const name = `Cell ${cell.ordinal}, ${cell.distance_m} m, ${cell.time_s} s${cell.ordinal === BASELINE ? ', baseline' : ''}`;
    const content = <>{cell.ordinal === BASELINE && <strong>Baseline </strong>}{value}</>;
    return enabled ? <button className="experiment-cell" type="button"
      aria-pressed={cell.ordinal === selected} aria-label={`${value}, ${name}${state ? `, ${state}` : ''}`}
      onClick={() => onSelect(cell.ordinal)}>{content}</button> : <span>{content}</span>;
  }

  return (
    <section className="panel stack-sm" aria-labelledby="grid-heading">
      <h3 id="grid-heading">Distance and time comparison</h3>
      {reading && <div className="row-wrap">
        <label htmlFor="experiment-metric">Published metric</label>
        <select id="experiment-metric" value={metric} onChange={(event) => setMetric(event.target.value)}>
          {Object.entries(METRICS).map(([key, title]) => <option value={key} key={key}>{title}</option>)}
        </select>
        <button className="btn" type="button" aria-pressed={showHeatmap}
          onClick={() => setShowHeatmap((active) => !active)}>Sensitivity heatmap</button>
      </div>}
      {reading && <p role="status">{values.length} of 16 configurations have verified summaries.</p>}
      {reading && showHeatmap && <>
        <p>{values.length ? `Scale for ${METRICS[metric].toLowerCase()} · ${max ? `0 to ${max}` : 'zero only'}${values.length < CELLS.length ? ' · available subset' : ''}.`
          : 'The count scale is unavailable while summaries are missing.'} Patterned cells mark nonnumeric states.</p>
        <div className="experiment-heatmap" tabIndex={0} role="region" aria-label="Scrollable sensitivity heatmap">
          <table>
            <caption>{METRICS[metric]} by distance and time limit</caption>
            <thead><tr><th scope="col">Distance</th>{TIMES.map((time) => <th scope="col" key={time}>{time} s</th>)}</tr></thead>
            <tbody>{DISTANCES.map((distance, row) => <tr key={distance}>
              <th scope="row">{distance} m</th>
              {cells.slice(row * TIMES.length, (row + 1) * TIMES.length).map((cell) => {
                const value = byCell(cell.ordinal - 1);
                const count = typeof value === 'number';
                return <td key={cell.ordinal} data-baseline={cell.ordinal === BASELINE}
                  data-numeric={count} style={count ? { '--metric-strength': max ? value / max : 0 } : undefined}>
                  {drawCell(cell, value, !!onSelect)}
                </td>;
              })}
            </tr>)}</tbody>
          </table>
        </div>
      </>}
      <table className="experiment-table">
        <caption>Approved configurations{reading ? ` · ${METRICS[metric]}` : ''}</caption>
        <thead><tr>
          <th scope="col">Cell</th><th scope="col">Distance (m)</th><th scope="col">Time (s)</th>
          {group && <><th scope="col">Lifecycle</th><th scope="col">{reading ? 'Value' : 'Result'}</th></>}
          {onSelect && <th scope="col">Inspect</th>}
        </tr></thead>
        <tbody>{cells.map((cell, index) => {
          const member = members[index];
          return <tr key={cell.ordinal}>
            <th scope="row">{cell.ordinal}{cell.ordinal === BASELINE ? ' · Baseline' : ''}</th>
            <td>{cell.distance_m}</td><td>{cell.time_s}</td>
            {member && <><td>{member.run_status}</td><td>{reading ? byCell(index) : memberPublicationStatus(member, summaries[cell.ordinal])}</td></>}
            {onSelect && <td>{drawCell(cell, 'Inspect', true, `${member.run_status}, ${byCell(index)}`)}</td>}
          </tr>;
        })}</tbody>
      </table>
    </section>
  );
}
