# Plan d’adaptation de NigerSCHOOL à l’école pilote

**Phase 10 • Version 1.0 • Cadrage ouvert**

École, calendrier, budget et responsables à confirmer. Ce plan applique la [V2.1](../NIGER_SCHOOL_Cahier_des_charges_v2.1.docx), notamment la section 21.2. Il prépare une décision de passage en phase 11. Il ne vaut ni autorisation d’importer des données réelles ni accord de mise en production.

## 1. Choisir et cadrer le pilote

Proposer un premier entretien de 45 minutes avec la direction. Remplir [le questionnaire Word](Questionnaire-NigerSCHOOL.docx) ou [la version imprimable](Questionnaire-NigerSCHOOL.pdf), en commençant par A1 à A6 et H5 à H6. Si plusieurs écoles se proposent, comparer leur disponibilité, la représentativité des cycles, l’accès à des modèles anonymisés et la capacité à organiser un essai sécurisé. Documenter les motifs du choix.

À la fin de l’entretien, faire confirmer par la direction le site, l’année, les classes, les fonctions incluses, les exclusions et trois objectifs mesurables. Désigner un valideur métier par domaine et convenir d’un calendrier compatible avec les examens. Sans interlocuteur habilité ou canal de travail confidentiel, rester sur les deux démonstrations.

**Confidentialité.** Conserver les copies remplies, pièces et décisions signées dans un espace privé géré par l’école, avec accès limité, échéance de suppression et responsable désigné. Le dépôt ne contient que les modèles vierges. Retirer aussi les signatures, photos, identifiants, QR, métadonnées et noms de fichiers identifiants. Remplacer les exemples par des données synthétiques si le contexte permet une réidentification.

## 2. Organiser les ateliers

Les durées sont des propositions à ajuster avec les participants. Dupliquer les fiches B et C par cycle lorsque les règles diffèrent. Inscrire « à confirmer » avec une fonction responsable et une date en cas de désaccord.

| Fiches | Atelier et durée proposée | Pièces à obtenir | Sortie attendue |
|---|---|---|---|
| A et H | Direction, 45 min | Identité, logo autorisé, calendrier du projet | Périmètre et critères de réussite |
| B et C | Secrétariat, responsables de cycle et enseignants, 90 min | Effectifs agrégés, calendrier, barèmes, bulletins anonymisés périodique et annuel | Structure et calculs de référence validés par cycle |
| D et F | Surveillance, secrétariat et représentants des parents, 60 min | Emploi du temps fictif, modèles d’attestation et règles d’accès | Matrice des droits, parcours familiaux et canaux |
| E | Comptabilité et direction, 60 min | Grilles, échéances, factures et reçus vierges | Cas de caisse chiffrés, soldes attendus et règles d’annulation |
| G et H | Informatique et référent juridique, 90 min | En-têtes de fichiers, inventaire et mesures réseau, règles de conservation | Dictionnaire des données, avis à obtenir et risques techniques |

Dans les deux jours ouvrés suivant les ateliers, proposer une restitution des règles et des points ouverts. Ce délai indicatif ne préjuge pas du délai de développement.

## 3. Transformer chaque réponse en décision

Reporter chaque besoin dans une copie privée du registre ci-dessous. Une ligne correspond à une règle vérifiable. La direction classe chaque ligne en **indispensable**, **souhaitable** ou **différée**. L’équipe technique estime ensuite l’effort, les dépendances et le risque. Faire approuver la charge et les dates avant de modifier le code.

| Réf. | Règle et preuve | Priorité | Traitement et effort | Responsable et échéance | Test et résultat attendu | État et visa |
|---|---|---|---|---|---|---|
| … | … | … | … | … | … | À instruire |

**Exemple fictif C3.** Pour deux notes de 12 et 15 sur 20, coefficients 1 et 2, le bulletin doit afficher 14 sur 20. Reproduire le calcul dans une classe fictive, comparer le PDF et faire valider le résultat par le responsable de cycle. Le barème de cet exemple ne constitue pas une décision du pilote.

Choisir un traitement pour chaque ligne.

- **Configuration** si les réglages existants reproduisent exactement le besoin. Conserver les valeurs dans le périmètre de l’établissement.
- **Adaptation générique** si une règle manque. Décrire l’option, sa valeur par défaut, la migration éventuelle et le comportement des écoles existantes. Aucun branchement sur le nom ou le code de l’école.
- **Organisation ou formation** si le parcours existe et nécessite une procédure, une habilitation ou une formation.
- **Report** si la direction accepte l’exclusion et consigne son impact et la date de réexamen. Tout indispensable non résolu bloque le passage.

