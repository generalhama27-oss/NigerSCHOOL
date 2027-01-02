# NigerSCHOOL — Plan de développement

La [version 2.1](docs/NIGER_SCHOOL_Cahier_des_charges_v2.1.docx) guide le développement. Une seule application sert plusieurs établissements. Les différences de calendrier, de notation, de présentation et de modules relèvent de la configuration de chaque école. Les données réelles arrivent uniquement au pilote.

## Phase 0 — Socle validé

- [x] Valider les migrations et les tests d’authentification sur PostgreSQL 16.
- [x] Créer les deux jeux de données fictives reproductibles ci-dessous.
- [x] Vérifier les effectifs et le cloisonnement avec le rôle de l’API.
- [x] Ajouter les comptes de démonstration par rôle et les familles fictives.
- [x] Automatiser les tests sur GitHub Actions et vérifier le démarrage Docker complet.
- [x] Empêcher la réutilisation des codes TOTP et vérifier la classification des accès locaux et distants.
- [x] Recenser les écarts entre le schéma v3 et les exigences v2.1, dont les devoirs.

[Écarts V2.1 et suivi des 21 exigences](docs/ALIGNEMENT-V2.1.md) · [Validation continue](.github/workflows/phase0.yml)

### Écoles de démonstration 2026–2027

| Paramètre | DEMO-A · Complexe Scolaire NigerSCHOOL Démo | DEMO-B · Collège Horizon Démo |
|---|---|---|
| Cycles | Maternelle, primaire, collège, lycée | Collège |
| Classes | 20 de 25 élèves | 4 de 20 élèves |
| Élèves inscrits | 500 | 80 |
| Fiches enseignants | 35 | 8 |
| Calendrier | 3 trimestres | 2 semestres |
| Évaluation | Compétences en maternelle, sinon sur 20 | Sur 100 |
| Exemple de matricule | NSD-2026-0001 | HOR/26/0001 |

### Charger les données

Dans une base PostgreSQL 16 de développement **vide et dédiée**, par exemple `ns_demo_local`, suivre la préparation du [README](README.md) jusqu’aux migrations. Vérifier que `NS_OWNER_DATABASE_URL` cible cette base et que `NS_API_PASSWORD` est défini. Depuis `backend/`, avec l’environnement Python activé, exécuter les commandes suivantes.

```sh
alembic upgrade head
python -m app.demo
```

La commande accepte uniquement les noms commençant par `ns_demo_` ou `ns_test_`. Les deux écoles sont créées dans une transaction. Une deuxième exécution laisse les données en place. Une collision de codes ou un jeu partiel interrompt le chargement. La commande suivante ajoute les comptes et les familles. Ne jamais utiliser de données personnelles réelles.

### Comptes et familles

Depuis `backend/`, après le chargement des écoles, lancer une seule fois dans un terminal privé.

```sh
(umask 077 && set -C && python -m app.demo_accounts > "$HOME/nigerschool-demo.txt")
```

Le fichier contient un identifiant et un mot de passe aléatoire par ligne. Le conserver hors du dépôt. La commande fonctionne aussi sur les deux écoles créées avant cette étape. Une nouvelle exécution ne réinitialise aucun mot de passe et ne réaffiche aucun secret.

Pour les connexions locales, utiliser le préfixe `demo-a.` ou `demo-b.` suivi du suffixe indiqué.

| Suffixe | Profil |
|---|---|
| direction | Direction |
| cycle_manager | Responsable de cycle |
| secretariat | Secrétariat |
| supervisor | Surveillance |
| accountant | Comptabilité |
| teacher | Enseignant ENS-1 |
| student | Élève de collège, réservé aux tests V2 et bloqué en V1 |
| parent | Mère de la première fratrie |
| parent2 | Tuteur de la deuxième fratrie |

Le compte global `demo.super_admin` est réservé à la plateforme. L’API scolaire refuse sa connexion. Le personnel à distance doit activer le second facteur depuis le réseau local.

| École | Familles | Parents ou tuteurs | Élèves rattachés |
|---|---:|---:|---:|
| DEMO-A | 300 | 450 | 500 |
| DEMO-B | 48 | 72 | 80 |

Une famille regroupe les enfants ayant le même contact principal. Chaque enfant a un ou deux responsables légaux et un seul contact principal. Les téléphones sont des libellés fictifs. Seuls les profils exemples ont des identifiants. Les liens familiaux servent aux tests d’accès du portail parent.


