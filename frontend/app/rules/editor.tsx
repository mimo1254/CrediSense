"use client";

import { useActionState } from "react";
import { useFormStatus } from "react-dom";
import { policy, type PolicyState } from "../actions";
import type { Decision, RuleInfo } from "@/lib/api";

const GROUPS = [
  { severity: "knockout", title: "Éliminatoires", note: "Le risque monte à 90 % au moins : refus.", badge: "rejected" },
  { severity: "warn", title: "Alertes", note: "Elles augmentent le risque retenu.", badge: "manual_review" },
  { severity: "info", title: "Informations", note: "Poids faible, à connaître.", badge: "approved" },
] as const;
const VERDICTS: [Decision, string][] = [["approved", "Approuvées"], ["manual_review", "Examen manuel"], ["rejected", "Refusées"]];

function Buttons({ canSave }: { canSave: boolean }) {
  const { pending } = useFormStatus();
  return (
    <div className="actions">
      <button className="btn" name="intent" value="try" disabled={pending}>Essayer sur l’historique</button>
      {canSave && <button className="btn ghost" name="intent" value="save" disabled={pending}>Enregistrer</button>}
    </div>
  );
}

export function RulesEditor({ rules, canSave }: { rules: RuleInfo[]; canSave: boolean }) {
  const [state, action] = useActionState<PolicyState, FormData>(policy, {});
  const result = state.backtest;
  return (
    // onReset : React 19 viderait les réglages saisis après chaque envoi.
    <form action={action} onReset={(e) => e.preventDefault()} className="stack">
      {GROUPS.map((group) => (
        <section key={group.severity} className="card">
          <div className="row">
            <h2>{group.title}</h2>
            <span className="muted">{group.note}</span>
          </div>
          <ul className="rules">
            {rules.filter((rule) => rule.severity === group.severity).map((rule) => (
              <li key={rule.id}>
                <label className="check">
                  <input type="checkbox" name={`on:${rule.id}`} defaultChecked={rule.enabled} />
                  <span>
                    <strong>{rule.title}</strong>
                    <span className="muted block">{rule.condition}</span>
                  </span>
                </label>
                <label className="weight">
                  Poids
                  <input type="number" name={`w:${rule.id}`} defaultValue={rule.weight} min={0} max={5} step={0.1} required />
                </label>
              </li>
            ))}
          </ul>
        </section>
      ))}

      <section className="card" aria-live="polite">
        <h2>Essayer avant d’appliquer</h2>
        <p className="muted gap">
          L’essai rejoue les dossiers passés avec ces réglages et n’enregistre rien. Les signaux des fiches de paie
          sont ignorés. {canSave ? "Enregistrer ne modifie que les prochaines demandes." : "Seul un responsable peut enregistrer."}
        </p>
        <div className="gap"><Buttons canSave={canSave} /></div>
        {state.error && <p className="notice" role="alert">{state.error}</p>}
        {state.saved && <p className="notice info" role="status">Réglages enregistrés.</p>}
        {result && (
          <>
            <div className="compare gap">
              {VERDICTS.map(([key, label]) => (
                <div key={key}>
                  <strong>{result.before[key]} → {result.after[key]}</strong>
                  <span>{label}</span>
                </div>
              ))}
            </div>
            <p className="muted gap">{result.changed.length} verdict(s) changeraient sur {result.total} dossier(s).</p>
            <ul className="evidence">
              {result.changed.slice(0, 10).map((c) => (
                <li key={c.application_id}>
                  <strong>{c.application_id}</strong>
                  {VERDICTS.find(([k]) => k === c.before)?.[1]} → {VERDICTS.find(([k]) => k === c.after)?.[1]}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </form>
  );
}
