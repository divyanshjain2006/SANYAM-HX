export function PartialPageNotice({ cursor, collection }) {
  if (!cursor) return null;
  return (
    <p className="notice-box notice-box--info" role="note">
      {collection} are partial. The API reports more records than are loaded here.
    </p>
  );
}
