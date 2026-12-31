import { createHash } from 'node:crypto';
import { expect, it, vi } from 'vitest';
import examples from '@contracts/examples/synthetic_api_v1.json';
import members from './fixtures/ux06-synthetic.json';
import fixtures from './fixtures/ux07-identity.json';
import { validateOperationResponse } from '@/services/contractValidator.js';
import { inspectEvidence } from '@/services/evidenceInspection.js';

const accepted = Object.fromEntries(examples.cases.map(({ name, operation_id, response }) =>
  [name, { operation_id, response }]));
const run = accepted.synthetic_run_completed.response.body;
const grouped = members.members['11'];
const availableExport = structuredClone(accepted.synthetic_export_metadata);
Object.assign(availableExport.response.body.items[0], {
  format: 'JSON',
  status: 'AVAILABLE',
  media_type: 'application/json',
  artifact: run.run.outputs[0],
  unit_note: 'Synthetic association fixture metadata.',
  limitations: ['Offline fixture with no artifact delivery.'],
});
const duplicateConflict = structuredClone(availableExport);
const outputRow = duplicateConflict.response.body.items[0];
duplicateConflict.response.body.items.splice(1, 0, {
  ...outputRow,
  format: 'CSV',
  media_type: 'text/csv',
  artifact: { ...outputRow.artifact, sha256: 'e'.repeat(64) },
});

const sources = {
  run: accepted.synthetic_run_completed,
  evidence: accepted.synthetic_manifest_metadata,
  exports: accepted.synthetic_export_metadata,
  availableExport,
  duplicateConflict,
  groupedEvidence: grouped.evidence,
};

function replaceAt(body, pointer, value) {
  const path = pointer.slice(1).split('/');
  const key = path.pop();
  const parent = path.reduce((node, segment) => node[segment], body);
  expect(Object.hasOwn(parent, key)).toBe(true);
  parent[key] = value;
}

const rejected = {
  'F10.2-other-run': /another run/,
  'F10.2-wrong-origin': /another run or origin/,
  'F10.3-other-run': /another run/,
  'F10.3-wrong-config': /another configuration/,
  'F10.3-wrong-origin': /another run or origin/,
  'F10.4-input-conflict': /digest conflicts/,
  'F10.5-wrong-run-view': /does not match/,
  'F10.5-wrong-dataset': /does not match/,
  'F10.5-wrong-input-ref': /manifest reference does not match/,
  'F10.6-output-conflict': /digest conflicts/,
  'F10.6-duplicate-conflict': /digest conflicts/,
};

function inspection(data = {}) {
  const view = data.view ?? run;
  return {
    client: {
      getRun: vi.fn(async () => view),
      listEvidence: vi.fn(async () => data.evidence ?? accepted.synthetic_manifest_metadata.response.body),
      listExports: vi.fn(async () => data.exports ?? accepted.synthetic_export_metadata.response.body),
    },
    runId: data.runId ?? run.run.run_id,
    datasetId: data.datasetId ?? run.dataset_id,
    ledger: new Map(),
    ledgerKey: 'fixture',
    signal: new AbortController().signal,
    isCurrent: () => true,
  };
}