Le test `python -m pytest -q tests/test_demo.py` utilise une base jetable distincte via `NS_TEST_ADMIN_DSN`. Vérifier que le test réussit, car sans cette variable il est ignoré.

## Phase 1 — Assistant de configuration

- [x] Préremplir les données existantes et initialiser une école vierge depuis un compte de direction.
- [x] Enregistrer les coordonnées, le logo, la couleur, la langue par défaut et le format de matricule.
- [x] Configurer les cycles, les niveaux, les périodes et les barèmes de l’année initiale.
- [x] Activer les modules par école et refuser côté API la consultation d’un module désactivé.
- [x] Vérifier les deux profils, tracer les sauvegardes et rejeter les modifications concurrentes.

[Guide de l’assistant](web/README.md). Les modules métier devront vérifier leur disponibilité et les droits du profil lors de leur implémentation.

## Phase 2 — Portail du personnel

- [x] Connexion, changement du mot de passe provisoire, double authentification et déconnexion.
- [x] Effectifs par cycle et navigation selon les droits sur ordinateur et mobile.
- [x] Annuaire, création, modification du rôle, réinitialisation et désactivation réversible.
- [x] Délégation nominative et droits de consultation par école, avec journalisation.
- [x] Intégration de l’assistant et préférence de langue du personnel.
- [x] Traduire le portail, les formulaires, les erreurs et l’assistant en anglais et haoussa.
- [ ] Faire relire le haoussa par un locuteur avant le pilote.

## Phase 3 — Scolarité livrée sur les deux écoles fictives

- [x] Rechercher les élèves par nom et matricule, filtrer par classe et année.
- [x] Créer le dossier et les liens familiaux dans la transaction d’inscription.
- [x] Générer le matricule selon le format de l’école et conserver le numéro à la réinscription.
- [x] Réutiliser un responsable pour une fratrie, modifier ses coordonnées et vérifier les contacts.
- [x] Préparer les classes de l’année suivante, afficher l’historique et contrôler les places.
- [x] Vérifier et unifier les affiliations du compte parent entre plusieurs écoles (D11).
- [x] Gérer les photos, les fiches et listes PDF, les imports et exports Excel par classe.
- [x] Changer de classe et confirmer les transferts externes avec un code à usage unique.
- [x] Clôturer l’année et activer la rentrée préparée.

