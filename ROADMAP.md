# Feuille de route CrediSense

Principe : l'IA propose, un humain décide. Chaque action est tracée.

| Tranche | Contenu | État |
|---|---|---|
| 1 | Rôles `client`, `analyst`, `manager` ; accès refusé par défaut | fait |
| 2 | Cycle du dossier : vérification, décision, comité, approuvé ou refusé, débloqué ; journal et messages | fait |
| 3 | Espace demandeur : dépôt, documents, suivi (aucune donnée de risque) | fait |
| 4 | Réseau de dossiers liés (identifiants hachés) et copilote à règles | fait |
| 5 | Performance par étape, données de démonstration | fait |
| 6 | Supabase réel : comptes, Postgres, RLS | à faire (accès requis) |
| 7 | Offre de prêt PDF scellée, notifications e-mail, règles réglables avec backtest, session prolongée | fait (envoi SMTP réel non testé) |
| 8 | Modèle mesuré : évaluation, calibration, seuil, dérive (`/model`) | fait (dérive affichée à partir de 100 dossiers) |
| 9 | Détection d'anomalies | à faire |
| 10 | Agent enquêteur (LLM, repli sur règles) | fait (qwen3:4b trop faible pour la synthèse) |
| 11 | Copilote en texte libre et évaluation du LLM | à faire |
| 12 | Contre-offre calculée | à faire |
