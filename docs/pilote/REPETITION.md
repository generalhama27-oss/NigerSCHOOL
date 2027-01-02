# Répétition technique de NigerSCHOOL

**Périmètre.** Parcours de la [démonstration de 30 minutes](DEMONSTRATION.md) sur données fictives, année 2026–2027. Les temps du conducteur sont des durées proposées pour l’animation. La répétition technique ne mesure pas la durée d’une réunion avec la direction.

## Déroulement et contrôles

| Séquence | Observation et réponse attendue |
|---|---|
| 1. Introduction | Présenter le périmètre de l’essai. En cas de demande d’import immédiat, proposer d’abord une classe fictive et un document anonymisé. |
| 2. Direction A | Le tableau de bord donne 500 inscrits, 20 classes, 35 enseignants. Les 75 élèves de maternelle, 150 du primaire, 200 du collège et 75 du lycée totalisent bien 500. Filtre Collège vérifié sur 8 classes de 25. |
| 3. Petite section | Sur la diapositive 3, reconnaître son prénom et prendre la parole sont acquis. Raconter une histoire reste en cours. Aucune moyenne chiffrée. |
| 4. Direction B | Le tableau de bord donne 80 inscrits, 4 classes, 8 enseignants. Filtre Collège vérifié sur 4 classes de 20. Exemple projeté de moyenne pondérée sur 100, soit 230 ÷ 3 arrondi à 76,67. |
| 5. Paiement | Le reçu projeté correspond à 8 000 XOF. Le calcul 30 000 − 8 000 donne bien 22 000 XOF. Aucun paiement saisi pendant la répétition. |
| 6. Famille | Aïssa a un exercice de fractions avec correction et 22 000 XOF à payer. Ibrahim a une annonce de dessin. Amina a un contrôle de français, cinq minutes de retard et un solde nul. |
| 7. Continuité | Les quatre captures de secours permettent de présenter les deux écoles hors connexion. Le PDF local illustre la validation des résultats et la caisse. Les preuves de reprise serveur figurent dans la [recette](../RECETTE-V2.1.md). |
| 8. Conclusion | Exemple de réponse fictive pour répéter la clôture de l’entretien, sans engager l’école. Une classe de sixième, un bulletin anonymisé, un responsable de cycle et un atelier de 45 minutes. Objectif proposé, reproduire les moyennes sans écart inexpliqué. |

## Écarts corrigés

- Sur les écrans courts, les derniers boutons de navigation pouvaient dépasser du menu. Le menu défile désormais indépendamment du contenu. Les connexions, filtres, téléchargements CSV annuels et déconnexions des deux sessions ont été rejoués dans Chromium, avec passage à une fenêtre de 390 × 560 pixels.
- Le devoir de fractions renvoyait à une page 12 absente. La consigne indique maintenant les deux questions et la correction en deuxième page du document.
- Le contrôle de français ouvrait le PDF de mathématiques. La version de démonstration 0.8.3 retire cette pièce jointe du contrôle d’Amina.

## Rejouer la répétition

Sur un poste de développement isolé, utiliser le flux GitHub Actions du dépôt ou installer les dépendances de test puis lancer depuis la racine avec Docker et un environnement Python dédié.

```sh
(cd web && npm ci && npm run build)
python -m pip install playwright==1.58.0 zxing-cpp==3.2.3 Pillow==13.0.0 pypdf==6.21.4
python -m playwright install --with-deps chromium
NS_REHEARSE=1 bash scripts/check-compose.sh
```

Le script crée un projet Compose éphémère et lance [le parcours navigateur](../../scripts/rehearse.py) sur l’interface locale. Les certificats temporaires sont vérifiés séparément par curl. Sur un émulateur de test sans compte réel, couper Wi-Fi et données mobiles puis lancer depuis android la commande `./gradlew :app:connectedDebugAndroidTest`. Ne pas utiliser un téléphone personnel contenant une session à conserver. Le test de coffre efface les données locales.

Le jeu Android est autonome. La lecture d’exemples hors connexion ne démontre ni les échanges avec le serveur, ni les notifications distantes. Les bulletins et le reçu sont vérifiés sur les supports projetés. Confirmer sur place la lisibilité au vidéoprojecteur et la manipulation du téléphone physique. Aucune réponse d’école ni autorisation de déploiement n’a été enregistrée.

## Résultat des tests automatisés

Les quatre contrôles du [passage GitHub Actions sur fb96d79](https://github.com/generalhama27-oss/NigerSCHOOL/actions/runs/53192191845) ont réussi. Sur l’émulateur Android, Wi-Fi et données mobiles coupés, le test a parcouru les trois profils enfants des deux écoles, ouvert les deux pages de l’exercice, contrôlé les soldes, le retard et le bulletin d’Amina (69,17 sur 100), puis quitté la démonstration. Le bulletin d’Amina est distinct de l’exemple de calcul projeté pendant la séquence 4.

## Vérification de la nouvelle identité visuelle

Les [quatre contrôles GitHub Actions sur bfcdd16](https://github.com/generalhama27-oss/NigerSCHOOL/actions/runs/53275740233) ont réussi. Chromium a chargé le logo avant et après connexion dans les deux écoles. Les effectifs et les exports annuels restent inchangés. Le test Android 0.8.4 vérifie la présence du logo puis le parcours familial hors connexion sur émulateur. L’icône et l’écran de lancement restent à contrôler sur les appareils du pilote.

Pour chaque école, un essai local des générateurs sur données fictives a vérifié la coexistence du nom de l’école et du logo, sans chevauchement avec le texte, sur une fiche, un bulletin, une facture et un reçu. Le nom de l’école a été simulé pour la fiche. Les huit diapositives et la brochure reprennent les supports actualisés.
