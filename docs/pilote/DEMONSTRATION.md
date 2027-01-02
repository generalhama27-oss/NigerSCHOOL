# Démonstration de NigerSCHOOL à la direction

**Durée proposée de 30 minutes** dont cinq minutes de décision. Une personne présente et une autre note les besoins dans une copie privée du [questionnaire](Questionnaire-NigerSCHOOL.docx). Le but est de choisir un premier essai limité à une classe et à une tâche mesurable.

[Ouvrir les huit diapositives en PDF](Presentation-NigerSCHOOL.pdf)

**Secours sans réseau** — ouvrir à l’avance les vues [accueil A](captures/demo-a-accueil.png), [collège A](captures/demo-a-college.png), [accueil B](captures/demo-b-accueil.png) et [collège B](captures/demo-b-college.png). Le [compte rendu de répétition](REPETITION.md) indique les résultats de référence.

## Préparer la salle et les comptes

1. Sur une instance de test isolée, préparer les deux écoles et les comptes selon les [instructions du projet](../../ROADMAP.md#charger-les-données). Utiliser la base initiale de démonstration 2026–2027. Les tests de recette modifient les effectifs et les années scolaires, donc ne pas utiliser leur copie restaurée.
2. Avant de projeter, ouvrir deux profils de navigateur distincts. Connecter le premier à la direction avec `demo-a.direction`, le second avec `demo-b.direction`. Utiliser les mots de passe aléatoires générés localement. Masquer les notifications et ne jamais projeter le terminal, les secrets ou les données réelles.
3. Vérifier les tableaux de bord et préparer le PDF en plein écran. La capture de la diapositive 2 illustre les effectifs. Les menus peuvent varier selon les autorisations. Les bulletins et le reçu des diapositives 3 à 5 sont des exemples produits lors de tests distincts. La base initiale ne contient pas nécessairement ces opérations.
4. Sur un téléphone de test Android 8 ou plus récent, utiliser la version de démonstration 0.8.4 ou ultérieure. Préparer la [version de démonstration](../../android/README.md) sans compte réel. Vérifier que « Essayer les deux écoles » est visible. L’application protège son affichage et peut empêcher la projection. Faire manipuler le téléphone directement ou utiliser la diapositive 6.
5. Sur un écran étroit, faire défiler horizontalement les écoles et onglets Android. Dans le portail, ouvrir Menu et faire défiler la navigation pour atteindre Déconnexion. Le mode Android embarqué est indépendant du serveur, en lecture seule. Ne pas promettre qu’une opération Web y apparaîtra. Ne modifier aucun dossier pendant cette présentation.

## Déroulé pour la personne qui présente

| Temps | Support et geste | Résultat attendu et question à poser |
|---|---|---|
| 00–02 min | Diapo 1. « Nous allons comparer deux écoles fictives, puis choisir une opération à reproduire avec vos règles. » | Demander quelle tâche occupe le plus la direction à la rentrée. Noter la réponse en A4. |
| 02–06 min | Diapo 2, puis navigateur A. Montrer le nom de l’établissement, l’année et les effectifs par cycle. Ouvrir **Statistiques** et sélectionner le collège. | 500 élèves, 20 classes, 35 enseignants. Le collège compte 200 inscrits répartis en huit classes. Le CSV annuel conserve les 500 inscrits, car le filtre ne concerne que l’écran. Demander quel indicateur doit être disponible chaque matin. Fiche D6. |
| 06–09 min | Diapo 3. Agrandir le bulletin de petite section. Lire la compétence « Raconter une histoire » et son appréciation. | L’enfant progresse sans moyenne chiffrée. Demander quelles compétences et formulations les familles doivent retrouver. Fiche C1. |
| 09–13 min | Navigateur B. Vérifier **Collège Horizon Démo**, puis **Tableau de bord** et **Statistiques**. Choisir **Collège**. Montrer la diapo 4. | 80 élèves, 4 classes, 8 enseignants. Deux semestres et notes sur 100 au lieu des trois trimestres et notes sur 20 des classes chiffrées de A. Vérifier ensemble (65 × 2 + 100) ÷ 3 = 76,67. Demander à quel moment arrondir. Fiches B3 et C3. |
| 13–16 min | Diapo 5. Faire lire le reçu de DEMO-A. Demander le solde avant de donner la réponse. | 30 000 XOF facturés, 8 000 reçus, 22 000 restant dus. Demander qui peut annuler une écriture et qui contrôle la caisse. Fiches E4 à E6. |
| 16–22 min | Diapo 6. Activer le mode avion sur le téléphone de test, puis suivre le parcours familial ci-dessous. | Le parent distingue les trois enfants et les deux écoles. Demander quelles informations restent indispensables sans connexion. Fiches F2 à F5. |
| 22–25 min | Diapo 7. Expliquer les droits par fonction, la différence entre coupure Internet et panne du serveur, puis présenter les contrôles de reprise. | La direction nomme les personnes habilitées et le destinataire d’une alerte. Noter les contraintes de confidentialité et de secours en D5, G6 et H4. |
| 25–30 min | Diapo 8. Proposer un essai sur une classe. Relire les décisions avec la direction. | Retenir un responsable, un exemple anonymisé, une date et un critère de réussite. En cas de report, noter la condition à lever. |

## Parcours Android de six minutes

- **Aïssa, complexe NigerSCHOOL.** Choisir « Essayer les deux écoles », puis Aïssa. Dans **Actualités**, ouvrir **Fractions** et **Exercice.pdf**. Appuyer sur « › » pour lire la correction en page 2, puis sur « Fermer ». Les tomates occupent trois huitièmes du jardin et il reste trois huitièmes libres. Revenir à **Frais** et relever le solde de 22 000 XOF.
- **Ibrahim, même école.** Changer d’enfant et revenir à **Actualités**. Vérifier que l’annonce **Atelier de dessin** remplace le devoir d’Aïssa.
- **Amina, collège Horizon.** Changer d’école et sélectionner Amina. Revenir dans **Actualités** si nécessaire et montrer **Compréhension de texte** sans pièce jointe, puis **Présences** pour le retard de cinq minutes et **Frais** pour le solde nul. Le bulletin Android d’Amina indique 69,17 sur 100. Le bulletin de la diapositive 4 concerne un autre exemple.
- **Sortie.** Montrer la date de la copie, choisir **Quitter** et rétablir la connectivité. Expliquer que cet essai montre une lecture locale. Tester séparément la synchronisation, les notifications et la révocation des droits avec un serveur pilote et des comptes autorisés.

## Solutions de repli et conclusion

Si le portail est indisponible, utiliser le PDF local et préciser que les écrans sont des exemples. Si le téléphone est absent, raconter les trois situations de la fiche Android. Si les chiffres diffèrent, vérifier le code de l’école et l’année puis revenir aux exemples du PDF. Ne pas réinitialiser la base en réunion.

**Question finale proposée** — « Pour quelle classe pouvons-nous reproduire un bulletin ou une facture, et qui comparera le résultat à votre modèle ? »

| Décision à garder hors du dépôt | Réponse |
|---|---|
| Classe, opération et résultat mesurable | |
| Référent métier et personne qui valide | |
| Document anonymisé attendu et échéance | |
| Conditions de confidentialité ou de matériel à lever | |
| Décision de poursuivre ou reporter, prochain atelier de 45 minutes | |

Fermer les sessions et supprimer les éventuels exports de la machine de projection. Reporter les besoins dans le [plan d’adaptation](PLAN-ADAPTATION.md). Aucune mise en production ni collecte de dossiers réels ne découle de cet entretien.
