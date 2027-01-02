# NigerSCHOOL Parents · phase 8

Version 0.8.8 de développement, application Android native en Kotlin et Jetpack Compose. Android 8 (API 26) ou version plus récente, avec verrouillage sécurisé de l’écran. L’interface suit la langue du téléphone en français, anglais ou haoussa. Les textes saisis par l’établissement gardent leur langue.

## Démonstration sans serveur

Dans l’APK de développement, toucher **Essayer les deux écoles**. La démo embarque trois élèves fictifs répartis entre le complexe NigerSCHOOL et le collège Horizon. Les données datées sont des exemples, sans identifiants ni lien avec une caisse réelle. Ce mode ne contacte pas le serveur, ne remplace aucun cache et disparaît de la version de publication. Ouvrir **Exercice.pdf** depuis les actualités pour essayer la visionneuse. La démo est en lecture seule. Choisir **Quitter** pour retrouver la connexion.

## Essayer l’application

1. Sauvegarder PostgreSQL puis appliquer la migration 0018 depuis le dossier backend avec `alembic upgrade head`. Redémarrer l’API. Utiliser un nom DNS accessible depuis le téléphone avec un certificat HTTPS reconnu. Le téléphone peut être sur le réseau de l’école ou utiliser son accès distant.
2. Installer sur un appareil de test l’APK de développement produit par la tâche Android de GitHub Actions. Dans les paramètres Android, activer un code de verrouillage, un mot de passe ou un schéma.
3. Saisir l’origine HTTPS fournie par l’école, sans chemin ni suffixe API, et les identifiants du parent. Le mot de passe initial doit être remplacé si le serveur le demande. Sur émulateur, localhost désigne l’émulateur lui-même.
4. Choisir l’établissement, puis l’enfant. Changer d’onglet pour consulter les communications, les alertes de présence, les résultats publiés, les soldes en XOF et les demandes administratives.
5. Pour un autre établissement de la même instance NigerSCHOOL, obtenir une invitation auprès de son secrétariat et utiliser **Rattacher une école** en ligne. Après une coupure pendant le rattachement, actualiser la liste avant de demander un autre code.
6. Passer en mode avion, fermer et rouvrir l’application. Déverrouiller avec les identifiants de sécurité du téléphone. Vérifier la date de la dernière copie (heure de Niamey). Reconnecter le téléphone ou utiliser **Actualiser**.

## Synchronisation et confidentialité

`GET /api/v1/family/snapshot` utilise un jeton parent et une seule lecture PostgreSQL. Les fonctions familiales filtrent les données par lien légal. Les clés de sélection sont l’établissement et l’enfant. Une réponse complète remplace la copie précédente et retire les affiliations révoquées. Toute réponse incomplète ou attribuée à un autre compte est refusée.

Android programme une synchronisation toutes les 30 minutes avec réseau et après redémarrage. Le système peut la différer selon la batterie et la connectivité. Une erreur réseau laisse la dernière copie consultable. Une révocation ne peut être détectée qu’en ligne. Après refus définitif de la session par le serveur, l’application supprime le cache. La version 0.8.4 utilise les champs supplémentaires de l’API de la même version. Mettre le serveur à jour avant de tester les nouvelles fonctions. La migration reste 0018.

## Documents et échanges

- Ouvrir un bulletin, une facture, un reçu, une pièce jointe ou un document remis par le secrétariat avec une connexion active. Les PDF, JPEG et PNG sont consultables dans l’application. Les boutons de la visionneuse permettent de changer de page et de zoomer. Les fichiers ouverts restent disponibles hors ligne, chiffrés dans le stockage privé. La synchronisation supprime les copies devenues inaccessibles et invalide une facture si son solde change.
- Dans **Actualités**, répondre à un message privé, accuser réception ou marquer un devoir comme fait. Dans **Présences**, accuser réception d’une alerte. Dans **Demandes**, décrire le justificatif souhaité et confirmer son envoi. Ces actions sont enregistrées dans une file chiffrée de 100 éléments maximum. Chaque tentative réutilise le même UUID. Les refus définitifs sont comptés et les erreurs temporaires conservent la file. Déconnexion, effacement et expiration de session suppriment les envois en attente.
- Les notifications Android locales indiquent uniquement le nombre de mises à jour lors de la synchronisation. À partir d’Android 13, autoriser les alertes via **Alertes à la synchronisation**. Les push nécessitent la configuration ci-dessous.

