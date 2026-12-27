import Link from "next/link";
import { api, currentRole, errorCode, errorMessage, type RuleInfo } from "@/lib/api";
import { RulesEditor } from "./editor";

export default async function Rules() {
  const response = await api("/rules");
  if (!response.ok) {
    return (
      <div className="narrow stack">
        <h1>Règles de politique</h1>
        <p className="notice" role="alert">{errorMessage(errorCode(response))}</p>
        <p><Link href="/login">Se reconnecter</Link></p>
      </div>
    );
  }
  const rules: RuleInfo[] = await response.json();
  const role = await currentRole();

  return (
    <div className="stack">
      <div>
        <h1>Règles de politique</h1>
        <p className="muted">Elles tournent toujours, à côté du modèle. Examen à partir de 40 % de risque, refus à partir de 70 %.</p>
      </div>
      <RulesEditor rules={rules} canSave={role === "manager" || role === "admin"} />
    </div>
  );
}