[Mode opératoire et limites](web/README.md#scolarité) · [Scénario de validation](backend/tests/test_z_completion.py)


## Phase 4 — Cours et présences livrés sur les deux écoles fictives

- [x] Créer et corriger les fiches du personnel, les relier aux comptes existants et gérer les matières.
- [x] Affecter les enseignants par classe et matière pour l’année courante. Définir le coefficient et les heures hebdomadaires.
- [x] Planifier les séances, filtrer par classe et jour, bloquer les conflits de salle, d’enseignant et de classe.
- [x] Saisir les appels par journée ou séance, les retards en minutes et les justificatifs textuels. Consulter le bilan par élève.
- [x] Compléter le dossier professionnel avec les pièces jointes et la gestion du statut.
- [x] Joindre les justificatifs et notifier les responsables légaux dans le portail parent.
- [x] Préparer les horaires des années futures et consulter les bilans des anciennes années depuis le portail.

[Guide de prise en main](web/README.md#cours-et-présences) · [Tests sur les deux établissements](backend/tests/test_teaching.py) · [Droits, justificatifs et alertes](backend/tests/test_y_followup.py) · [Bascule et archives](backend/tests/test_z_completion.py)

## Phase 5 — Notes et bulletins livrés sur les deux écoles fictives

- [x] Saisir en classe une évaluation numérique ou une compétence de maternelle avec observations.
- [x] Contrôler l’affectation de l’enseignant, les inscriptions, les périodes et les barèmes.
- [x] Normaliser les scores, pondérer les évaluations et les matières, arrondir le résultat final.
- [x] Soumettre, renvoyer pour modification, valider et publier avec trois comptes distincts.
- [x] Générer des bulletins périodiques PDF figés et permettre aux responsables légaux de les télécharger.
- [x] Tester le circuit de correction motivée et conserver les versions précédentes.
- [x] Distinguer les absences et dispenses et classer les élèves avec gestion des ex æquo.
- [x] Publier collectivement les résultats validés et générer les bilans annuels PDF avec décision de passage.
- [x] Définir le périmètre individuel des responsables de cycle dans les établissements à plusieurs cycles.

### Adaptation à l’école pilote

- [ ] Valider les règles de calcul, absences, dispenses, arrondis, classement et passage avec l’école pilote.
- [ ] Adapter le modèle de bulletin après examen de modèles réels anonymisés.

[Guide des résultats](web/README.md#notes-et-bulletins) · [Tests sur les deux barèmes et la maternelle](backend/tests/test_x_results.py)

## Phase 6 — Caisse et facturation livrées sur les deux écoles fictives

- [x] Activer le module Finance par établissement et limiter la caisse à la direction et à la comptabilité.
- [x] Émettre une facture individuelle en XOF pour un élève inscrit.
- [x] Encaisser en espèces, imprimer un reçu et recalculer le solde après chaque versement.
- [x] Refuser un trop-perçu et un double envoi avec le même identifiant.
- [x] Réserver la contre-passation motivée à la direction et conserver sa trace.
- [x] Configurer les grilles tarifaires par niveau et les échéances, puis facturer par classe.
- [x] Ajouter les factures et reçus PDF, la consultation familiale et le rapprochement de caisse.

[Guide de caisse](web/README.md#caisse-et-factures) · [Tests](backend/tests/test_finance.py)

## Phase 7 — Devoirs et échanges livrés sur les deux écoles fictives

- [x] Publier un devoir pour une matière enseignée et suivre la réalisation déclarée par élève.
- [x] Diffuser une annonce de classe et échanger avec un responsable légal déterminé.
- [x] Distribuer des documents PDF, JPEG et PNG et contrôler leur accès.
- [x] Tester les droits de deux familles, les accès entre écoles et la désactivation des documents.
- [x] Afficher les devoirs et contrôles par date, classe, matière, période et type.
- [x] Cibler une classe, un cycle ou toute l’école et suivre les lectures et notifications du portail.
- [x] Traiter les demandes de documents administratifs initiées par les familles.

[Guide de publication](web/README.md#devoirs-et-échanges) · [Tests des deux écoles](backend/tests/test_messaging.py)

## Phase 8 — Application Android parents · livraison technique 0.8.2

- [x] Connecter un parent, changer le mot de passe initial et rattacher une école par invitation.
- [x] Séparer les enfants et les établissements et afficher la date de la dernière synchronisation.
- [x] Consulter hors ligne les communications, alertes de présence, résultats publiés, soldes et états des demandes.
- [x] Chiffrer les données locales, les protéger au retour dans l’application et les effacer au changement de compte.
- [x] Remplacer la copie au retour du réseau et retirer les affiliations révoquées.
- [x] Lire les PDF et images dans l’application et conserver une copie chiffrée après ouverture.
- [x] Répondre aux fils privés, déclarer un devoir réalisé, accuser réception et demander un document en ligne.
- [x] Afficher des notifications locales discrètes à la synchronisation.
- [x] Synchroniser en arrière-plan et rejouer les actions hors ligne sans doublon.
- [x] Intégrer Firebase Cloud Messaging en option et préparer le bundle de publication.
- [ ] Valider les push sur le projet Firebase du pilote.
- [ ] Vérifier les interruptions réseau sur téléphones physiques et signer avec la clé de publication.

[Installation et limites de la version de test](android/README.md)

## Phase 9 — Recette technique sur les deux écoles

Livraison technique en environnement fictif. La réception sur site reste conditionnée aux essais du pilote et au procès-verbal signé.

- [x] Vérifier la reprise à un point nommé par copie physique et rejeu des journaux PostgreSQL.
- [x] Ajouter le [programme d’installation](scripts/install.sh), les sondes, les alertes et le [guide d’administration](docs/ADMINISTRATION.md).
- [x] Mesurer 300 lectures aux paliers de 8, 16 et 24 fils sur les deux écoles.

- [x] Relier T-01 à T-16 aux contrôles et consigner les limites dans le [procès-verbal technique](docs/RECETTE-V2.1.md).
- [x] Tester les refus sans résidu, l’audit des corrections et les droits inter-établissements.
- [x] Restaurer la base chiffrée et ses rôles sur une instance vierge puis mesurer 100 lectures sur cette copie.
- [ ] Confirmer la reprise sur matériel distinct, la coupure physique, les délais de reprise et la charge du pilote.
- [x] Intégrer EF-19 et EF-20, les exports et le minuteur de sauvegarde Restic.
- [ ] Activer les sauvegardes sur support indépendant, valider les profils et indicateurs du pilote, finir les essais Android sur appareil et faire signer la réception.

## Phase 10 — Préparation du pilote en cours

- [x] Préparer le questionnaire de collecte en [Word](docs/pilote/Questionnaire-NigerSCHOOL.docx) et [PDF](docs/pilote/Questionnaire-NigerSCHOOL.pdf).
- [x] Définir le [plan d’adaptation et le registre des décisions](docs/pilote/PLAN-ADAPTATION.md).
- [x] Préparer la [présentation à la direction](docs/pilote/Presentation-NigerSCHOOL.pdf) et le [scénario de 30 minutes](docs/pilote/DEMONSTRATION.md).
- [x] Répéter le scénario avec les deux écoles fictives et préparer les captures de secours. Voir le [compte rendu](docs/pilote/REPETITION.md).
- [x] Préparer le [dossier commercial et institutionnel](docs/pilote/partenariat/Dossier-NigerSCHOOL.pdf) et sa [version modifiable](docs/pilote/partenariat/Dossier-NigerSCHOOL.docx).
- [x] Créer le [logo et les supports de prospection](docs/pilote/identite/) en formats modifiables et imprimables.
- [x] Intégrer le logo validé au portail et à l’assistant Web, à Android 0.8.4, aux PDF scolaires et à la présentation de direction.
- [x] Créer la [vitrine](vitrine/) avec les captures des deux écoles, les tarifs, la démonstration et le téléchargement Android.
- [x] Publier la [vitrine sur GitHub Pages](https://generalhama27-oss.github.io/NigerSCHOOL/).
- [x] Documenter les [prix et vérifications des domaines](docs/pilote/DOMAINES.md) et préparer la [campagne de prospection](docs/pilote/PROSPECTION.md).
- [x] Identifier [20 écoles privées et leurs sources publiques](docs/pilote/ECOLES-CIBLES.md), avec les cycles documentés et les priorités de contact.
- [x] [Contrôler les sept fiches prioritaires](docs/pilote/campagne/CONTROLES.md) et vérifier les domaines de messagerie.
- [x] Préparer six courriels individuels avec leurs PDF et le [script téléphonique de La Promesse](docs/pilote/campagne/APPEL-P01.md). Aucun envoi effectué.
- [ ] Obtenir une adresse valide pour La Promesse avant tout courriel.
- [x] Préparer la [campagne des sept directions prioritaires](docs/pilote/campagne/) sans envoi ni prise de rendez-vous.
- [ ] Confirmer les coordonnées et les classes ouvertes auprès des secrétariats avant les rendez-vous.
- [ ] Obtenir une confirmation écrite pour le .ne et qualifier les écoles dans un registre privé.
- [ ] Confirmer les tarifs indicatifs et décider du domaine personnalisé.
- [ ] Valider les coûts, la fiscalité, les clauses du contrat et les dates avec les responsables habilités.
- [ ] Présenter les deux écoles fictives et consigner le premier essai retenu avec la direction.
- [ ] Choisir l’école, confirmer les responsables et collecter les règles et modèles anonymisés hors dépôt.
- [ ] Valider les écarts, configurer le pilote en préproduction et tester les adaptations sur les trois profils.
- [ ] Lever les réserves de site et faire signer la décision de passage en phase 11.

### Programme d’évolution avant déploiement

**NigerSCHOOL — L’intelligence au service de l’éducation.**

La prospection reste suspendue. Le développement de la phase 10.1 est terminé. La recette sur appareils physiques reste ouverte. Les lots suivants sont planifiés. Conserver un produit commun et vérifier chaque évolution avec DEMO-A et DEMO-B.

| Phase | Priorité | Livraison | Critère de recette |
|---|---|---|---|
| 10.1 | Très haute | Refonte graphique premium Web et Android | Parcours lisibles sur petit écran et ordinateur, contraste, navigation clavier et lecteur d’écran, trois langues |
| 10.2 | Très haute | Personnalisation et marque blanche | Changer logo, couleurs et libellés d’une école sans modifier l’autre |
| 10.3 | Très haute | Portail et application enseignants | Faire l’appel, noter et publier un devoir dans les seules classes affectées |
| 10.4 | Très haute | Portail et application élèves | Consulter ses cours et remettre un devoir sans accéder au dossier d’un autre élève |
| 10.5 | Très haute | Cartes scolaires QR et NFC, contrôle d’accès | Refuser une carte révoquée et tracer les accès autorisés |
| 10.6 | Très haute | Documents vérifiables par QR | Distinguer original et document révoqué sans publier le dossier scolaire |
| 10.7 | Très haute | Assistant IA pour direction, pédagogie et familles | Filtrer les données selon les droits et imposer une validation humaine avant diffusion |
| 10.8 | Haute | Paiements mobiles et SMS | Rapprocher un paiement unique malgré un rappel en double et respecter les préférences SMS |
| 10.9 | Haute | Bibliothèque et apprentissage numérique | Gérer prêts, retours et accès aux ressources par classe |
| 10.10 | Moyenne | Transport, cantine et services scolaires | Activer chaque service séparément et vérifier la facturation |
| 10.11 | Haute | Site Internet automatique par établissement | Publier uniquement les contenus approuvés de chaque école |
| 10.12 | Très haute | Audit global de sécurité et performance | Vérifier isolation, sauvegardes, restauration et charge, corriger les anomalies critiques avant déploiement |

#### Suivi de la phase 10.1

- [x] Revoir la connexion, le menu et le tableau de bord Web avec répartition par cycle.
- [x] Harmoniser l’accueil Android Parents, la sélection de l’école et de l’enfant et les fiches.
- [x] Étendre les composants aux formulaires, tableaux, écrans hors ligne et états d’erreur.
- [x] Automatiser les parcours français, anglais et haoussa des deux directions et de la famille de démonstration.
- [ ] Sur appareils physiques, contrôler TalkBack et le lecteur d’écran Web, le texte agrandi, les contrastes et les coupures pendant un envoi. Faire relire les libellés haoussa par un locuteur.

Le portail prévient lorsque le navigateur perd la connexion. Il ne conserve pas de nouvelle copie locale des données scolaires. Android Parents 0.8.6 affiche la dernière copie synchronisée après déverrouillage et distingue les envois en attente. Les documents et textes saisis par les écoles restent dans leur langue d’origine.

Pour reproduire les contrôles, exécuter la procédure Docker avec `NS_REHEARSE=1` et, sur un émulateur sans réseau, `cd android && ./gradlew :app:connectedDebugAndroidTest`. Le scénario Web vérifie le changement de langue, la perte et le retour du réseau, le clavier, le mouvement réduit, les effectifs et les exports. Le scénario Android vérifie notamment le changement d’école et les soldes dans les trois langues.

#### Phase 10.2 — Identité de chaque établissement · développement terminé

- [x] Configurer logo, couleur principale, accent, devise et signature dans **Configuration → Établissement**. La direction peut télécharger un spécimen sans enregistrer ses essais.
- [x] Appliquer l’identité au portail après connexion, à l’espace Web des familles et aux nouveaux PDF scolaires et financiers. Les bulletins archivés restent inchangés. Les factures et reçus utilisent la présentation en vigueur lors du téléchargement.
- [x] Préparer deux exemples Android hors ligne dans la version de démonstration. Choisir Aïssa puis Amina et ouvrir **Bulletins → Bulletin PDF**.
- [x] Extraire et ajuster les couleurs du logo, ouvrir la connexion Web et Android depuis le lien de l’école, appliquer le thème actif aux familles, même hors connexion après synchronisation.
- [x] Proposer la [démo en trois minutes](docs/pilote/DEMO_3_MIN.md) avec QR temporaire et révocable, réservé au spécimen.
- [ ] Recette terrain avant déploiement sur un téléphone physique et le réseau du site.

Pour la démonstration, ouvrir DEMO-A (vert et orange, signature NigerSCHOOL), puis DEMO-B (bleu et or, marque blanche). Ces styles sont initialisés uniquement sur de nouvelles bases de démonstration. Les installations existantes conservent leurs choix. Appliquer la migration Alembic 0021 avant de servir la nouvelle API. Aucun envoi externe automatique depuis l’aperçu.

#### Phase 10.3 — [Espace enseignants](docs/pilote/ENSEIGNANTS.md) · développement livré · recette terrain à réaliser

- [x] Premier lot Web et application Android dédiée avec cours affectés, appels par créneau, saisie des notes et publication de devoirs.
- [x] Chiffrement local des listes et des saisies validées, reprise des envois avec contrôle des droits et des doublons.
- [x] Tableau de bord, cours du jour à Niamey, notifications et traduction en français, anglais et haoussa.
- [x] Correction des saisies en attente, historique local et synchronisation Android en arrière-plan.
- [ ] Recette terrain sur appareils physiques et réseau de l’école, relecture du haoussa par les enseignants.

## Étapes suivantes

| Phase | Livraison | Validation attendue |
|---|---|---|
| 11 | Déploiement accompagné | Répéter l’import, rapprocher les effectifs et soldes, former les utilisateurs et signer la recette. |

Chaque module comprend ses migrations éventuelles, ses règles d’accès, son interface et ses tests sur les deux profils. Toute règle propre au pilote doit rester configurable et préserver les autres établissements.