## 4. Configurer puis adapter en environnement isolé

| Ordre | Responsable | Action | Critère de sortie |
|---|---|---|---|
| 1 | Administration technique | Créer une instance de préproduction distincte, désactiver les envois externes et enregistrer la version de départ | Aucun compte ou secret de production. Retour à la version de départ répété |
| 2 | Direction et secrétariat | Appliquer A et B dans l’assistant, vérifier les années, cycles, classes, capacités et matricules | Deux inscriptions fictives sans doublon, réinscription avec historique et classe pleine refusée |
| 3 | Direction et surveillance | Appliquer D et F, vérifier enseignants, affectations, absences, discipline et liens familiaux | Au moins un accès autorisé et un refus par rôle sensible. Révocation familiale effective après synchronisation |
| 4 | Responsables pédagogiques | Appliquer C et comparer la publication, les corrections et les PDF aux modèles anonymisés | Aucune différence inexpliquée de note, rang, décision ou mention. Modèle validé pour chaque régime |
| 5 | Comptabilité | Appliquer E, tester réduction, échéance, versement partiel, trop-perçu et contre-passation | Factures, reçus, caisse et soldes concordent au franc près pour les cas en XOF |
| 6 | Responsable des données | Pour G, associer chaque colonne source à un champ, un format, une transformation et une règle de rejet. Tester sur un fichier synthétique | Lignes acceptées et rejetées rapprochées du total source. Réimport sans doublon et rejets expliqués |
| 7 | Informatique | Appliquer H, tester réseau local sans Internet, Android hors ligne, supervision, sauvegarde et reprise sur machine distincte | Mesures consignées, alerte reçue et rétablissement confirmé par le destinataire désigné |

**Limites à examiner avant tout engagement.** L’assistant actuel permet deux ou trois périodes par cycle, un barème entier ou une évaluation sans note et un format de matricule structuré. Vérifier séparément les dates irrégulières, les anciennes séries de matricules, les pondérations, les remises cumulées et les formats officiels. Une démonstration réussie ne suffit pas à valider les règles d’un établissement réel.

## 5. Décider du passage au déploiement

Rejouer [T-01 à T-16](../RECETTE-V2.1.md) sur un profil synthétique représentatif du pilote. Après chaque modification générique, exécuter également la recette sur DEMO-A et DEMO-B. Conserver les preuves anonymisées, la version testée et les écarts. En cas de régression, suspendre le lot, restaurer la configuration et la base de préproduction précédentes, corriger et rejouer les tests concernés.

- **Pédagogie et caisse** — faire vérifier les calculs par les responsables métier à partir de résultats attendus établis indépendamment du logiciel.
- **Sécurité et droits** — vérifier les refus inter-écoles et inter-familles, les rôles, les accès distants, la conservation et les obligations relatives aux mineurs. Faire examiner les prestataires, notifications et transferts éventuels avant toute donnée réelle.
- **Exploitation** — mesurer les opérations courantes à la charge prévue, y compris écritures et PDF. Vérifier les cibles V2.1 de moins de 3 secondes, de 15 minutes de perte maximale et de 4 heures de reprise. Faire confirmer les objectifs et l’autonomie électrique sur site. Suivre le [guide d’administration](../ADMINISTRATION.md).
- **Téléphones** — si Android est inclus, vérifier les appareils physiques, le partage de téléphone, la synchronisation, les notifications et la signature de distribution. Consigner tout service externe non activé.

La direction statue avec les référents pédagogique, financier, technique et juridique. **Passage en phase 11** si les indispensables et scénarios prioritaires sont validés, sans anomalie bloquante, avec les autorisations requises et un procès-verbal signé. Sinon, conserver la phase 10 ouverte et attribuer chaque correction.

| Décision à consigner hors dépôt | À compléter |
|---|---|
| École, site, année, version et date | … |
| Besoins acceptés, exclusions et justificatifs | … |
| Anomalies restantes, responsables, délais et contre-tests | … |
| Décision de passage ou de report, date et visas | … |

La phase 11 couvrira la répétition de l’import autorisé, la formation, la bascule, le rapprochement final et le support de démarrage.
