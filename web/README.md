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

Le sélecteur de connexion conserve la langue du navigateur local. Après connexion, la préférence du compte s’applique. Le portail, les formulaires, les messages et l’assistant sont disponibles en français, anglais et haoussa. Les données saisies et les noms propres sont conservés. Une relecture linguistique du haoussa reste prévue avant le pilote.

## Scolarité

1. Le secrétariat ouvre **Scolarité → Nouvelle inscription**, sélectionne la classe, renseigne le dossier et crée ou rattache les responsables. Au moins un responsable légal et exactement un contact principal sont requis.
2. Le serveur génère le matricule avec l’année de début de la classe. L’inscription, le compteur, le dossier et les liens familiaux sont enregistrés ensemble. Une classe pleine bloque toute l’opération.
3. Pour une fratrie, choisir un responsable existant. La modification des coordonnées dans **Parents et tuteurs** concerne tous les enfants rattachés. Les fiches restent propres à chaque établissement.
4. La direction prépare une année suivante avec **Préparer la rentrée**. La copie des classes actives et des capacités ne modifie ni l’année courante ni les inscriptions. Elle nécessite des classes déjà définies.
5. Le secrétariat recherche le dossier existant, choisit **Réinscrire** et sélectionne une classe d’une année ultérieure. Le matricule et les inscriptions antérieures sont conservés.

La direction consulte les dossiers et les contacts. Les autres profils du personnel consultent les données scolaires sans l’annuaire familial. Les enseignants voient uniquement leurs classes attribuées dans l’année courante. L’application Android est prévue en phase 8.

### Comptes parents

Dans **Parents et tuteurs**, vérifier l’identité de la personne et ses liens légaux. Créer un compte avec mot de passe temporaire dans son école d’origine. Pour une fiche sans compte dans une autre école, choisir **Inviter un compte existant** et remettre le code en privé. Le parent se connecte avec son compte habituel et saisit ce code valable 24 heures dans **Mes enfants**. Le sélecteur affiche une école à la fois. Les comptes déjà ouverts ne sont pas fusionnés. La révocation retire le rattachement. Après une réinitialisation administrative du mot de passe, renouveler les invitations externes.

### Documents et imports

- Dans le dossier, le secrétariat peut ajouter, remplacer et supprimer une photo PNG ou JPEG de 12 mégapixels maximum. La fiche PDF inclut le portrait réduit, les contacts et le parcours.
- Sélectionner une classe pour exporter la liste PDF ou le classeur Excel avec le contact principal. Garder les documents dans un espace protégé.
- Pour inscrire en lot, télécharger le modèle Excel. Conserver les huit colonnes et une seule feuille, sans formule. Maximum 500 lignes de données et 4 Mio par fichier. Utiliser les dates AAAA-MM-JJ et le format texte pour les téléphones. Sans matricule, une ligne crée un élève et son responsable légal principal. Pour une fratrie, privilégier le formulaire de rattachement.
- Pour réinscrire, conserver matricule, prénom et nom dans le fichier de l’école et importer dans la classe de rentrée. Les autres colonnes ne modifient pas les dossiers existants. Toute erreur annule le lot. Un lot identique est refusé pour la même classe.

### Transferts et clôture

Dans le dossier, ouvrir **Transferts**, choisir une autre classe de la même année ou saisir le code de l’établissement d’accueil et indiquer le motif. Pour un départ externe, communiquer le code valable sept jours au secrétariat destinataire. Celui-ci inscrit l’élève localement puis confirme la réception sur son dossier après vérification du prénom, du nom et de la naissance. Les années doivent se chevaucher. Le départ est alors enregistré dans l’école d’origine. Les deux écoles conservent leurs matricules et historiques respectifs.

Après vérification des réinscriptions, la direction sélectionne la nouvelle année et confirme **Activer**. La bascule requiert au moins une inscription active à la rentrée et aucune inscription en attente dans l’année sortante. Elle clôt les inscriptions actives précédentes, verrouille les périodes et archive l’année. Contrôler les dates des nouvelles périodes calculées proportionnellement. Il n’y a pas de promotion automatique. Sauvegarder avant la clôture.

