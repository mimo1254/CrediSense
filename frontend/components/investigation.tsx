import { investigate } from "@/app/actions";
import { SubmitButton } from "@/app/submit-button";
import { when, type Investigation } from "@/lib/dossiers";

const TOOLS: Record<string, string> = {
  fiche_de_paie: "Fiche de paie", reseau: "Réseau", budget: "Budget", historique: "Historique", facteurs: "Facteurs du score",
};

export function InvestigationPanel({ id, result, closed }: { id: string; result: Investigation | null; closed: boolean }) {
  return (
    <>
      <section className="card">
        <h2>Agent enquêteur</h2>
        <p className="muted gap">Il consulte des outils, rassemble les preuves et propose des questions. Il ne décide jamais.</p>
        {!closed && (
          <form action={investigate.bind(null, id)} className="grid gap">
            <SubmitButton label={result ? "Relancer l’enquête" : "Lancer l’enquête"} pending="Enquête en cours…" />
          </form>
        )}
        {result && (
          <>
            <p className="gap">
              <span className="badge neutral">{result.mode === "llm" ? "Rédigé par un modèle de langage local" : "À base de règles"}</span>{" "}
              <span className="muted small">{when(result.created_at)}</span>
            </p>
            <p className="gap">{result.summary}</p>
            {result.questions.length > 0 && (
              <>
                <h3 className="gap">Questions à poser</h3>
                <ul>{result.questions.map((q) => <li key={q}>{q}</li>)}</ul>
              </>
            )}
          </>
        )}
      </section>
      {result && (
        <div className="split">
          <section className="card">
            <h2>Démarche de l’agent</h2>
            <ol className="evidence">
              {result.steps.map((s) => (
                <li key={s.tool}>
                  <strong>{TOOLS[s.tool] ?? s.tool} ({s.chosen_by === "llm" ? "choisi par le modèle" : "procédure"})</strong>
                  {s.reason}
                </li>
              ))}
            </ol>
          </section>
          <section className="card">
            <h2>Preuves</h2>
            <ul className="evidence">
              {result.findings.map((f, i) => (
                <li key={i}>
                  <strong>{f.title} {f.attention && <span className="badge manual_review">À vérifier</span>}</strong>
                  {f.evidence}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </>
  );
}
