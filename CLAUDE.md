# CrediSense — Contrat de qualité (lu par Claude Code)

Plateforme agentique de décision de crédit : scoring de risque de défaut +
détection de fraude documentaire, décisions **explicables**, avec **repli
déterministe** (l'app fonctionne sans clé API).

## Règles NON négociables
- **Typage** : Python typé partout ; **Pydantic** pour TOUS les contrats de données
  (entrées/sorties d'API, états d'agents, sorties LLM).
- **Explicabilité** : aucune décision opaque. Chaque score / alerte renvoie la **preuve**
  et la donnée qui l'a déclenchée.
- **Dégradation gracieuse** : l'app démarre et répond même **sans clé API** et sans
  service externe (repli déterministe à base de règles, signalé dans la réponse).
- **Sécurité** : auth par token ; **RBAC refusé par défaut** ; ne jamais faire confiance
  à un rôle fourni par le client ; secrets uniquement via variables d'environnement.
- **Tests** : `pytest` pour chaque module métier ; **lancer les tests et montrer la
  sortie réelle** avant de déclarer « fait ».
- **Git** : deux branches — `main` (stable, toujours saine) et `dev` (intégration, là où
  on développe). Commits atomiques et messages clairs ; on merge `dev` → `main` quand une
  étape est stable.
- **Docs** : `README`, `Dockerfile` et `.env.example` tenus à jour.

## Priorités qualité (dans l'ordre)
Correction · Sécurité · Maintenabilité · Performance · Scalabilité · Documentation.

## Stack
FastAPI · LangGraph · scikit-learn / XGBoost · SHAP · SQLAlchemy / Alembic ·
Next.js · Supabase (JWT).

## Méthode de travail
Petites tranches validées, **contrats (schémas) d'abord**. Proposer un plan avant toute
modification importante.
