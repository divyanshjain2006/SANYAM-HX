import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { Identifier } from '@/components/Identifier.jsx';
import { EXPERIMENT_ID, BASELINE, MEMBER_STATES, TERMINAL, memberPublicationStatus } from './experimentContract.js';
import { useExperiments } from './experimentContext.js';
import { ExperimentSubmission } from './ExperimentSubmission.jsx';
import { ExperimentComparison } from './ExperimentComparison.jsx';
import { useExperimentSummaries } from './useExperimentSummaries.js';
import { useExperimentDetail } from './useExperimentDetail.js';
import { groupRunTarget } from './groupRunLocation.js';
import './experiments.css';

const STATUS = {
  PLANNED: 'Queued',
  RUNNING: 'In progress',
  COMPLETED: 'All 16 runs completed',
  PARTIAL: 'Finished with incomplete results',
  FAILED: 'Finished without published results',
  ABORTED: 'Stopped without published results',
};

export function ExperimentsPage() {
  const { available, generation, admissions } = useExperiments();
  const { client, systemStatus, refreshSystemStatus } = useApiClient();
  const location = useLocation();
  const requested = new URLSearchParams(location.search).getAll('experiment');
  const initialId = requested.length === 1 && EXPERIMENT_ID.test(requested[0]) ? requested[0] : '';
  const [opening, setOpening] = useState(null);
  const [invalid, setInvalid] = useState(false);
  const current = available && opening?.generation === generation && opening.route === location.key ? opening : null;

  function open(id, admission = null) {
    if (!available) return;
    if (!EXPERIMENT_ID.test(id)) { setInvalid(true); return; }
    setInvalid(false);
    const saved = admissions.get(client.scopeKey);
    const original = saved?.receipt?.experiment_id === id ? saved : null;
    setOpening({ id, admission: admission ?? original, generation, route: location.key });
  }

  return (
    <div className="stack-md">
      <div className="page-header">
        <h2>Grouped sensitivity experiments</h2>
        <p>Inspect how the experimental ALG-01 distance and acquisition time limits change candidate associations in a synthetic dataset.</p>
        <Link to="/studio">Back to Research Studio</Link>
      </div>
      {!available && <section className="panel stack-sm">
        <p role="status">{systemStatus.loading ? 'Checking grouped sensitivity availability…' :
          'Grouped sensitivity is unavailable on this connection.'}</p>
        <button className="btn" type="button" onClick={refreshSystemStatus}>Refresh capabilities</button>
      </section>}
      {current ? <ExperimentDetail key={current.id} id={current.id} admission={current.admission}
        onClose={() => setOpening(null)} /> : <>
        <form className="panel row-wrap" onSubmit={(event) => {
          event.preventDefault();
          open(String(new FormData(event.currentTarget).get('experiment')).trim());
        }}>
          <div className="field">
            <label htmlFor="known-experiment">Experiment ID</label>
            <input id="known-experiment" name="experiment" key={location.key} defaultValue={initialId}
              aria-invalid={invalid} aria-describedby={invalid ? 'experiment-id-error' : undefined} />
            {invalid && <span id="experiment-id-error" role="alert">Enter a valid experiment ID.</span>}
          </div>
          <button type="submit" className="btn" disabled={!available}>Open experiment</button>
        </form>
        <ExperimentSubmission onAccepted={(admission) => open(admission.receipt.experiment_id, admission)} />
        <ExperimentComparison />
      </>}
      <section className="panel stack-sm" aria-label="Scientific limits">
        <p>ALG-01 applies inclusive limits to spherical centroid distances and reported UTC acquisition differences. The configured radius is 6,371,000 m. Time eligibility requires reported minute precision or finer.</p>
        <p>Candidate pairs can share observations. Association counts describe the comparison of observations. Fire identity, burned area, detection accuracy and observation opportunity require separate evidence.</p>
      </section>
    </div>
  );
}

