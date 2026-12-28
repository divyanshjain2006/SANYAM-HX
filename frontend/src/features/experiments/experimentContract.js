import { ApiClientError } from '@/services/apiErrors.js';
import { RESEARCH_PRESET } from '@/services/api02.js';
import { getRunSubmissionRetrySignature } from '@/services/apiClient.js';
import { isAlg01, readGroupedPublicationEvidence } from '@/services/executionOrigin.js';

export const GRID = Object.freeze({ id: 'alg01-sensitivity-grid', version: '1' });
export const DISTANCES = [500, 1000, 2000, 5000];
export const TIMES = [300, 900, 1800, 3600];
export const BASELINE = 11;
export const CELLS = DISTANCES.flatMap((distance_m, row) => TIMES.map((time_s, column) =>
  ({ ordinal: row * TIMES.length + column + 1, distance_m, time_s })));
export const EXPERIMENT_ID = /^experiment:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
export const TERMINAL = ['COMPLETED', 'FAILED', 'ABORTED'];
export const MEMBER_STATES = ['PLANNED', 'RUNNING', ...TERMINAL];
export const METRICS = {
  association_count: 'Candidate associations',
  eligible_association_count: 'Eligible associations',
  disposition_count: 'Observation dispositions',
  unmatched_observation_count: 'Unmatched observations',
  unevaluated_observation_count: 'Unevaluated observations',
};

const same = (left, right) =>
  getRunSubmissionRetrySignature(null, null, left) === getRunSubmissionRetrySignature(null, null, right);
const sameRef = (left, right) => Boolean(left && right && left.ref === right.ref && left.sha256 === right.sha256);

function integrity(message) {
  return new ApiClientError({ code: 'EXPERIMENT_INTEGRITY', message });
}

export function experimentStatus(members) {
  const states = members.map((member) => member.run_status);
  if (states.every((state) => state === 'PLANNED')) return 'PLANNED';
  if (states.some((state) => !TERMINAL.includes(state))) return 'RUNNING';
  if (states.every((state) => state === 'COMPLETED')) return 'COMPLETED';
  if (states.includes('COMPLETED')) return 'PARTIAL';
  return states.includes('FAILED') ? 'FAILED' : 'ABORTED';
}

export function checkExperiment(view, id, previous = null, admission = null) {
  const { experiment_id, data_origin, manifest, members } = view;
  if (experiment_id !== id || data_origin !== 'SYNTHETIC' || manifest.data_origin !== data_origin ||
      !same(manifest.grid, GRID) || !same(manifest.preset, RESEARCH_PRESET) ||
      view.status !== experimentStatus(members) ||
      new Set(members.map((member) => member.run_id)).size !== CELLS.length ||
      new Set(manifest.cells.map((cell) => cell.config_id)).size !== CELLS.length ||
      CELLS.some(({ ordinal, distance_m, time_s }, index) => {
        const cell = manifest.cells[index];
        const member = members[index];
        return cell.ordinal !== ordinal || cell.distance_m !== distance_m || cell.time_s !== time_s ||
          member.ordinal !== ordinal || (member.result_state === 'VERIFIED' &&
            member.scientific_result.ref !== `${member.run_id}:scientific-result`);
      })) {
    throw integrity('The experiment does not match the fixed synthetic experiment contract.');
  }
  const identity = previous ?? admission?.receipt;
  if (identity && (identity.recipe_id !== view.recipe_id || identity.submitted_at !== view.submitted_at)) {
    throw integrity('The experiment conflicts with its original receipt or detail.');
  }
  if (admission && Object.entries(admission.body).some(([key, value]) => !same(manifest[key], value))) {
    throw integrity('The admitted dataset revision or scientific settings differ from the submission.');
  }
  if (previous && (!same(previous.manifest, manifest) || previous.members.some((old, index) => {
    const current = members[index];
    return old.run_id !== current.run_id ||
      (TERMINAL.includes(old.run_status) && !same(old, current)) ||
      (old.run_status === 'RUNNING' && current.run_status === 'PLANNED');
  }))) {
    throw integrity('The experiment membership or previously confirmed publication changed.');
  }
  return view;
}

export function isFixedConfiguration(config, distance, time) {
  return isAlg01(config) && config.parameters.max_centroid_distance_m === distance &&
    config.max_acquisition_delta_s === time && config.parameters.earth_radius_m === 6371000 &&
    config.time_policy === 'REPORTED_UTC_MINUTE_OR_FINER';
}

export function checkMemberRun(view, group, member) {
  const { run, configuration: config } = view;
  const { manifest } = group;
  const cell = manifest.cells[member.ordinal - 1];
  if (run.run_id !== member.run_id || run.data_origin !== 'SYNTHETIC' ||
      view.dataset_id !== manifest.dataset_id || run.config_id !== cell.config_id ||
      config.config_id !== cell.config_id || !isFixedConfiguration(config, cell.distance_m, cell.time_s) ||
      run.source_commit !== manifest.method.source_commit ||
      !same(run.dependency_versions, manifest.method.dependency_versions) ||
      !sameRef(run.manifest, manifest.dataset_manifest) ||
      ![manifest.dataset_revision, manifest.qualification].every((ref) =>
        run.inputs.some((input) => sameRef(input, ref))) ||
      (TERMINAL.includes(member.run_status) && run.status !== member.run_status) ||
      (run.status === 'COMPLETED' && (member.result_state !== 'VERIFIED' ||
        !run.outputs.some((output) => sameRef(output, member.scientific_result))))) {
    throw integrity('The run does not match the authorized experiment member and publication.');
  }
  return view;
}

export async function verifiedMember(client, group, member, signal) {
  const view = checkMemberRun(await client.getRun(member.run_id, { signal }), group, member);
  const evidenceItems = member.result_state === 'VERIFIED'
    ? await readGroupedPublicationEvidence(client, view, signal) : null;
  return { view, evidenceItems };
}

export function memberPublicationStatus(member, result) {
  if (member.result_state !== 'VERIFIED') return member.result_state;
  if (result?.error) return 'Publication unavailable';
  return result?.view ? 'VERIFIED' : 'Awaiting verification';
}

export function groupDetailRequest(client, id, controller) {
  const timer = setTimeout(() => controller.abort('experiment-timeout'), 35000);
  return client.getExperiment(id, { signal: controller.signal }).finally(() => clearTimeout(timer));
}