it.each(fixtures.variants)('$id verifies or withholds declared metadata', async (variant) => {
  const { operation_id, response } = structuredClone(sources[variant.source]);
  const body = response.body;
  for (const [pointer, value] of Object.entries(variant.replace ?? {})) {
    replaceAt(body, pointer, value);
  }
  expect(validateOperationResponse(operation_id, 200, body).valid).toBe(true);
  const computed = variant.source === 'groupedEvidence';
  const args = inspection({
    view: operation_id === 'getRun' ? body : computed ? grouped.run.response.body : run,
    runId: computed ? grouped.run.response.body.run.run_id : undefined,
    datasetId: computed ? grouped.run.response.body.dataset_id : undefined,
    evidence: operation_id === 'listEvidence' ? body : undefined,
    exports: operation_id === 'listExports' ? body : computed ? { items: [], next_cursor: null } : undefined,
  });
  if (rejected[variant.id]) {
    await expect(inspectEvidence(args)).rejects.toThrow(rejected[variant.id]);
    return;
  }
  const snapshot = await inspectEvidence(args);
  const row = (operation_id === 'listExports' ? snapshot.exportItems : snapshot.evidenceItems)[variant.item ?? 0];
  if (variant.id === 'F10.4-output-conflict') {
    expect(snapshot.publicationError.message).toMatch(/output manifest/);
    expect(snapshot.visibleOutputs).toEqual([]);
    expect(snapshot.evidenceItems.filter((item) => item.kind === 'OUTPUT_MANIFEST' && item.artifact)).toEqual([]);
    expect(snapshot.evidenceItems[0].artifact).toEqual(grouped.run.response.body.run.manifest);
    return;
  }
  if (variant.id === 'F10.6-unbound-export' || variant.id === 'F10.1-exports') {
    expect(row.artifact).toBeNull();
  } else {
    expect(row.artifact).toEqual(response.body.items[variant.item ?? 0].artifact);
  }
});

it('preserves the grouped proof and never calls the direct export or evidence routes for a verified snapshot', async () => {
  const { run: groupRun, evidence } = grouped;
  const view = groupRun.response.body;
  const args = inspection({ runId: view.run.run_id, datasetId: view.dataset_id });
  args.grouped = { publication: { view, evidenceItems: evidence.response.body.items } };
  const snapshot = await inspectEvidence(args);
  expect(snapshot.canCopy).toBe(true);
  expect(snapshot.exportItems).toEqual([]);
  expect(args.client.listExports).not.toHaveBeenCalled();
  expect(args.client.listEvidence).not.toHaveBeenCalled();
});

it('rejects a consistently changed immutable declaration and restores the established one', async () => {
  const args = inspection();
  await inspectEvidence(args);
  const updated = structuredClone(run);
  updated.run.manifest.sha256 = 'f'.repeat(64);
  args.client.getRun.mockResolvedValue(updated);
  const evidence = structuredClone(accepted.synthetic_manifest_metadata.response.body);
  evidence.items[0].artifact = updated.run.manifest;
  args.client.listEvidence.mockResolvedValue(evidence);
  await expect(inspectEvidence(args)).rejects.toThrow(/previously verified/);
  args.client.getRun.mockResolvedValue(run);
  args.client.listEvidence.mockResolvedValue(accepted.synthetic_manifest_metadata.response.body);
  await expect(inspectEvidence(args)).resolves.toMatchObject({ canCopy: true });
});

it('drops late inspection replies without recording a new declaration', async () => {
  const args = inspection();
  const reply = Promise.withResolvers();
  let current = true;
  args.isCurrent = () => current;
  args.client.listEvidence.mockReturnValue(reply.promise);
  const load = inspectEvidence(args);
  current = false;
  reply.resolve(accepted.synthetic_manifest_metadata.response.body);
  expect(await load).toBeNull();
  expect(args.ledger.size).toBe(0);
});

it.each([
  ['association falsely labelled as a validation report', 'VALIDATION_REPORT', run.run.outputs[0]],
  ['input digest claimed in an incompatible exclusion role', 'EXCLUSION_REPORT', run.run.manifest],
  ['report-like reference lacking a trusted role declaration', 'VALIDATION_REPORT',
    { ref: 'fixture:validation-report', sha256: 'a'.repeat(64) }],
])('withholds %s and preserves the independently bound input', async (_label, kind, artifact) => {
  const evidence = structuredClone(accepted.synthetic_manifest_metadata.response.body);
  evidence.items.push({ ...evidence.items[0], id: 'report-role-witness', kind, artifact });
  expect(validateOperationResponse('listEvidence', 200, evidence).valid).toBe(true);
  const snapshot = await inspectEvidence(inspection({ evidence }));
  expect(snapshot.evidenceItems[0].artifact).toEqual(run.run.manifest);
  expect(snapshot.evidenceItems[1]).toMatchObject({ kind, artifact: null });
  expect(snapshot.visibleOutputs).toEqual(run.run.outputs);
});

