# NIGER SCHOOL — socle technique

[Plan de développement et chargement des deux écoles fictives](ROADMAP.md)

**Référence du projet** — [Cahier des charges v2.1 du 17 décembre 2026](docs/NIGER_SCHOOL_Cahier_des_charges_v2.1.docx). Cette version fait foi pour la suite du développement. Les documents v3.0 restent disponibles pour comparaison.

La migration 0006 rétablit le schéma des devoirs et ajoute leur suivi. Voir le [périmètre V2.1](docs/ALIGNEMENT-V2.1.md).

Backend FastAPI + PostgreSQL 16 : migrations Alembic, isolation par établissement, authentification (Argon2id, JWT court, jetons de renouvellement à rotation), code à usage unique du personnel à distance, réinitialisation de mot de passe par le secrétariat.
La migration 0009 ajoute les affiliations parentales, les photos et les transferts. Le [guide de scolarité](web/README.md#scolarité) couvre aussi les échanges Excel, les PDF et la clôture d’année. Le secrétariat peut inscrire et réinscrire les élèves, consulter leur historique et gérer les responsables. Le [portail Web](web/README.md) propose la connexion du personnel, les indicateurs, la gestion des accès et l’assistant de configuration. La première [application Android des parents](android/README.md) nécessite la migration 0018 et un serveur HTTPS accessible.

Les migrations 0010 et 0011 couvrent la [phase 4](web/README.md#cours-et-présences). La direction gère les fiches professionnelles, les matières et les emplois du temps. Les enseignants et la surveillance disposent de feuilles d’appel selon leurs droits. Les pièces jointes sont conservées dans PostgreSQL et les responsables légaux reçoivent les alertes dans **Mes enfants**.

Les migrations 0012 et 0013 couvrent le module de [notes et bulletins](web/README.md#notes-et-bulletins). Le portail distingue les cycles numériques de la maternelle. Les responsables légaux retrouvent les bulletins publiés dans **Mes enfants**. Les règles et le modèle de démonstration restent à confirmer avant un usage réel.

La migration 0014 complète la [caisse et la facturation](web/README.md#caisse-et-factures). Le module Finance doit être activé séparément dans chaque établissement.

Les migrations 0015 et 0016 ajoutent [Devoirs et échanges](web/README.md#devoirs-et-échanges). Activer les modules Devoirs, Messagerie et Documents dans la configuration de chaque établissement.

## Structure
- backend/app : API (api/v1, core, db, deps.py, cli.py) ; backend/migrations : Alembic ; backend/tests : tests sur vraie base
- infrastructure : Nginx, WireGuard, sauvegardes ; docker-compose.yml ; docs

## Démarrer en développement (hors Docker)
    cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
    # base PostgreSQL 16 en UTF-8, compte propriétaire pour les migrations
    export NS_OWNER_DATABASE_URL=postgresql+psycopg://ns_owner:...@localhost/niger_school
    export NS_API_PASSWORD=...        # mot de passe du compte ns_api créé par la migration 0004
    alembic upgrade head
    export NS_DATABASE_URL=postgresql+psycopg://ns_api:...@localhost/niger_school NS_JWT_SECRET=... NS_MFA_KEY=...
    python -m app.cli create-establishment --code NS --name "Mon école"
    python -m app.cli create-user --establishment NS --username direction1 --role direction
    uvicorn app.main:app --reload

## Tests (sur une base jetable)
    NS_TEST_ADMIN_DSN="postgresql+psycopg://postgres@localhost/postgres?client_encoding=utf8" pytest
Le compte doit être superutilisateur ; chaque exécution crée puis supprime sa propre base.

## Règles à respecter
- L'API se connecte avec ns_api (membre de ns_app), jamais avec le propriétaire : sinon l'isolation par établissement ne s'applique plus.
- Une transaction par requête, avec tenant_session : elle fixe app.establishment_id et app.user_id pour l'isolation et le journal.
- Toute nouvelle table : migration Python Alembic, GRANT explicite à ns_app, ROW LEVEL SECURITY avec la politique p_tenant, REVOKE des droits à retirer.
- Nginx fixe toujours l'en-tête X-Access (local ou remote) ; l'API ne doit jamais être joignable autrement que par lui.

## Limites connues
- Les comptes de plateforme (super administrateur) passent par la ligne de commande, pas par l'API.
- Les migrations 0001 à 0003 exécutent les scripts SQL tels quels ; l'autogénération Alembic n'est pas utilisable tant que les modèles ne couvrent pas toutes les tables.
- Les modèles ORM ne couvrent que l'authentification.

## Validation du socle

Depuis la racine, lancer `bash scripts/check-compose.sh` avec Bash, Docker Compose v2, OpenSSL et curl. Le script utilise un projet et un volume temporaires, des secrets aléatoires, deux ports locaux et un certificat éphémère. Il vérifie PostgreSQL 16, les migrations, FastAPI, Nginx et les connexions des deux directions via HTTPS. Le relais est simulé avec PROXY protocol. Le test ne valide ni WireGuard sur site ni un certificat public. Si un proxy de construction exige une autorité interne, indiquer le chemin du bundle PEM de confiance dans `NS_BUILD_CA`.

Pour une installation durable, préparer les secrets de `.env.example` dans `.env`, fournir `fullchain.pem` et `privkey.pem` dans `infrastructure/nginx/certs/`, puis lancer `docker compose up -d --build`. Utiliser une adresse LAN privée pour `NS_LAN_BIND` et uniquement l’adresse WireGuard pour `NS_TUNNEL_BIND`. Ne jamais publier le port de FastAPI. Remplacer les secrets de test et sauvegarder la base avant toute migration.

Seul Nginx doit transmettre un unique en-tête `X-Access: local` depuis le réseau local. En son absence ou en cas d’ambiguïté, le traitement distant s’applique. Après activation du second facteur, attendre le code suivant. Les comptes élèves restent bloqués en V1. Le réglage `NS_STUDENT_ACCESS_V2=true` est réservé aux essais isolés du backend.

[GitHub Actions](.github/workflows/phase0.yml) exécute les tests Python et le contrôle Compose à chaque envoi et demande de fusion. Les rôles métier détaillés, la restauration chronométrée et la recette sur site font partie des prochaines étapes.

La phase 9 nécessite la migration 0019. Voir la [recette des deux écoles](docs/RECETTE-V2.1.md) et la [sauvegarde nocturne](infrastructure/backup/README.md).

Pour une installation avec archivage continu, utiliser le [guide d’administration](docs/ADMINISTRATION.md) et le [programme d’installation](scripts/install.sh). Les commandes Compose seules ne mettent pas en service la supervision ni les minuteurs.

## Phase 10 — École pilote

Consulter les [20 établissements à qualifier](docs/pilote/ECOLES-CIBLES.md) à Niamey, Maradi et Zinder.
Les [sept dossiers de demande d’audience](docs/pilote/campagne/) incluent les lettres, les messages et les relances proposées.
Consulter le [plan de prospection](docs/pilote/PROSPECTION.md), le [registre vierge](docs/pilote/SUIVI-PROSPECTION.csv) et le [comparatif des domaines](docs/pilote/DOMAINES.md).
La [vitrine publique](https://generalhama27-oss.github.io/NigerSCHOOL/) ([guide](vitrine/)) fonctionne indépendamment du portail scolaire. Son guide précise les conditions de diffusion de la démo Android et le canal de contact.
Consulter le [plan d’adaptation](docs/pilote/PLAN-ADAPTATION.md) et le questionnaire vierge en [Word](docs/pilote/Questionnaire-NigerSCHOOL.docx) ou [PDF](docs/pilote/Questionnaire-NigerSCHOOL.pdf). Conserver toutes les réponses et pièces de l’école hors du dépôt.

Pour la réunion de direction, utiliser la [présentation de NigerSCHOOL](docs/pilote/Presentation-NigerSCHOOL.pdf) et le [scénario de démonstration avec DEMO-A et DEMO-B](docs/pilote/DEMONSTRATION.md).
Consultez le [compte rendu de la répétition technique](docs/pilote/REPETITION.md) pour retrouver les chiffres vérifiés et les limites de la démonstration hors connexion.
Le dossier de partenariat proposé en [Word](docs/pilote/partenariat/Dossier-NigerSCHOOL.docx) et [PDF](docs/pilote/partenariat/Dossier-NigerSCHOOL.pdf) regroupe la proposition, les tarifs indicatifs, la convention pilote et le calendrier. Valider les prix et faire relire la convention avant signature. Conserver les copies remplies hors dépôt.
Retrouvez le logo, la charte, la brochure, la lettre et les modèles de devis et de facture dans le [dossier de prospection](docs/pilote/identite/).
