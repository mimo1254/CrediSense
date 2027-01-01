import { when, type DossierEvent } from "@/lib/dossiers";

const AUTHORS: Record<string, string> = {
  client: "Demandeur", analyst: "Analyste", manager: "Responsable", admin: "Administrateur", system: "Moteur",
};

export function Timeline({ events, staff }: { events: DossierEvent[]; staff?: boolean }) {
  return (
    <ol className="timeline">
      {events.map((e, i) => (
        <li key={i} className={e.kind === "message" || e.kind === "questions" ? "message" : undefined}>
          <p>{e.text}</p>
          <span className="muted small">
            {AUTHORS[e.role] ?? e.role}, {when(e.created_at)}
            {staff && e.visible_to_client ? ", visible par le demandeur" : ""}
          </span>
        </li>
      ))}
    </ol>
  );
}