function ExperimentDetail({ id, admission, onClose }) {
  const { client } = useApiClient();
  const { authorize } = useExperiments();
  const navigate = useNavigate();
  const [paused, setPaused] = useState(false);
  const [selected, setSelected] = useState(BASELINE);
  const [compare, setCompare] = useState(false);
  const [retryMember, setRetryMember] = useState(null);
  const heading = useRef(null);
  useEffect(() => heading.current?.focus(), []);
  const { result, refresh } = useExperimentDetail(id, admission, paused);
  const group = result?.group;
  const summaries = useExperimentSummaries(client, group, selected, compare, retryMember);
  const [delayElapsed, setDelayElapsed] = useState(null);
  const retryAt = result?.retryAt;
  useEffect(() => {
    if (!retryAt) return;
    const timer = setTimeout(() => setDelayElapsed(retryAt), Math.max(0, retryAt - Date.now()));
    return () => clearTimeout(timer);
  }, [retryAt]);

  const member = group?.members[selected - 1];
  const run = summaries[selected];
  const finished = group?.members.filter((item) => TERMINAL.includes(item.run_status)).length ?? 0;

  function inspect(path) {
    const selection = authorize(group, member);
    const { to, state } = groupRunTarget(path, selection);
    navigate(to, { state });
  }

  return <>
    <section className="panel stack-sm" aria-label="Group lifecycle">
      <h3 tabIndex={-1} ref={heading}>Experiment</h3>
      <Identifier value={id} label="Experiment ID" />
      <div className="row-wrap">
        <button className="btn" type="button" onClick={onClose}>Back to experiments</button>
        <button className="btn" type="button" onClick={refresh}
          disabled={!result || !!(retryAt && delayElapsed !== retryAt)}>Refresh experiment</button>
        {group && ['PLANNED', 'RUNNING'].includes(group.status) && <button className="btn" type="button"
          onClick={() => setPaused((active) => !active)}>{paused ? 'Resume updates' : 'Pause updates'}</button>}
      </div>
      {!result && <p role="status">Checking experiment details…</p>}
      {result?.error && <ErrorBanner error={result.error} contextLabel="Experiment details unavailable" />}
      {result?.stale && <p>Last confirmed status · {STATUS[result.stale]}. Current results are unavailable.</p>}
      {group && <>
        <p role="status">Synthetic experiment · {STATUS[group.status]} · {finished} of 16 runs finished</p>
        <label>Runs finished <progress value={finished} max={16} /></label>
        <ul className="experiment-lifecycle">{MEMBER_STATES.map((state) => <li key={state}>
          {state} · {group.members.filter((item) => item.run_status === state).length}
        </li>)}</ul>
      </>}
    </section>
    {group && <>
      <div className="experiment-panes">
        <div className="stack-sm">
          <ExperimentComparison group={group} summaries={summaries} selected={selected} onSelect={setSelected} reading={compare} />
          <div className="row-wrap"><button className="btn" type="button" onClick={() => setCompare((active) => !active)}>
            {compare ? 'Hide comparison metrics' : 'Compare published results'}
          </button></div>
        </div>
        <section className="panel stack-sm" aria-labelledby="member-inspection">
          <h3 id="member-inspection">Inspect cell {selected}{selected === BASELINE ? ' · Baseline' : ''}</h3>
          <p>{member.run_status} · {memberPublicationStatus(member, run)}</p>
          {run?.error && <ErrorBanner error={run.error} contextLabel="Member read unavailable"
            onRetry={() => {
              setRetryMember({ group, ordinal: selected });
              refresh();
            }} />}
          {!run && <p role="status">Checking member details…</p>}
          {run?.view?.failure && <p role="status">{run.view.failure.message}</p>}
          {run?.view?.summary && member.result_state === 'VERIFIED' && <p>
            Verified publication · Candidate associations {run.view.summary.association_count}
          </p>}
          <dl className="experiment-provenance">
            <dt>Run ID</dt><dd><Identifier value={member.run_id} label="Run ID" /></dd>
            <dt>Configuration ID</dt><dd>{group.manifest.cells[selected - 1].config_id}</dd>
            <dt>Input fingerprint</dt><dd>{group.manifest.cells[selected - 1].input_fingerprint.encoding}<br />
              {group.manifest.cells[selected - 1].input_fingerprint.sha256}</dd>
            <dt>Scientific result</dt><dd>{member.scientific_result
              ? <>{member.scientific_result.ref}<br />{member.scientific_result.sha256}</> : 'Unavailable'}</dd>
          </dl>
          {run?.view && <details><summary>Member configuration and run provenance</summary>
            <pre className="experiment-json">{JSON.stringify({
              configuration: run.view.configuration,
              started_at: run.view.run.started_at,
              finished_at: run.view.run.finished_at,
              inputs: run.view.run.inputs,
              outputs: run.view.run.outputs,
            }, null, 2)}</pre>
          </details>}
          {run?.view && <div className="row-wrap">
            <button className="btn" type="button" onClick={() => inspect('/runs')}>Inspect in Runs</button>
            <button className="btn" type="button" onClick={() => inspect('/evidence')}>Inspect evidence</button>
            {member.result_state === 'VERIFIED' &&
              <button className="btn" type="button" onClick={() => inspect('/explorer')}>Inspect in Explorer</button>}
          </div>}
        </section>
      </div>
      <section className="panel stack-sm" aria-label="Experiment provenance">
        <h3>Scientific provenance</h3>
        <p>Independent evaluation evidence unavailable.</p>
        <dl className="experiment-provenance">
          <dt>Recipe</dt><dd>{group.recipe_id}</dd>
          <dt>Submitted at</dt><dd>{group.submitted_at}</dd>
          <dt>Dataset revision</dt><dd>{group.manifest.dataset_revision.ref}<br />{group.manifest.dataset_revision.sha256}</dd>
          <dt>Method</dt><dd>{group.manifest.method.algorithm} · {group.manifest.method.version}</dd>
        </dl>
        <details><summary>Immutable experiment manifest</summary>
          <pre className="experiment-json">{JSON.stringify(group.manifest, null, 2)}</pre>
        </details>
      </section>
    </>}
  </>;
}
