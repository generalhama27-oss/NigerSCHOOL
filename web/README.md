# Portail du personnel

Interface React et TypeScript pour les équipes des établissements. Exécuter les migrations jusqu’à 0008, puis démarrer FastAPI sur 127.0.0.1:8000 avec le compte PostgreSQL ns_api. Depuis web/ avec Node 24, lancer `npm ci` puis `npm run dev` et ouvrir http://127.0.0.1:5173/. Le proxy Vite marque les requêtes comme locales. Garder ce serveur de développement sur la boucle locale et ne jamais le publier.

Pour Docker, exécuter `npm ci && npm run build` dans web/ avant de démarrer Compose. Nginx sert web/dist et distingue les accès locaux des accès distants. Les identifiants de démonstration se créent avec les [commandes du plan](../ROADMAP.md). Utiliser demo-a.direction ou demo-b.direction avec le mot de passe généré localement.

## Accès et administration

La connexion locale accepte un identifiant et un mot de passe. Pour le personnel distant, associer d’abord une application TOTP dans « Mon compte » sur le réseau local et conserver les codes de secours. Les jetons restent en mémoire. Une actualisation complète nécessite de se reconnecter.

La direction dispose du tableau de bord, de la consultation des comptes et des rôles et de l’assistant. Les deux directions fictives disposent en plus de la délégation nominative de gestion. Pour une autre école, le propriétaire de la base peut attribuer puis retirer cette délégation depuis backend/ avec NS_OWNER_DATABASE_URL.

```sh
python -m app.cli portal-admin --establishment NS --username direction1
python -m app.cli portal-admin --establishment NS --username direction1 --revoke
```

Chaque administrateur habilité peut créer des comptes de personnel, modifier leur rôle, les désactiver, les réactiver et délivrer un mot de passe temporaire. Transmettre ce dernier en privé. Le premier changement est obligatoire. Les profils protégés (direction, plateforme, parents, élèves et comptes multirôles) ne sont pas modifiables dans ce formulaire. Un compte ne crée pas automatiquement une fiche métier.

Les cinq rôles de personnel prédéfinis ont deux permissions configurables par école. Les effectifs donnent accès aux agrégats de l’année courante, et l’annuaire aux identifiants, rôles et statuts des comptes. Les responsables de cycle et secrétaires ont les effectifs par défaut. La délégation administrative ne peut pas être accordée via la matrice. Le serveur recalcule les droits à chaque requête, le portail actualise le menu à la navigation. Les parents restent hors du portail du personnel.

Les libellés de navigation et les principaux indicateurs existent en français, anglais et haoussa. La préférence est enregistrée par utilisateur. Les formulaires administratifs et l’assistant restent en français.

## Assistant de la direction

1. Vérifier les coordonnées, choisir une couleur et un logo PNG ou JPEG. Le navigateur le redimensionne en PNG de 160 pixels. La langue enregistrée concerne le futur portail. Cet assistant est en français.
2. Créer l’année initiale et choisir les cycles. Les périodes nouvelles sont réparties à parts égales sur les dates inclusives. Les périodes spécifiques au cycle ont priorité sur le calendrier commun. Les changements de barème créent une nouvelle grille par défaut. Les anciens barèmes restent disponibles.
3. Sélectionner les modules facultatifs. Ces options préparent les prochains développements. Elles ne remplacent pas les permissions métier.
4. Vérifier et enregistrer. Les changements restent en mémoire jusqu’à cette étape. Après enregistrement, la direction peut modifier la configuration. Si la session expire, il faut se reconnecter et ressaisir les modifications non enregistrées.

## Contrat API

- GET /api/v1/configuration lit les paramètres de l’école du jeton, y compris le code immuable et la révision.
- PUT /api/v1/configuration reçoit la configuration complète sans code ni identifiant d’école. La révision est obligatoire. Un conflit renvoie 409 et annule la transaction. Les paramètres internes, notamment les indicateurs de démonstration, sont conservés.
- GET /api/v1/configuration/modules/{module} vérifie la disponibilité pour un utilisateur authentifié. Un module désactivé renvoie 403. Chaque futur service doit également vérifier cette préférence et les droits du profil.

Le format des matricules comprend un préfixe, {YY} ou {YYYY} et un compteur de quatre à neuf N entre accolades. Les matricules existants restent inchangés. Pour préserver l’historique, l’assistant ne supprime ni cycle ni niveau existant et ne change pas les dates de l’année courante. Le passage à l’année suivante relève de l’administration scolaire.
