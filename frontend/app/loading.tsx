export default function Loading() {
  return (
    <div className="stack" role="status">
      <span className="sr-only">Chargement…</span>
      <div className="skeleton" style={{ height: "3rem", maxWidth: "20rem" }} />
      <div className="skeleton" style={{ height: "8rem" }} />
      <div className="skeleton" style={{ height: "16rem" }} />
    </div>
  );
}
