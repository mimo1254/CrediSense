# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Analyste crédit qui traite des demandes de prêt une par une et doit justifier chaque
décision. Public secondaire : recruteur ou pair qui découvre le projet dans un portfolio.

## Product Purpose

Aide à la décision de crédit : score de risque de défaut, règles de politique, contrôle
d'une fiche de paie, et une décision qui montre ses preuves.

## Positioning

Décision déterministe et explicable : chaque alerte affiche la donnée qui l'a déclenchée.
Un LLM, facultatif, rédige seulement le rapport.

## Capabilities and Constraints

Pages : accueil public, connexion, liste, nouvelle demande, détail avec envoi de PDF.
Montants en DT. Interface en français. Token en cookie httpOnly, appels API côté serveur.

## Evidence on Hand

Aucun client, témoignage ni chiffre d'usage : ne rien inventer. Modèle entraîné sur
données synthétiques (AUC 0,765 sur jeu de test synthétique). Démonstration locale.

## Product Principles

- La preuve avant le verdict.
- Jamais de refus automatique à cause d'un document.
- Fonctionne sans clé API.

## Accessibility & Inclusion

Clavier utilisable, contraste lisible, mouvement réduit respecté, mobile.