Les routes sous /api/v1 sont GET /students, GET et PUT /students/{id}, GET /parents, PUT /parents/{id}, GET /school-classes, POST /school-years et POST /enrollments. Cette dernière accepte un dossier avec responsables ou l’identifiant d’un élève existant pour la réinscription. Les tests se trouvent dans backend/tests/test_school.py.

## Assistant de la direction

1. Vérifier les coordonnées, choisir une couleur et un logo PNG ou JPEG. Le navigateur le redimensionne en PNG de 160 pixels. La langue par défaut de l’école est distincte de la préférence personnelle.
2. Créer l’année initiale et choisir les cycles. Les périodes nouvelles sont réparties à parts égales sur les dates inclusives. Les périodes spécifiques au cycle ont priorité sur le calendrier commun. Les changements de barème créent une nouvelle grille par défaut. Les anciens barèmes restent disponibles.
3. Sélectionner les modules facultatifs. Ces options préparent les prochains développements. Elles ne remplacent pas les permissions métier.
4. Vérifier et enregistrer. Les changements restent en mémoire jusqu’à cette étape. Après enregistrement, la direction peut modifier la configuration. Si la session expire, il faut se reconnecter et ressaisir les modifications non enregistrées.

## Contrat API

- GET /api/v1/configuration lit les paramètres de l’école du jeton, y compris le code immuable et la révision.
- PUT /api/v1/configuration reçoit la configuration complète sans code ni identifiant d’école. La révision est obligatoire. Un conflit renvoie 409 et annule la transaction. Les paramètres internes, notamment les indicateurs de démonstration, sont conservés.
- GET /api/v1/configuration/modules/{module} vérifie la disponibilité pour un utilisateur authentifié. Un module désactivé renvoie 403. Chaque futur service doit également vérifier cette préférence et les droits du profil.

Le format des matricules comprend un préfixe, {YY} ou {YYYY} et un compteur de quatre à neuf N entre accolades. Les matricules existants restent inchangés. Pour préserver l’historique, l’assistant ne supprime ni cycle ni niveau existant et ne change pas les dates de l’année courante. Le passage à l’année suivante relève de l’administration scolaire.

## Cours et présences

Après une sauvegarde, installer les dépendances de `backend/requirements.txt` et appliquer les migrations jusqu’à 0011 avec `alembic upgrade head`. Le portail ouvre l’année courante de chaque établissement.

1. **Direction → Personnel**. Créer ou modifier la fiche, la fonction ou spécialité et la date d’embauche. Le compte est facultatif. Pour donner accès aux séances, saisir l’identifiant d’un compte enseignant de l’école créé dans **Utilisateurs**. Retirer cet identifiant dissocie le compte. Dans chaque école de démonstration, ENS-1 possède déjà un compte enseignant.
2. **Matières → Affectations**. Créer une matière, puis choisir la classe, l’enseignant et la matière. Le coefficient et le volume hebdomadaire sont communs au couple classe et matière. Enregistrer à nouveau cette combinaison permet de les modifier. Le volume sert de référence.
3. **Emploi du temps**. Planifier une séance hebdomadaire avec jour, heures et salle. Les horaires sont locaux. Le serveur refuse les chevauchements et autorise les cours consécutifs. Pour modifier une séance, retirer le créneau puis créer le nouveau. Les appels antérieurs restent au bilan. Retirer les créneaux avant une affectation.
4. **Appel**. Choisir la classe, une date de l’année et une séance du jour. La surveillance et la direction peuvent aussi sélectionner la journée entière. Les enseignants n’accèdent qu’à leurs séances. Indiquer les exceptions, préciser les minutes de retard, puis utiliser **Marquer les autres présents** et enregistrer. Une ligne vierge reste sans pointage. Recharger la date pour consulter ou corriger les données.
5. **Justification**. Un enseignant peut proposer un motif. La surveillance ou la direction décide de son acceptation. Le statut excusé exige un motif. Un enseignant ne peut pas modifier une décision prise.
6. **Bilan**. La direction et la surveillance sélectionnent une classe puis ouvrent le détail individuel. Les totaux des journées et des séances sont séparés. Une même absence peut être saisie aux deux niveaux.

Les essais utilisent des copies isolées des écoles. Aucun horaire de test ni aucune absence fictive ne sont injectés dans les données initiales.

### Statuts et pièces jointes