function computedResponses() {
  const view = structuredClone(grouped.run.response.body);
  const evidence = structuredClone(grouped.evidence.response.body);
  const scientific = view.run.outputs.find(({ ref }) => ref.endsWith(':scientific-result'));
  const exports = { items: [{ ...availableExport.response.body.items[0],
    run_id: view.run.run_id, config_id: view.run.config_id, artifact: scientific,
  }], next_cursor: null };
  return { view, evidence, exports, scientific, input: evidence.items.find((row) => row.kind === 'INPUT_MANIFEST') };
}

it.each(['missing origin', 'missing output manifest', 'contradictory output manifest'])(
  'withdraws ordinary output display and export copy on %s, then recovers',
  async (change) => {
    const { view, evidence, exports, scientific, input } = computedResponses();
    const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
    expect((await inspectEvidence(args)).exportItems[0].artifact).toEqual(scientific);
    const next = structuredClone(view);
    const nextEvidence = structuredClone(evidence);
    if (change === 'missing origin') next.run.execution_parameters = {};
    if (change === 'missing output manifest') nextEvidence.items = [input];
    if (change === 'contradictory output manifest') {
      nextEvidence.items.find((row) => row.kind === 'OUTPUT_MANIFEST').artifact.sha256 = 'a'.repeat(64);
    }
    args.client.getRun.mockResolvedValue(next);
    args.client.listEvidence.mockResolvedValue(nextEvidence);
    const snapshot = await inspectEvidence(args);
    expect(snapshot.canShowOutputs).toBe(false);
    expect(snapshot.visibleOutputs).toEqual([]);
    expect(snapshot.evidenceItems.find((row) => row.kind === 'INPUT_MANIFEST').artifact).toEqual(input.artifact);
    expect(snapshot.evidenceItems.every((row) => row.kind !== 'OUTPUT_MANIFEST' || row.artifact === null)).toBe(true);
    expect(snapshot.exportItems[0]).toMatchObject({ status: 'AVAILABLE', artifact: null });
    args.client.getRun.mockResolvedValue(view);
    args.client.listEvidence.mockResolvedValue(evidence);
    const restored = await inspectEvidence(args);
    expect(restored.canShowOutputs).toBe(true);
    expect(restored.exportItems[0].artifact).toEqual(scientific);
  },
);

it('does not bind an unverified output digest before the first complete publication read', async () => {
  const { view, evidence, exports, scientific, input } = computedResponses();
  const unverified = structuredClone(view);
  unverified.run.execution_parameters = {};
  unverified.run.outputs.find(({ ref }) => ref === scientific.ref).sha256 = 'b'.repeat(64);
  const args = inspection({ view: unverified, evidence: { items: [input], next_cursor: null },
    exports, runId: view.run.run_id, datasetId: view.dataset_id });
  expect((await inspectEvidence(args)).visibleOutputs).toEqual([]);
  args.client.getRun.mockResolvedValue(view);
  args.client.listEvidence.mockResolvedValue(evidence);
  expect((await inspectEvidence(args)).exportItems[0].artifact).toEqual(scientific);
});

it('drops a delayed full publication response after the inspection is retired', async () => {
  const { view, evidence, exports } = computedResponses();
  const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
  const second = Promise.withResolvers();
  const reached = Promise.withResolvers();
  args.client.listEvidence.mockResolvedValueOnce({ items: [evidence.items[0]], next_cursor: 'more' })
    .mockImplementationOnce(() => { reached.resolve(); return second.promise; });
  let current = true;
  args.isCurrent = () => current;
  const pending = inspectEvidence(args);
  await reached.promise;
  current = false;
  second.resolve({ items: evidence.items.slice(1), next_cursor: null });
  expect(await pending).toBeNull();
  expect(args.ledger.size).toBe(0);
});

