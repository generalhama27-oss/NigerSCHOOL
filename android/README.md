# NigerSCHOOL Parents · phase 8

Version 0.8.1 de développement, application Android native en Kotlin et Jetpack Compose. Android 8 (API 26) ou version plus récente, avec verrouillage sécurisé de l’écran. L’interface suit la langue du téléphone en français, anglais ou haoussa. Les textes saisis par l’établissement gardent leur langue.

## Démonstration sans serveur

Dans l’APK de développement, toucher **Essayer les deux écoles**. La démo embarque trois élèves fictifs répartis entre le complexe NigerSCHOOL et le collège Horizon. Les données datées sont des exemples, sans identifiants ni lien avec une caisse réelle. Ce mode ne contacte pas le serveur, ne remplace aucun cache et disparaît de la version de publication. Ouvrir **Exercice.pdf** depuis les actualités pour essayer la visionneuse. La démo est en lecture seule. Choisir **Quitter** pour retrouver la connexion.

## Essayer l’application

1. Sauvegarder PostgreSQL puis appliquer la migration 0017 depuis le dossier backend avec `alembic upgrade head`. Redémarrer l’API. Utiliser un nom DNS accessible depuis le téléphone avec un certificat HTTPS reconnu. Le téléphone peut être sur le réseau de l’école ou utiliser son accès distant.
2. Installer sur un appareil de test l’APK de développement produit par la tâche Android de GitHub Actions. Dans les paramètres Android, activer un code de verrouillage, un mot de passe ou un schéma.
3. Saisir l’origine HTTPS fournie par l’école, sans chemin ni suffixe API, et les identifiants du parent. Le mot de passe initial doit être remplacé si le serveur le demande. Sur émulateur, localhost désigne l’émulateur lui-même.
4. Choisir l’établissement, puis l’enfant. Changer d’onglet pour consulter les communications, les alertes de présence, les résultats publiés, les soldes en XOF et les demandes administratives.
5. Pour un autre établissement de la même instance NigerSCHOOL, obtenir une invitation auprès de son secrétariat et utiliser **Rattacher une école** en ligne. Après une coupure pendant le rattachement, actualiser la liste avant de demander un autre code.
6. Passer en mode avion, fermer et rouvrir l’application. Déverrouiller avec les identifiants de sécurité du téléphone. Vérifier la date de la dernière copie (heure de Niamey). Reconnecter le téléphone ou utiliser **Actualiser**.

## Synchronisation et confidentialité

`GET /api/v1/family/snapshot` utilise un jeton parent et une seule lecture PostgreSQL. Les fonctions familiales filtrent les données par lien légal. Les clés de sélection sont l’établissement et l’enfant. Une réponse complète remplace la copie précédente et retire les affiliations révoquées. Toute réponse incomplète ou attribuée à un autre compte est refusée.

Les mises à jour sont descendantes, à l’ouverture après déverrouillage, au retour du réseau avec l’application visible ou sur demande. Aucun envoi différé. Une erreur réseau laisse la dernière copie consultable. Une révocation ne peut être détectée qu’en ligne. Après refus définitif de la session par le serveur, l’application supprime le cache. La version 0.8.1 utilise les champs supplémentaires de l’API de la même version. Mettre le serveur à jour avant de tester les nouvelles fonctions. La migration reste 0017.

## Documents et échanges

- Ouvrir un bulletin, une facture, un reçu, une pièce jointe ou un document remis par le secrétariat avec une connexion active. Les PDF, JPEG et PNG sont consultables dans l’application. Les boutons de la visionneuse permettent de changer de page et de zoomer. Les fichiers ouverts restent disponibles hors ligne, chiffrés dans le stockage privé. La synchronisation supprime les copies devenues inaccessibles et invalide une facture si son solde change.
- Dans **Actualités**, répondre à un message privé, accuser réception ou marquer un devoir comme fait. Dans **Présences**, accuser réception d’une alerte. Dans **Demandes**, décrire le justificatif souhaité et confirmer son envoi. Ces actions exigent le réseau. Après une interruption, actualiser avant de renvoyer un texte pour éviter un doublon.
- Les notifications Android locales indiquent uniquement le nombre de mises à jour lors de la synchronisation. À partir d’Android 13, autoriser les alertes via **Alertes à la synchronisation**. L’application ne reçoit pas encore de notifications push quand elle est fermée.

Le cache et le jeton de renouvellement sont stockés dans un fichier privé, sans sauvegarde Android, chiffré en AES-GCM avec une clé Android Keystore. Le mot de passe n’est pas conservé. Le déverrouillage est celui du téléphone, partagé par toute personne qui en connaît le code. Sur un appareil partagé, choisir **Déconnexion** avant de le rendre. La suppression de la clé et de la copie locale fonctionne hors ligne. La révocation du jeton distant exige le réseau. Un seul compte actif par installation.

## Compiler et tester

Utiliser JDK 17, SDK Android 35 et Build Tools 34.0.0. Définir ANDROID_HOME ou configurer le SDK avec Android Studio. Depuis le dossier android, exécuter

```sh
./gradlew :app:testDebugUnitTest :app:assembleDebug
./gradlew :app:connectedDebugAndroidTest
```

La deuxième commande nécessite un appareil ou émulateur de test isolé. Le test efface le cache de cette installation. Le fichier obtenu est `app/build/outputs/apk/debug/app-debug.apk`. La signature de développement peut différer entre deux compilations. Une désinstallation supprime le cache. La distribution publique nécessite une clé de publication stable et la recette sur les appareils ciblés.
