# CrediSense

Plateforme agentique de décision de crédit : scoring de risque de défaut +
détection de fraude documentaire, avec décisions explicables (SHAP) et repli
déterministe (fonctionne sans clé API).

**Stack :** FastAPI · LangGraph · scikit-learn · SHAP · SQLAlchemy / Alembic · Next.js ·
tokens Supabase.

## Démarrage avec Docker

Créer `.env` à partir de `.env.example`, renseigner `SUPABASE_JWT_SECRET` (32 caractères
minimum), puis :

```powershell
docker compose up -d --build
```

Interface : http://localhost:3000. Si le port 8000 ou 3000 est pris : `API_PORT` / `WEB_PORT`
dans `.env`. Token de démonstration (sans compte Supabase) :

```powershell
.\.venv\Scripts\python.exe -m scripts.dev_token
```

`dev_token` refuse de fonctionner si `APP_ENV=production` dans `.env`. Avec `SUPABASE_URL`
et `SUPABASE_ANON_KEY`, la page de connexion demande e-mail et mot de passe ; le rôle
`analyst` ou `admin` doit être dans `app_metadata`.

## Sans Docker

## Pipeline de décision

`assess` (ML + règles + fusion) → `decide` (seuils : ≥ 0,70 refus, ≥ 0,40 examen manuel) →
`report`. La décision est déterministe. Un LLM local (Ollama, optionnel) rédige seulement
le rapport ; sinon un texte déterministe est renvoyé avec `degraded: true`.

Préparer la base puis démarrer l'API :

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1
```

Puis l'interface, dans un second terminal :

```powershell
cd frontend; npm install; npm run dev
```

## API

| Endpoint | Accès |
|---|---|
| `GET /health` | public |
| `POST /applications/analyze` | analyst, admin |
| `GET /applications/{id}` | analyst, admin |
| `GET /applications` (filtres `decision`, `q`) | analyst, admin |
| `GET /applications/{id}/documents` | analyst, admin |
| `GET /stats` | analyst, admin |
| `GET /rules`, `POST /rules/preview` | analyst, admin |

## Parcours et rôles

| Rôle (`app_metadata.role`) | Accès |
|---|---|
| `client` | dépose une demande, envoie sa fiche de paie, suit son dossier ; aucune donnée de risque |
| `analyst` | étudie, commente, décide ; envoie les gros dossiers au comité |
| `manager`, `admin` | en plus : décide au comité (50 000 DT et plus, ou avis contraire au moteur) et débloque |

Étapes : vérification, décision, comité, approuvé ou refusé, débloqué. Le moteur recommande,
un humain décide, chaque action est journalisée. Aller contre la recommandation exige une justification.

Questions au demandeur : depuis l'onglet Enquête, l'analyste relit et envoie 1 à 5 questions. Le demandeur les voit dans son espace, reçoit un e-mail sans leur contenu et répond par un message.

Démo locale : `python -m scripts.dev_token client|analyst|manager`. Données fictives :
`docker compose exec api python -m scripts.seed_demo --demo-ok`.

Endpoints ajoutés : `/me`, `/dossiers`, `/dossiers/{id}`, `/dossiers/{id}/transition`,
`/dossiers/{id}/messages`, `/dossiers/{id}/investigation`,
`/dossiers/{id}/questions`, `/network`, `/performance`, `/client/applications`.

## Supabase (comptes et base)

1. `.env` : `SUPABASE_URL`, `SUPABASE_ANON_KEY` (clé publique), et pour le script seulement
   `SUPABASE_SERVICE_ROLE_KEY`.
2. `python -m scripts.manage_users create-demo` crée trois comptes et affiche leurs mots de passe
   une seule fois ; `set-role <e-mail> <rôle>` change un rôle.
3. Base Postgres (facultatif) : `DATABASE_URL` avec l'URI « Session pooler ». Les migrations
   tournent au démarrage et activent la sécurité par ligne sur chaque table.

## Offre, e-mails et réglage des règles

- **Offre PDF** : disponible après approbation, scellée (HMAC, `IDENTIFIER_SECRET`). Son QR code
  ouvre `/verify/{dossier}` (page publique, aucun nom affiché). Adresse du lien : `PUBLIC_APP_URL`.
  Document de démonstration, sans valeur contractuelle.
- **E-mails** : au changement d'étape et aux messages visibles. Sans `SMTP_HOST`, ils sont
  enregistrés comme « simulés ». `NOTIFY_ALLOWLIST` limite les destinataires réels.
- **Règles** : un responsable change poids et activation après un essai sur l'historique
  (`/rules`), sans modifier le code.
- **Session** : avec Supabase, elle se renouvelle seule pendant 8 heures.

## Le modèle, mesuré

`python -m app.ml.train` découpe les données (60 % entraînement, 20 % validation, 20 % test),
calibre seulement si la validation s'améliore, et joint une fiche au modèle. La page `/model`
montre AUC, calibration, coût par seuil (hypothèse : défaut manqué = 5 fausses alertes),
variables influentes et dérive (PSI). Données synthétiques : ces chiffres ne disent rien
d'un vrai portefeuille.

## Agent enquêteur

Boucle LangGraph : choisir un outil, observer, recommencer, rédiger (`app/agents/investigator.py`).
Cinq outils déterministes ; fiche de paie et réseau sont imposés ; les constats et leurs preuves
sont produits par le code. Le modèle de langage (Ollama, `OLLAMA_MODEL`) choisit l'ordre et rédige,
seulement sur un dossier ambigu. Synthèse rejetée si elle contient un nombre inventé ou recopie la
consigne. Sans modèle ou en cas d'échec : règles. Il ne décide jamais. Essai avec `qwen3:4b` :
choix d'outils correct, synthèse de mauvaise qualité ; il faut un modèle plus capable.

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

En place : JWT vérifié (HS256 ou ES256/RS256 via les clés du projet, expiration, audience,
émetteur si `SUPABASE_URL`), rôle lu dans `app_metadata` et refusé par défaut, 30 écritures
par minute et par utilisateur, entrées bornées, corps limité à 64 Ko (2 Mo pour les PDF),
erreurs 422 sans les valeurs reçues, documentation coupée en production. Interface : token en
cookie `httpOnly`, appels à l'API côté serveur, en-têtes CSP.

Pas en place : HTTPS (à fournir par un proxy), chiffrement de la base SQLite, audit des
dépendances Python, scan de sécurité approfondi. La limite de débit vaut pour un seul
processus. Modèle entraîné sur données synthétiques. Ne pas utiliser de données réelles.

## Lancer les tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

La CI GitHub (`.github/workflows/ci.yml`) lance les tests, le build web, `npm audit` et la
construction des images.
