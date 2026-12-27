# CrediSense

Plateforme agentique de décision de crédit : scoring de risque de défaut +
détection de fraude documentaire, avec décisions explicables (SHAP) et repli
déterministe (fonctionne sans clé API).

**Stack prévue :** FastAPI · LangGraph · scikit-learn / XGBoost · SHAP · Next.js · Supabase.

## Pipeline de décision

`assess` (ML + règles + fusion) → `decide` (seuils : ≥ 0,70 refus, ≥ 0,40 examen manuel) →
`report`. La décision est déterministe. Un LLM local (Ollama, optionnel) rédige seulement
le rapport ; sinon un texte déterministe est renvoyé avec `degraded: true`.

## Lancer les tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

🚧 En construction.
