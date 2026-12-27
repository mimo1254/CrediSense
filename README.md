# CrediSense

Plateforme agentique de décision de crédit : scoring de risque de défaut +
détection de fraude documentaire, avec décisions explicables (SHAP) et repli
déterministe (fonctionne sans clé API).

**Stack prévue :** FastAPI · LangGraph · scikit-learn / XGBoost · SHAP · Next.js · Supabase.

## Pipeline de décision

`assess` (ML + règles + fusion) → `decide` (seuils : ≥ 0,70 refus, ≥ 0,40 examen manuel) →
`report`. La décision est déterministe. Un LLM local (Ollama, optionnel) rédige seulement
le rapport ; sinon un texte déterministe est renvoyé avec `degraded: true`.

## API

Préparer la base puis démarrer (en local seulement) :

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1
```

| Endpoint | Accès |
|---|---|
| `GET /health` | public |
| `POST /applications/analyze` | analyst, admin |
| `GET /applications/{id}` | analyst, admin |
| `GET /applications` | analyst, admin |

## Fraude documentaire (fiche de paie)

`POST /applications/{id}/documents` (analyst, admin) : envoi d'un PDF (champ `file`, 2 Mo et
5 pages au maximum). Lignes lues : `Employeur :`, `Salaire brut`, `Net à payer`.

| Signal | Effet |
|---|---|
| Revenu déclaré > net + 10 % | examen manuel |
| Net supérieur au brut | examen manuel |
| Même fichier sur une autre demande | examen manuel |
| Logiciel d'édition dans les métadonnées, montant illisible | indice seulement |

Jamais de refus automatique. Le fichier n'est pas conservé. Limites : pas de PDF scanné
(pas d'OCR), formats non prévus illisibles, un faux bien fait n'est pas détecté.

## Sécurité

En place : JWT vérifié (HS256, expiration, audience, émetteur si `SUPABASE_URL`), rôle lu
dans `app_metadata` et refusé par défaut, entrées bornées, corps limité à 64 Ko, erreurs 422
sans les valeurs reçues, documentation coupée si `APP_ENV=production`.

Pas encore en place : limitation de débit, HTTPS (à fournir par le proxy), chiffrement de la
base SQLite, tokens asymétriques (JWKS), audit des dépendances. Ne pas utiliser de données
réelles.

## Lancer les tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

🚧 En construction.