it('preserves matching input provenance when an output row claims the same artifact', async () => {
  const { view, evidence, exports, input } = computedResponses();
  const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
  expect((await inspectEvidence(args)).canShowOutputs).toBe(true);
  const badOutput = { ...evidence.items[1], artifact: input.artifact };
  args.client.listEvidence.mockResolvedValueOnce({ items: [badOutput], next_cursor: 'input' })
    .mockResolvedValueOnce({ items: [input], next_cursor: null });
  const result = await inspectEvidence(args);
  expect(result.publicationError.message).toMatch(/output declaration reuses an input/);
  expect(result.visibleManifest).toEqual(input.artifact);
  expect(result.evidenceItems).toEqual([input]);
  expect(result.visibleOutputs).toEqual([]);
  expect(result.exportItems[0].artifact).toBeNull();

  args.client.listEvidence.mockResolvedValueOnce({ items: [badOutput], next_cursor: 'input' })
    .mockResolvedValueOnce({
      items: [{ ...input, artifact: { ...input.artifact, sha256: 'd'.repeat(64) } }],
      next_cursor: null,
    });
  await expect(inspectEvidence(args)).rejects.toMatchObject({ code: 'EVIDENCE_IDENTITY_CONFLICT',
    message: expect.stringContaining('conflicting artifact digests') });
});

it.each([false, true])('checks input evidence after multiple output conflicts (bad input: %s)', async (badInput) => {
  const { view, evidence, exports, input } = computedResponses();
  const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
  const output = evidence.items.find(({ kind }) => kind === 'OUTPUT_MANIFEST');
  const alias = { ...output, id: 'input-alias', artifact: input.artifact };
  const conflict = { ...output, artifact: { ...output.artifact, sha256: 'a'.repeat(64) } };
  const laterInput = badInput ? { ...input, artifact: { ...input.artifact, sha256: 'd'.repeat(64) } } : input;
  args.client.listEvidence.mockResolvedValueOnce({ items: [alias], next_cursor: 'conflict' })
    .mockResolvedValueOnce({ items: [conflict, input], next_cursor: 'last-input' })
    .mockResolvedValueOnce({ items: [laterInput], next_cursor: null });

  if (badInput) {
    await expect(inspectEvidence(args)).rejects.toThrow(/digest conflicts/);
  } else {
    const result = await inspectEvidence(args);
    expect(result.evidenceItems).toEqual([input]);
    expect(result.canCopy).toBe(true);
    expect(result.visibleOutputs).toEqual([]);
    expect(result.exportItems[0].artifact).toBeNull();
    expect(result.publicationError.message).toMatch(/conflicts with the run output manifest/);
  }
  expect(args.client.listEvidence.mock.calls.map(([, query]) => query.cursor)).toEqual([
    undefined, 'conflict', 'last-input',
  ]);
});

it.each([
  ['input first', false, false],
  ['output first', true, false],
  ['same page', false, true],
])('rejects a duplicate identity with contradictory roles, %s', async (_label, reverse, samePage) => {
  const { view, evidence, exports, input } = computedResponses();
  const output = evidence.items.find(({ kind }) => kind === 'OUTPUT_MANIFEST');
  const conflicting = { ...output, id: input.id, artifact: { ...output.artifact, sha256: 'c'.repeat(64) } };
  const [first, second] = reverse ? [conflicting, input] : [input, conflicting];
  const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
  args.client.listEvidence.mockResolvedValueOnce({ items: samePage ? [first, second] : [first],
    next_cursor: samePage ? null : 'later' }).mockResolvedValueOnce({ items: [second], next_cursor: null });

  await expect(inspectEvidence(args)).rejects.toMatchObject({ code: 'EVIDENCE_IDENTITY_CONFLICT',
    message: expect.stringContaining('conflicting records for the same ID') });
  expect(args.ledger.size).toBe(0);
});