Dans **Personnel**, la direction peut rendre une fiche inactive, l’archiver ou la réactiver. Les deux premiers états suspendent l’accès du compte lié et bloquent la modification de la fiche. Le secrétariat et la surveillance ne voient pas les dossiers professionnels. Pour suspendre un enseignant, retirer ses séances en cours et futures. Une direction ne peut pas suspendre sa propre fiche. La réactivation conserve les éventuelles restrictions du compte dans **Utilisateurs**.

Ouvrir **Pièces jointes** sur une fiche professionnelle ou, après enregistrement de l’appel, sur une absence, un retard ou une excuse. La direction et la surveillance peuvent consulter et gérer les justificatifs. Choisir un fichier lance son dépôt. Limite de 4 Mio par fichier, PDF non chiffré de 100 pages maximum ou image PNG/JPEG de 12 mégapixels maximum. Les images sont réencodées sans leurs métadonnées. Les PDF restent dans leur format original. La validation de structure ne remplace pas un antivirus. Les sauvegardes PostgreSQL contiennent les documents et doivent être protégées.

### Alertes dans Mes enfants

Les responsables légaux disposant d’un compte lié et autorisés à recevoir les notifications voient les absences, retards et excuses à la connexion ou via **Actualiser les notifications**. Le sélecteur indique le nombre de messages non lus par école. Les alertes précisent la date, la séance ou la journée, les minutes de retard et la décision éventuelle. Le motif et la pièce restent confidentiels. Une correction met à jour l’alerte sans créer de doublon. **Marquer comme lu** agit uniquement sur la notification du destinataire. En cas de retrait du rattachement, le serveur cesse de fournir ces données. Aucun SMS ni courriel n’est envoyé.

### Années scolaires

Après **Scolarité → Préparer la rentrée**, la direction sélectionne l’année en préparation dans **Cours et présences**, affecte les enseignants puis planifie les créneaux. Chaque année possède ses propres contrôles de conflit. Les enseignants accèdent au nouvel horaire après activation de l’année. Pour consulter un bilan antérieur, la direction ou la surveillance choisit l’année marquée **Archives**, puis la classe et **Afficher le bilan**. Les données archivées et leurs justificatifs sont en lecture seule.

## Notes et bulletins

Sauvegarder PostgreSQL et appliquer la migration 0013 avec `alembic upgrade head`. Les données de test sont produites sur une base isolée. Pour essayer le module, créer une matière et affecter ENS-1 à une classe dans **Cours et présences**. Choisir le coefficient de matière avant la première évaluation. Les périodes et le barème du cycle sont protégés dès qu’une évaluation les utilise sur l’année courante.

1. **Enseignant** — Choisir son affectation et la période. Créer un contrôle avec son intitulé, sa date, son maximum et son coefficient, puis renseigner un ou plusieurs élèves. Une cellule vide est ignorée et un zéro compte. En maternelle, saisir le domaine, la compétence, le niveau et l’observation. Enregistrer le brouillon puis le soumettre.
2. **Responsable de cycle** — Ouvrir la fiche soumise pour la vérifier. La renvoyer à l’enseignant avec un motif ou la valider. La direction attribue les cycles dans **Notes et bulletins**. Par défaut, aucun cycle n’est autorisé. Les deux responsables de démonstration disposent initialement de tous les cycles de leur école.
3. **Direction** — Contrôler la fiche validée puis confirmer la publication. Chaque élève concerné reçoit une nouvelle version du bulletin de période. Le PDF regroupe les seuls résultats déjà publiés pour sa classe et sa période. Une publication en cours de période produit donc un bilan partiel. Les enseignants, validateurs et signataires doivent utiliser des comptes distincts.
4. **Parent** — Ouvrir **Mes enfants**, sélectionner l’école et télécharger la version souhaitée. Le serveur vérifie le rattachement légal à chaque téléchargement.
5. **Correction** — L’enseignant ouvre la fiche publiée, choisit **Corriger**, conserve les élèves de la fiche et indique le motif. La proposition suit le même circuit. Les anciens PDF restent figés et la dernière version publiée demeure disponible pendant la révision.

### Calcul de démonstration

