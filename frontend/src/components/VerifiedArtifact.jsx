export function VerifiedArtifact({ artifact, label, copy, discloseDigest = false }) {
  if (!artifact) return <span className="field__hint">Reference and digest unavailable</span>;

  const isLocator = /^(?:[a-z][a-z0-9+.-]*:\/\/|\/\/|file:|data:|javascript:|mailto:)/i.test(artifact.ref);
  const digest = (
    <>
      <dt>SHA-256</dt>
      <dd>
        <span className="mono artifact-value">{artifact.sha256}</span>
        {copy && (
          <button type="button" className="btn btn--sm" aria-label={`Copy ${label} SHA-256`}
            onClick={() => copy(artifact.sha256)}>Copy SHA-256</button>
        )}
      </dd>
    </>
  );

  return (
    <>
      <dl className="artifact-values">
        <dt>Reference</dt>
        <dd>
          <span className="mono artifact-value">{artifact.ref}</span>
          {copy && !isLocator && (
            <button type="button" className="btn btn--sm" aria-label={`Copy ${label} reference`}
              onClick={() => copy(artifact.ref)}>Copy reference</button>
          )}
        </dd>
        {discloseDigest ? null : digest}
      </dl>
      {discloseDigest ? (
        <details className="technical-details" open>
          <summary>SHA-256 and metadata</summary>
          <dl className="artifact-values">{digest}</dl>
        </details>
      ) : null}
    </>
  );
}