it.each(['exact repeat', 'changed digest', 'changed role', 'repeated cursor'])(
  'checks all pages for ordinary Evidence without a computed publication, %s',
  async (variant) => {
    const [input] = accepted.synthetic_manifest_metadata.response.body.items;
    const second = structuredClone(input);
    if (variant === 'changed digest') second.artifact.sha256 = 'c'.repeat(64);
    if (variant === 'changed role') second.kind = 'VALIDATION_REPORT';
    const args = inspection();
    args.client.listEvidence.mockResolvedValueOnce({ items: [input], next_cursor: 'later' })
      .mockResolvedValueOnce({ items: [second], next_cursor: variant === 'repeated cursor' ? 'later' : null });
    if (variant === 'exact repeat') {
      await expect(inspectEvidence(args)).resolves.toMatchObject({ evidenceItems: [input], canCopy: true });
    } else {
      await expect(inspectEvidence(args)).rejects.toMatchObject({ code: 'EVIDENCE_IDENTITY_CONFLICT' });
      expect(args.ledger.size).toBe(0);
    }
  },
);

it.each([
  ['digest', false], ['digest', true], ['reference', false], ['description', true],
])('keeps ordinary input through an output-only duplicate with a changed %s (reversed: %s)', async (field, reverse) => {
  const { view, evidence, exports, input } = computedResponses();
  const output = evidence.items.find(({ kind }) => kind === 'OUTPUT_MANIFEST');
  const disputed = structuredClone(output);
  if (field === 'digest') disputed.artifact.sha256 = 'c'.repeat(64);
  if (field === 'reference') disputed.artifact.ref = input.artifact.ref;
  if (field === 'description') disputed.description += ' Changed.';
  const [first, second] = reverse ? [disputed, output] : [output, disputed];
  const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
  args.client.listEvidence.mockResolvedValueOnce({ items: [first], next_cursor: 'second' })
    .mockResolvedValueOnce({ items: [second], next_cursor: 'input' })
    .mockResolvedValueOnce({ items: [input], next_cursor: null });
  const snapshot = await inspectEvidence(args);
  expect(snapshot.evidenceItems).toEqual([input]);
  expect(snapshot.canCopy).toBe(true);
  expect(snapshot.canShowOutputs).toBe(false);
  expect(snapshot.visibleOutputs).toEqual([]);
  expect(snapshot.exportItems[0].artifact).toBeNull();
  expect(snapshot.publicationError.message).toMatch(/same ID/);
});

it.each(['input duplicate', 'cross-role collision', 'cursor cycle', 'malformed page'])(
  'never releases input after an output-only duplicate followed by %s',
  async (variant) => {
    const { view, evidence, exports, input } = computedResponses();
    const output = evidence.items.find(({ kind }) => kind === 'OUTPUT_MANIFEST');
    const disputed = { ...output, artifact: { ...output.artifact, sha256: 'c'.repeat(64) } };
    const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
    const inputDuplicate = { ...input, description: 'Different input evidence.' };
    const crossRole = { ...output, id: input.id };
    const terminal = {
      'input duplicate': { items: [inputDuplicate], next_cursor: null },
      'cross-role collision': { items: [crossRole], next_cursor: null },
      'cursor cycle': { items: [], next_cursor: 'later' },
      'malformed page': { items: [input] },
    };
    args.client.listEvidence.mockResolvedValueOnce({ items: [input, output, disputed], next_cursor: 'later' })
      .mockResolvedValueOnce(terminal[variant]);
    await expect(inspectEvidence(args)).rejects.toMatchObject({ code: 'EVIDENCE_IDENTITY_CONFLICT' });
    expect(args.ledger.size).toBe(0);
  },
);