Le cache et le jeton de renouvellement sont stockés dans un fichier privé, sans sauvegarde Android, chiffré en AES-GCM avec une clé Android Keystore. Le mot de passe n’est pas conservé. Le déverrouillage est celui du téléphone, partagé par toute personne qui en connaît le code. Sur un appareil partagé, choisir **Déconnexion** avant de le rendre. La suppression de la clé et de la copie locale fonctionne hors ligne. La révocation du jeton distant exige le réseau. Un seul compte actif par installation.

## Compiler et tester

Utiliser JDK 17, SDK Android 35 et Build Tools 34.0.0. Définir ANDROID_HOME ou configurer le SDK avec Android Studio. Depuis le dossier android, exécuter

```sh
./gradlew :app:testDebugUnitTest :app:assembleDebug
./gradlew :app:connectedDebugAndroidTest
```

La deuxième commande nécessite un appareil ou émulateur de test isolé. Le test efface le cache de cette installation. Le fichier obtenu est `app/build/outputs/apk/debug/app-debug.apk`. La signature de développement peut différer entre deux compilations. Une désinstallation supprime le cache. La distribution publique nécessite une clé de publication stable et la recette sur les appareils ciblés.

## Push et publication 0.8.4

La compilation ordinaire fonctionne sans Google et sans push distant. Pour activer Firebase Cloud Messaging, créer une application Firebase Android pour `ne.nigerschool.parents`, activer FCM HTTP v1 et exporter les quatre valeurs client suivantes à partir de la configuration Firebase.

| Variable Gradle lue dans l’environnement | Valeur Firebase |
|---|---|
| google_app_id | mobilesdk_app_id |
| google_api_key | current_key de la clé Android restreinte |
| gcm_defaultSenderId | project_number |
| project_id | project_id |

Sur le serveur uniquement, installer les dépendances de backend et `pip install 'firebase-admin>=6.6,<8'` dans un environnement dédié. Configurer les mêmes variables NS_DATABASE_URL, NS_MFA_KEY et NS_JWT_SECRET que pour l’API et les identifiants Google ADC autorisés à envoyer via FCM. Ne jamais copier la clé de service dans Android ou Git. Exécuter chaque minute depuis backend, sans chevauchement, `python -m app.push UUID_A UUID_B` en remplaçant les paramètres par les UUID des établissements d’origine des comptes. Surveiller les codes de sortie et la charge PostgreSQL. Une empreinte est recalculée par appareil actif. Seul un signal de synchronisation est envoyé. Les inscriptions expirent après sept jours sans renouvellement. Une déconnexion hors ligne peut laisser arriver des signaux muets jusqu’à expiration. Les appareils sans services Google gardent la synchronisation périodique.

Pour une version signée, conserver la clé d’envoi hors du dépôt et exporter NS_UPLOAD_STORE (chemin absolu), NS_UPLOAD_ALIAS, NS_UPLOAD_PASSWORD et NS_UPLOAD_KEY_PASSWORD dans un environnement protégé. Depuis android, exécuter `./gradlew -Ppush=true :app:bundleRelease`. Sans ces paramètres de signature le bundle est non signé. Vérifier le certificat avec jarsigner, l’absence des données de démo, puis effectuer une diffusion interne Play avant publication. Incrémenter versionCode à chaque envoi.

Recette à effectuer sur deux appareils physiques avec comptes de test et HTTPS, notifications autorisées. Envoyer une demande en mode avion, redémarrer et reconnecter. Contrôler une seule demande côté secrétariat. Publier une annonce ciblée dans chaque école avec l’application en arrière-plan, vérifier la notification discrète et le bon enfant après déverrouillage. Tester aussi refus de permission, révocation, économie d’énergie et déconnexion. Android peut suspendre les livraisons après un arrêt forcé. Avant diffusion publique, valider la politique de confidentialité, la déclaration de sécurité des données (y compris les identifiants Firebase), le niveau API exigé par Play et la conservation des identifiants de déduplication.

## Application Enseignants

Le module `:teacher` utilise le portail embarqué. Exécuter `npm ci && npm run build` dans web avant de lancer `./gradlew :teacher:assembleDebug` dans android. Voir le [guide de connexion et de synchronisation](../docs/pilote/ENSEIGNANTS.md).
