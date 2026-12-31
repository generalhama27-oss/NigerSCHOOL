# NigerSCHOOL — Plan de développement

La [version 2.1](docs/NIGER_SCHOOL_Cahier_des_charges_v2.1.docx) guide le développement. Une seule application sert plusieurs établissements. Les différences de calendrier, de notation, de présentation et de modules relèvent de la configuration de chaque école. Les données réelles arrivent uniquement au pilote.

## Phase 0 — En cours

- [x] Valider les migrations et les tests d’authentification sur PostgreSQL 16.
- [x] Créer les deux jeux de données fictives reproductibles ci-dessous.
- [x] Vérifier les effectifs et le cloisonnement avec le rôle de l’API.
- [ ] Ajouter les comptes de démonstration par rôle et les familles fictives.
- [ ] Automatiser les tests sur GitHub Actions et vérifier le démarrage Docker complet.
- [ ] Empêcher la réutilisation des codes TOTP et vérifier la classification des accès locaux et distants.
- [ ] Recenser les écarts entre le schéma v3 et les exigences v2.1, dont les devoirs.

La phase se termine quand une installation vierge permet de charger les deux écoles, de se connecter avec leurs comptes et de passer les contrôles automatisés.

### Écoles de démonstration 2026–2027

| Paramètre | DEMO-A · Complexe Scolaire NigerSCHOOL Démo | DEMO-B · Collège Horizon Démo |
|---|---|---|
| Cycles | Maternelle, primaire, collège, lycée | Collège |
| Classes | 20 de 25 élèves | 4 de 20 élèves |
| Élèves inscrits | 500 | 80 |
| Fiches enseignants | 35 | 8 |
| Calendrier | 3 trimestres | 2 semestres |
| Évaluation | Compétences en maternelle, sinon sur 20 | Sur 100 |
| Exemple de matricule | NSD-2026-0001 | HOR/26/0001 |

### Charger les données

Dans une base PostgreSQL 16 de développement **vide et dédiée**, par exemple `ns_demo_local`, suivre la préparation du [README](README.md) jusqu’aux migrations. Vérifier que `NS_OWNER_DATABASE_URL` cible cette base et que `NS_API_PASSWORD` est défini. Depuis `backend/`, avec l’environnement Python activé, exécuter les commandes suivantes.

```sh
alembic upgrade head
python -m app.demo
```

La commande accepte uniquement les noms commençant par `ns_demo_` ou `ns_test_`. Les deux écoles sont créées dans une transaction. Une deuxième exécution laisse les données en place. Une collision de codes ou un jeu partiel interrompt le chargement. Aucun compte de connexion n’est créé. Ne jamais utiliser de données personnelles réelles.

Le test `python -m pytest -q tests/test_demo.py` utilise une base jetable distincte via `NS_TEST_ADMIN_DSN`. Vérifier que le test réussit, car sans cette variable il est ignoré.

## Étapes suivantes

| Phase | Livraison | Validation attendue |
|---|---|---|
| 1 | Configuration par établissement et assistant initial | Modifier les paramètres de A sans affecter B. Vérifier les modules désactivés côté API. |
| 2 | Portail Web, connexion et administration | Tester les droits par profil et les interfaces en français, anglais et haoussa. |
| 3 | Élèves, parents et inscriptions | Réinscrire en conservant le matricule, refuser une classe pleine et limiter chaque parent à ses enfants. |
| 4 | Personnel, matières, horaires et présences | Détecter les conflits et restreindre les enseignants à leurs classes. |
| 5 | Évaluations et bulletins PDF | Tester les compétences, les deux barèmes, la validation, la publication et les corrections tracées. |
| 6 | Frais, factures et reçus en XOF | Tester paiements partiels, refus du trop-perçu et contre-passations motivées. |
| 7 | Devoirs, annonces, messagerie et documents | Restaurer les devoirs par migration et contrôler les destinataires. |
| 8 | Android et consultation hors ligne | Dater les données en cache et protéger les données au changement de compte. |
| 9 | Recette complète sur les deux écoles | Vérifier les scénarios v2.1, la charge, la coupure Internet et la restauration sur machine vierge. |
| 10 | Choix d’une école pilote et adaptation | Valider les bulletins anonymisés, les calculs, les permissions et les obligations de confidentialité. |
| 11 | Déploiement accompagné | Répéter l’import, rapprocher les effectifs et soldes, former les utilisateurs et signer la recette. |

Chaque module comprend ses migrations éventuelles, ses règles d’accès, son interface et ses tests sur les deux profils. Toute règle propre au pilote doit rester configurable et préserver les autres établissements.