function setManifestDigest(entries, manifest) {
  const bytes = JSON.stringify(entries.map(({ ref, sha256 }) => ({ ref, sha256 })));
  manifest.sha256 = createHash('sha256').update(bytes).digest('hex');
}

const extraOutput = (id) => ({ ref: id + ':fixture-extra', sha256: 'd'.repeat(64) });

it.each(['added', 'removed', 'different reference', 'different digest', 'reordered entries', 'duplicate reference'])(
  'withholds %s output declarations under the old manifest and restores the verified set',
  async (change) => {
    const { view, evidence, exports, input } = computedResponses();
    const args = inspection({ view, evidence, exports, runId: view.run.run_id, datasetId: view.dataset_id });
    expect((await inspectEvidence(args)).visibleOutputs).toEqual(view.run.outputs);
    const next = structuredClone(view);
    const entries = next.run.outputs;
    if (change === 'added') entries.push(extraOutput(view.run.run_id));
    if (change === 'removed') entries.shift();
    if (change === 'different reference') entries[0].ref += '-substituted';
    if (change === 'different digest') entries[0].sha256 = 'e'.repeat(64);
    if (change === 'reordered entries') [entries[0], entries[1]] = [entries[1], entries[0]];
    if (change === 'duplicate reference') entries.push({ ...entries[0], sha256: 'e'.repeat(64) });
    args.client.getRun.mockResolvedValue(next);
    const result = await inspectEvidence(args);
    expect(result.publicationError).toMatchObject({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE' });
    expect(result.visibleOutputs).toEqual([]);
    expect(result.exportItems[0].artifact).toBeNull();
    expect(result.evidenceItems[0].artifact).toEqual(input.artifact);
    args.client.getRun.mockResolvedValue(view);
    expect((await inspectEvidence(args)).visibleOutputs).toEqual(view.run.outputs);
  },
);

it('admits a new complete output set only when the canonical digest and evidence agree', async () => {
  const { view, evidence, exports, input } = computedResponses();
  const pending = { ...view, summary: null, run: { ...view.run, status: 'PLANNED', outputs: [] } };
  const args = inspection({ view: pending, evidence: { items: [input], next_cursor: null },
    exports, runId: view.run.run_id, datasetId: view.dataset_id });
  expect((await inspectEvidence(args)).visibleOutputs).toEqual([]);
  const manifest = view.run.outputs.pop();
  const extra = extraOutput(view.run.run_id);
  view.run.outputs.push(extra);
  setManifestDigest(view.run.outputs, manifest);
  // The self declaration is excluded from the digest and its wire position is immaterial.
  view.run.outputs.unshift(manifest);
  evidence.items[1].artifact = { sha256: manifest.sha256, ref: manifest.ref };
  exports.items[0].artifact = extra;
  args.client.getRun.mockResolvedValue(view);
  args.client.listEvidence.mockResolvedValue(evidence);
  const verified = await inspectEvidence(args);
  expect(verified.visibleOutputs).toEqual(view.run.outputs);
  expect(verified.exportItems[0].artifact).toEqual(extra);

  const changed = structuredClone(view);
  const nextManifest = changed.run.outputs.shift();
  changed.run.outputs.push({ ref: view.run.run_id + ':later', sha256: 'f'.repeat(64) });
  setManifestDigest(changed.run.outputs, nextManifest);
  changed.run.outputs.push(nextManifest);
  args.client.getRun.mockResolvedValue(changed);
  args.client.listEvidence.mockResolvedValue({ items: [input, { ...evidence.items[1], artifact: nextManifest }], next_cursor: null });
  const rejected = await inspectEvidence(args);
  expect(rejected.publicationError.message).toMatch(/previously verified publication/);
  expect(rejected.visibleOutputs).toEqual([]);
  expect(rejected.visibleManifest).toEqual(input.artifact);
});