Les notes sont converties sur l’échelle du cycle puis pondérées par les coefficients des évaluations. Les moyennes de matière non arrondies sont pondérées par les coefficients des matières. L’affichage utilise la précision du cycle et l’arrondi au plus proche, avec les demis arrondis vers le haut. La méthode simple donne un poids identique à chaque résultat puis à chaque matière. Une formule personnalisée non prise en charge bloque la publication.

Avec 8/10 de coefficient 1 et 12/20 de coefficient 3, la moyenne de mathématiques est de 13/20. Avec 20/20 en sciences, des coefficients de matière de 2 et 1 donnent 15,33/20 à l’école A et 76,67/100 à l’école B. La maternelle ne comporte ni note ni moyenne. Les absences ne sont pas converties automatiquement en notes. Les règles de l’établissement pilote et la présentation officielle restent à valider.

### Publication et bilan annuel

1. Pour chaque évaluation, saisir le résultat ou indiquer une absence ou une dispense. Ces deux mentions sont exclues du calcul et restent visibles sur le bulletin de période.
2. Après validation pédagogique, la direction peut publier les fiches de la classe pour la période en une fois. Une fiche en attente bloque le lot entier.
3. Avant la clôture de l’année, vérifier les dernières versions publiées de chaque période. Toutes les périodes sont nécessaires pour éditer le bilan annuel. La moyenne annuelle donne le même poids à chaque moyenne périodique arrondie. Une période sans moyenne chiffrée exclut l’élève du classement annuel. Les ex æquo partagent leur rang (1, 1, 3). En maternelle, le bilan reprend les compétences sans classement.
4. La direction saisit la décision du conseil pour chaque élève puis publie les bilans. Le passage ne déclenche aucune réinscription. Après une correction, contrôler et republier les bilans signalés comme modifiés. Les PDF précédents sont conservés.

## Caisse et factures

La direction active **Finance** dans la configuration de chaque école. La direction et la comptabilité disposent alors de **Caisse et factures**. Utiliser HTTPS ou localhost. Sauvegarder la base et appliquer la migration 0014 avec `alembic upgrade head` avant de démarrer cette version.

1. Sélectionner une inscription active de l’année courante et saisir le libellé des frais ainsi qu’un montant entier positif en XOF. Confirmer l’émission.
2. Retrouver la facture par matricule, nom ou numéro. Saisir la somme reçue en espèces. Chaque versement produit un reçu numéroté imprimable. Le solde global inclut les années antérieures.
3. En cas d’erreur, la direction retrouve le reçu, saisit le motif et confirme la contre-passation. La ligne reste visible et le solde est recalculé. Cette opération comptable ne transfère aucun fonds.

Exemple de contrôle sur les deux écoles fictives : une facture de 25 000 XOF suivie de 10 000 XOF laisse 15 000 XOF à payer. Un versement de 15 001 XOF est refusé. Après règlement du solde, contre-passer le premier versement rétablit une créance de 10 000 XOF.

En cas de coupure après confirmation, vérifier le journal avant une nouvelle saisie. Chaque nouvelle saisie peut créer une opération distincte. Seules les espèces sont encaissées depuis ce portail.

### Grilles et échéances

Dans **Tarifs, échéances et facturation par classe**, sélectionner une classe. La direction définit pour son niveau une ligne par échéance de l’année scolaire courante. Par exemple, saisir trois lignes de 30 000 XOF à trois dates différentes pour une scolarité de 90 000 XOF. Le total affiché est celui du niveau par élève. Pour corriger une ligne avant utilisation, la retirer et la recréer.

La direction ou la comptabilité lance **Facturer** pour la classe et l’échéance voulues. Chaque inscription active donne lieu à une facture. Une seconde exécution inclut les nouveaux inscrits et ignore les élèves déjà facturés pour cette échéance, même après un changement de classe. L’émission est manuelle. Les échéances utilisées sont verrouillées. Les factures individuelles saisies séparément ne sont pas déduites automatiquement de la grille.

### Documents et accès familial

La caisse fournit des PDF en français. Dans **Mes enfants**, le responsable légal choisit l’école puis développe le solde de l’enfant pour voir les montants par facture et télécharger les documents. Le solde inclut les échéances futures déjà facturées. La facture indique le solde à la date du téléchargement. Un reçu contre-passé reste dans le journal interne et ne peut plus être téléchargé.

### Rapprochement quotidien

