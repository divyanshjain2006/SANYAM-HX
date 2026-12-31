export function VerifiedArtifact({ artifact, label, copy }) {
  if (!artifact) return <span className="field__hint">Reference and digest unavailable</span>;

  const isLocator = /^(?:[a-z][a-z0-9+.-]*:\/\/|\/\/|file:|data:|javascript:|mailto:)/i.test(artifact.ref);
  return (
    <dl className="artifact-values">
      <dt>Reference</dt>
      <dd>
        <span className="mono artifact-value">{artifact.ref}</span>
        {copy && !isLocator && (
          <button type="button" className="btn btn--sm" aria-label={`Copy ${label} reference`}
            onClick={() => copy(artifact.ref)}>Copy reference</button>
        )}
      </dd>
      <dt>SHA-256</dt>
      <dd>
        <span className="mono artifact-value">{artifact.sha256}</span>
        {copy && (
          <button type="button" className="btn btn--sm" aria-label={`Copy ${label} SHA-256`}
            onClick={() => copy(artifact.sha256)}>Copy SHA-256</button>
        )}
      </dd>
    </dl>
  );
}
