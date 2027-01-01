import { investigate, sendQuestions } from "@/app/actions";
import { SubmitButton } from "@/app/submit-button";
import { when, type Investigation } from "@/lib/dossiers";

const TOOLS: Record<string, string> = {
  fiche_de_paie: "Fiche de paie", reseau: "Réseau", budget: "Budget", historique: "Historique", facteurs: "Facteurs du score",
};

type Props = { id: string; result: Investigation | null; closed: boolean; sent: boolean };

export function InvestigationPanel({ id, result, closed, sent }: Props) {
  // Les questions sur les liens entre dossiers ne sont pas proposées : elles révéleraient le contrôle antifraude.
  const hidden = new Set(result?.findings.filter((f) => f.tool === "reseau").map((f) => f.question));
  const draft = result?.questions.filter((q) => !hidden.has(q)).join("\n") ?? "";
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
        {sent && <p className="notice info" role="status">Questions envoyées au demandeur.</p>}
        {result && (
          <>
            <p className="gap">
              <span className="badge neutral">{result.mode === "llm" ? "Rédigé par un modèle de langage local" : "À base de règles"}</span>{" "}
              <span className="muted small">{when(result.created_at)}</span>
            </p>
            <p className="gap">{result.summary}</p>
            {closed ? (
              result.questions.length > 0 && <ul className="gap">{result.questions.map((q) => <li key={q}>{q}</li>)}</ul>
            ) : (
              <form action={sendQuestions.bind(null, id)} className="grid gap">
                <label className="full">
                  Questions à envoyer au demandeur, une par ligne (5 au maximum)
                  <textarea key={result.created_at} name="questions" rows={5} defaultValue={draft} required />
                  <span className="muted small">Relisez : le demandeur les verra telles quelles. Ne mentionnez aucun contrôle antifraude.</span>
                </label>
                <SubmitButton label="Envoyer au demandeur" pending="Envoi…" />
              </form>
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
