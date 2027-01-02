export function WorkspacePageHeader({ title, children, actions }) {
  return (
    <div className="workspace-page-header">
      <div className="page-header">
        <h2>{title}</h2>
        <p>{children}</p>
      </div>
      {actions ? <div className="row-wrap">{actions}</div> : null}
    </div>
  );
}
