# NIGER SCHOOL — squelette technique (v0.1)

[Plan de développement et chargement des deux écoles fictives](ROADMAP.md)

**Référence du projet** — [Cahier des charges v2.1 du 17 décembre 2026](docs/NIGER_SCHOOL_Cahier_des_charges_v2.1.docx). Cette version fait foi pour la suite du développement. Les documents v3.0 restent disponibles pour comparaison.

La v2.1 prévoit notamment les devoirs et leur consultation par les parents. La migration 0003 supprime la table `assignments`. Une nouvelle migration sera nécessaire pour rétablir cette fonctionnalité.

Backend FastAPI + PostgreSQL 16 : migrations Alembic, isolation par établissement, authentification (Argon2id, JWT court, jetons de renouvellement à rotation), code à usage unique du personnel à distance, réinitialisation de mot de passe par le secrétariat.
Les modules métier (élèves, notes, finance, annonces…) restent à développer. Le portail Web et l'application Android restent à créer.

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
- Docker Compose, le tunnel WireGuard et les certificats ne sont pas testés ici.
- Le code à usage unique n'a pas de protection contre la réutilisation d'un même code dans sa fenêtre de 30 s.
- Les comptes de plateforme (super administrateur) passent par la ligne de commande, pas par l'API.
- Les migrations 0001 à 0003 exécutent les scripts SQL tels quels ; l'autogénération Alembic n'est pas utilisable tant que les modèles ne couvrent pas toutes les tables.
- Les modèles ORM ne couvrent que l'authentification.