Choisir la journée en heure de Niamey. Le net attendu est la somme des espèces reçues ce jour moins les contre-passations enregistrées ce jour, même si le reçu d’origine est antérieur. Saisir la variation physique de caisse (fin moins début, hors apports et retraits non scolaires). Tout écart exige une justification. L’historique conserve les contrôles datés, le compte utilisateur, le net attendu, le montant déclaré et la différence. Ce contrôle ne bloque pas la caisse. Après une nouvelle opération, refaire le rapprochement.

## Devoirs et échanges

Sauvegarder PostgreSQL et appliquer les migrations jusqu’à 0016 avec `alembic upgrade head`. Dans la configuration de chaque école, activer les modules souhaités. Recharger le portail après modification des droits.

- **Devoirs** — Dans **Cours et présences**, la direction affecte un enseignant à une matière et une classe. Avec le compte enseignant, ouvrir **Devoirs et échanges**, choisir la classe, la matière et une échéance entre aujourd’hui et la fin de l’année scolaire (heure de Niamey). Le responsable légal déclare le travail fait dans **Mes enfants**. L’enseignant peut consulter le détail par élève. Cette déclaration ne constitue pas une correction.
- **Messagerie** — La direction ou un enseignant publie une annonce destinée à sa classe ou choisit un élève et un responsable légal disposant d’un compte pour démarrer un fil privé. Seuls l’auteur et ce responsable peuvent y répondre. Les échanges restent dans le portail. Utiliser **Actualiser** pour relever les réponses.
- **Documents** — Publier un document pour la classe ou joindre un fichier à une publication. Un seul PDF non chiffré de 100 pages maximum, JPEG ou PNG par envoi, limité à 4 Mio en entrée. Désactiver Documents masque aussi les publications comportant un fichier jusqu’à réactivation.

La liste des élèves est fixée lors de l’envoi. Les nouveaux inscrits ne reçoivent pas les anciens messages. Les accès des familles exigent une inscription encore active dans cette classe pendant l’année courante et un lien légal valide. Les enseignants ne retrouvent que leurs propres publications dans les classes qu’ils enseignent encore. Les annonces et documents de classe atteignent toutes les familles concernées. Choisir un message privé pour une pièce individuelle.

### Calendrier et annonces ciblées

Choisir **Contrôle** pour annoncer une évaluation à la classe enseignée. La date doit appartenir à l’année courante et ne pas être passée à Niamey. Dans **Calendrier des devoirs et contrôles**, les devoirs sont classés par échéance et les contrôles par date. La saisie des notes reste dans **Notes et bulletins**. Les filtres se combinent par classe, matière, période scolaire, type et jour. **Tout afficher** les réinitialise.

Pour publier une annonce, la direction choisit une classe de référence puis la classe seule, son cycle ou tout l’établissement. La diffusion produit une publication par classe active non vide. Les pièces jointes restent réservées aux envois par classe ou privés. Les enseignants restent limités aux classes qui leur sont affectées.

### Notifications et accusés

**Notifications** affiche les nouvelles publications et réponses à consulter. Les compteurs se mettent à jour à l’ouverture, au retour sur l’onglet, environ chaque minute si la page reste visible ou avec **Actualiser**. Ce sont des notifications internes au portail. Aucun SMS, courriel ou envoi push ne part de cette version.

**Accuser réception** enregistre la lecture du compte connecté pour cet enfant. L’auteur voit combien d’élèves ont au moins une confirmation familiale et la dernière date de lecture par élève. Une nouvelle réponse de l’autre partie fait réapparaître le fil dans les notifications. Déclarer un devoir réalisé est une action distincte.

### Demandes de documents

Dans **Mes enfants**, ouvrir **Demandes de documents** sous le nom de l’enfant et préciser le document souhaité. La direction et le secrétariat de l’établissement peuvent prendre la demande en charge, refuser avec un motif ou remettre un PDF, JPEG ou PNG de 4 Mio maximum. Vérifier le matricule et le compte demandeur avant de confirmer. Une décision finale verrouille la demande.

Seul le compte familial demandeur peut télécharger la réponse, sous réserve d’un lien légal toujours actif et du module Documents activé. Un changement de statut déclenche un indicateur à consulter. Le parent peut marquer la réponse comme lue ou télécharger le document, ce qui enregistre la lecture.
