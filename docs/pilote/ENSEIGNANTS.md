# Enseignants · phase 10.3

## Préparer la classe

La direction affecte l’enseignant et sa matière à une classe active, crée le créneau et active le module des devoirs. Les nouvelles bases de démonstration ns_demo_ disposent de Mathématiques en 4e A le vendredi à 15 h. Les comptes sont demo-a.teacher et demo-b.teacher. Les mots de passe sont ceux remis à la création des comptes. Aucune modification automatique sur les bases déjà initialisées.

## Se connecter

Sur le Web, utiliser « Espace enseignants · hors connexion » ou ouvrir directement `/teacher/index.html` en HTTPS. Sous Android, installer l’APK Enseignants distinct de Parents et saisir l’origine HTTPS de l’école. L’application embarque l’interface Web dans une WebView Android. Utiliser une WebView récente. L’accès distant garde le second facteur du personnel. Les changements de mot de passe initial et la configuration du second facteur se font dans le portail principal.

Choisir un secret local long et distinct du mot de passe. À la première connexion en ligne, vérifier l’affichage des élèves et attendre le chargement complet. Tester l’ouverture de la copie locale avant de quitter la zone couverte. Le navigateur doit conserver le stockage et autoriser les service workers. Ne pas utiliser la navigation privée.

## En classe

- Appel. Vérifier le cours, la date et du créneau. Les élèves sont présents par défaut. Préciser les absences et les minutes de retard puis enregistrer.
- Notes. Choisir une période ouverte, la date et le coefficient. Saisir une note par élève ou signaler son absence. En mode compétences, renseigner le domaine et le niveau. Les nouvelles feuilles restent en brouillon. Soumettre et corriger dans le module Notes et bulletins.
- Devoir. Renseigner le titre, la date et les consignes. Publier engage l’envoi à la classe entière lors de la synchronisation.

Il faut valider le formulaire avant de changer de cours ou de quitter l’application. Les champs non validés ne sont pas sauvegardés. Les commandes validées sont chiffrées localement avec la liste des élèves. Ni mot de passe du portail ni jeton ne sont enregistrés dans cette copie. Le secret local ne peut pas être récupéré. La suppression des données de navigation ou de l’application efface les envois en attente.

## Retour du réseau

Si la session est active, l’espace ouvert reprend les envois. Après verrouillage ou expiration, se reconnecter en ligne avec le même identifiant et le même secret local. Une session ouverte en mode local ne dispose pas de jeton. Vérifier que le compteur revient à zéro. La reprise ne crée pas deux fois la même opération. Un appel existant ne peut pas être écrasé. Si une saisie est refusée, vérifier le motif et les données sur le serveur avant de la modifier. Supprimer une opération locale ne retire jamais un devoir déjà publié.

Verrouiller l’espace après utilisation. Sur appareil partagé, effacer la copie locale une fois la file vide. Les droits sont contrôlés au retour du réseau. Une révocation ne peut pas effacer à distance une copie restée hors ligne.

## Construction et recette

Construire d’abord le Web avec `cd web && npm ci && npm run build`, puis depuis android exécuter `./gradlew :teacher:assembleDebug`. L’APK contient les ressources de web/dist/teacher. Le serveur doit être mis à jour avec la même révision.

Le scénario scripts/teacher_rehearsal.py vérifie les deux écoles avec le serveur réel dans le réseau Docker jetable. Le test Android simule la connexion initiale et la liste d’élèves puis vérifie la conservation de la file après réouverture sans réseau. À compléter sur téléphones physiques.

## Tableau de bord et corrections

Choisir FR, EN ou HA dans l’en-tête. Le tableau de bord affiche le planning hebdomadaire selon l’heure de Niamey. Sélectionner un vendredi de cours pour ouvrir directement l’appel des deux classes de démonstration. Les notifications signalent les devoirs à rendre aujourd’hui ou demain, les commentaires pédagogiques et les refus. Synchroniser pour actualiser les données. Hors connexion, vérifier la date de la dernière actualisation.

Sous la classe et la matière, ouvrir **Historique** pour consulter les 60 opérations les plus récentes par date de cours, d’évaluation ou de remise. Les totaux des appels concernent les saisies de l’enseignant. Sous **Voir les saisies**, choisir **Modifier**, vérifier les valeurs et enregistrer ou annuler. La correction conserve le même identifiant. Si l’original est déjà arrivé, le serveur refuse de l’écraser. Vérifier l’historique et utiliser les modules de gestion pour toute modification après réception.

## Android et envoi différé

Sur un téléphone personnel, activer **Envoi en arrière-plan** après connexion et autoriser les notifications si souhaité. La copie de travail reste protégée par le secret local. Une seconde file, réservée au système Android, contient les commandes et les jetons nécessaires sous chiffrement AES-GCM avec une clé Android Keystore. Une seule école et un seul compte peuvent bénéficier de cet envoi sur le téléphone à la fois. Désactiver l’option, verrouiller explicitement ou changer de serveur efface cette seconde file. Ne pas activer sur un appareil partagé.

Quitter par le bouton Accueil après avoir enregistré. Android programme l’envoi quand le réseau revient, selon les contraintes de batterie. Une notification générique indique la réussite ou demande une vérification. Se reconnecter en ligne pour rapprocher le compteur local et l’historique avec le serveur. Le mode local seul peut encore afficher une saisie déjà transmise. Après expiration ou refus de session, une nouvelle connexion est nécessaire. Sur le Web, laisser l’onglet ouvert ou se reconnecter.

La recette Android teste aussi le stockage chiffré, la planification et le traitement avec transport simulé après coupure, expiration et réponse de doublon. En établissement, contrôler le délai réel après mise en veille, la réception des notifications et la reconnexion en données mobiles.
