# Phase 9 — Procès-verbal technique de recette

**État proposé** — Essai sur données fictives. La réception contractuelle et la mise en production restent en attente. Référence [V2.1, sections 8, 17 et 18](NIGER_SCHOOL_Cahier_des_charges_v2.1.docx).

La base initiale comprend 500 élèves dans 20 classes pour DEMO-A et 80 dans 4 classes pour DEMO-B. Le scénario maternelle ne concerne que DEMO-A. Les tests créent ensuite des dossiers, clôturent une année et modifient les effectifs. Les rôles incluent notamment direction, secrétariat, responsable de cycle, enseignant, comptable et parent.

## Résultats mesurés

[Campagne automatisée du commit 69078c0](https://github.com/generalhama27-oss/NigerSCHOOL/actions/runs/53183532217). Mesures locales avec PostgreSQL 16 et Restic 0.18.0 sur les données fictives.

| Indicateur | Mesure |
|---|---|
| Tests serveur avec export | 39 réussis en 149,53 s, un avertissement de dépréciation du client HTTP de test |
| Restauration et comparaison | 25 s du lancement du nouveau conteneur à la fin de la comparaison, image déjà disponible |
| Cohérence | 71 tables publiques identiques selon les empreintes et les décomptes |
| Contenu après les scénarios | 589 élèves, 595 inscriptions, 6 paiements, 31 bulletins et 2 identifiants d’envois différés, données auxiliaires de test comprises |
| Charge sur la copie restaurée | 100 lectures réussies, 50 listes d’élèves et 50 consultations familiales. 95 lectures sur 100 en 1,090 s ou moins, maximum 1,541 s |

Les quatre tâches GitHub Actions ont réussi, y compris la vérification HTTPS sous Docker, le portail Web, l’émulateur Android et la compilation Firebase avec paramètres fictifs. La construction Docker locale était bloquée par la validation du certificat PyPI. Le contrôle Compose a donc été effectué sur GitHub.

La cible de trois secondes est respectée sur cet échantillon. Le premier essai de reprise a échoué lors de la restitution des rôles avec un administrateur nommé différemment. Le nouvel essai a réussi après alignement du rôle initial et exclusion de sa seule création en double. La procédure reste spécifique aux clusters jetables de ce test.

## Couverture des scénarios

Les noms de tests renvoient à [backend/tests](../backend/tests). Les contrôles automatisés passent par les API, sauf indication contraire.

| Réf. | Contrôle | Preuve et portée |
|---|---|---|
| T-01 | Création et matricule | test_school vérifie les deux formats et le premier numéro annuel |
| T-02 | Périmètre familial | test_z_completion et test_x_results contrôlent rattachement, révocation et refus du PDF à une autre famille |
| T-03 | Réinscription | test_school vérifie le matricule inchangé et deux inscriptions historiques |
| T-04 | Classe pleine | test_school compare les nombres d’élèves, responsables et inscriptions avant et après refus. Deux demandes concurrentes pour une place donnent un succès et un conflit |
| T-05 | Chevauchement | test_teaching vérifie le refus des créneaux incompatibles |
| T-06 | Note hors barème | test_x_results refuse 11 sur 10 et vérifie qu’aucune feuille ne subsiste |
| T-07 | Maternelle | test_x_results contrôle le PDF par compétences et l’absence de moyenne |
| T-08 | Publication | test_x_results vérifie la séparation des rôles et la visibilité après publication |
| T-09 | Correction | test_x_results exige un motif, contrôle sa présence dans le journal et conserve l’ancien PDF |
| T-10 | Paiement partiel | test_finance vérifie le solde, le reçu et les droits de consultation |
| T-11 | Trop-perçu | test_finance refuse 15 001 XOF sur un solde de 15 000 XOF |
| T-12 | Cloisonnement | test_school, test_messaging et test_finance vérifient les refus entre établissements |
| T-13 | Langue | test_portal enregistre et relit le haoussa. web/i18n.test.mjs contrôle les traductions. Relecture humaine des trois langues à faire |
| T-14 | Coupure Internet | check-compose.sh isole l’API et la base, teste les accès HTTPS locaux, une écriture et la lecture parentale. Le proxy reste accessible. Coupure physique du site à reproduire |
| T-15 | Reprise | Instance PostgreSQL 16 vierge sur le même hôte. Rôles, base, documents en base et comparaison de toutes les tables publiques. Essai sur matériel de secours à faire |
| T-16 | Charge | Deux directions et deux parents, huit lectures concurrentes au maximum. Le nombre réel d’utilisateurs simultanés du pilote reste inconnu |

## Reproduire la campagne

Sur un hôte de test avec Python 3.12, Docker Compose, OpenSSL, Restic et curl, installer les dépendances dans un environnement virtuel. Exécuter depuis la racine.

```sh
python -m pip install -r backend/requirements-dev.txt
bash scripts/recette.sh
bash scripts/check-compose.sh
```

La première commande de test crée deux conteneurs PostgreSQL temporaires et un dépôt Restic chiffré jetable. Après les opérations métier, elle sauvegarde les rôles et la base, relit intégralement le dépôt, restaure sur un autre cluster et compare les effectifs et empreintes des lignes, indépendamment de leur ordre. Les empreintes servent au contrôle de cohérence. Le compte PostgreSQL initial doit conserver le même nom pour rétablir les attributions de rôles. Les jetons de charge sont générés uniquement pour la copie fictive. Le test exclut la connexion, le navigateur, le réseau et le rendu PDF de la mesure.

La seconde commande construit un projet Compose éphémère avec certificats de test. Le contrôle distant simule le relais et exige le second facteur du personnel. Un essai sur le tunnel réel reste nécessaire.

## Conditions avant réception

- Refaire T-14 à T-16 sur le réseau, la machine de secours et les effectifs simultanés du pilote, y compris les écritures et PDF. Mesurer la disponibilité sur un mois.
- Organiser les sauvegardes indépendantes, les clés hors serveur et l’exercice mensuel. Vérifier la reprise des secrets MFA, des documents externes éventuels et de la configuration. La copie logique seule ne démontre ni une perte maximale de 15 minutes ni la reprise de tout le site en quatre heures.
- Confirmer le périmètre de priorité 2. Pour EF-19, valider les profils autorisés avec la direction. Pour EF-20, comparer statistiques et exports aux besoins du pilote.
- Terminer la recette sur téléphones physiques avec Firebase actif et signature de publication. Faire valider la confidentialité et les transferts éventuels par le référent juridique.
- Consigner les anomalies, leurs corrections et les résultats de contre-test avant décision. Aucune signature n’est présumée.

| Décision | Responsable | Date et visa |
|---|---|---|
| Validation technique du site | À désigner | En attente |
| Réception par la direction | À désigner | En attente |

## Complément de phase 9 — migration 0019

Cette mise à jour complète les essais initiaux ci-dessus. Appliquer `alembic upgrade head` avant le déploiement conjoint du serveur et du portail.

- EF-19. Activer Discipline dans la configuration. La direction et les surveillants voient les dossiers de leur école. Un incident concerne un élève inscrit et une date de l’année courante au plus tard aujourd’hui à Niamey. La consultation, la déclaration et la clôture sont journalisées sans recopier les récits. La clôture avec mesure prise est définitive. Aucun dossier dans les exports ou les vues familiales.
- EF-20. Le droit Statistiques ouvre les bilans par année et classe. Le responsable de cycle conserve son périmètre. Les effectifs comptent les inscriptions actives ou terminées. Chaque relevé d’appel compte, y compris les relevés par séance. Le taux de présence inclut les retards parmi les présences. Les moyennes utilisent les derniers bulletins périodiques publiés, ramenés sur 100, sans appréciations non chiffrées. Les totaux financiers annuels sont réservés à la direction avec le module Finance actif. Ils excluent les brouillons, les factures annulées et les paiements contre-passés.
- Les exports CSV et XLSX portent sur toute l’année sélectionnée dans la limite des cycles autorisés. Le sélecteur de cycle filtre uniquement le tableau à l’écran. Les libellés des fichiers sont en français. Les exports sont journalisés.
- La [sauvegarde nocturne](../infrastructure/backup/README.md) nécessite le support indépendant, une clé et l’activation du minuteur sur l’hôte cible. La recette vérifie le script, le dépôt chiffré, les données des deux écoles et un fichier externe témoin.

### Mesures du complément

La campagne locale a réussi les 41 tests serveur. Le dépôt Restic a été intégralement relu. Le fichier externe témoin a été comparé octet par octet et les 71 tables publiques ont été comparées en 20 secondes, démarrage du cluster de secours compris. La copie contenait notamment les deux incidents de démonstration, six paiements et 31 bulletins. Sur 100 lectures après restauration, le 95e centile était de 1,021 s et le maximum de 1,491 s. Ces mesures sur conteneurs jetables ne préjugent pas des délais sur le matériel de l’école.

Les fichiers systemd et le calendrier ont été vérifiés avec systemd-analyze. La recette exécute le script sans attendre le déclenchement nocturne. Le fonctionnement du minuteur sur l’hôte cible reste à confirmer avec le support monté.

[Campagne GitHub Actions du complément](https://github.com/generalhama27-oss/NigerSCHOOL/actions/runs/53184610772) — serveur, restauration, Docker, portail, Android et compilation Firebase validés.

## Clôture technique en environnement fictif

Les 41 tests serveur et les deux tests unitaires de supervision passent. Sur l’hôte de recette, la restauration logique et la comparaison des 71 tables ont pris 21 s. La reprise physique est un second exercice distinct. Après la copie de base contrôlée par pg_verifybackup, le test inscrit un marqueur par établissement, pose un point de restauration nommé, supprime les deux marqueurs et force la rotation du journal. Une instance isolée relit le WAL archivé et retrouve exactement DEMO-A et DEMO-B avant la suppression.

### Charge sur la base restaurée

Chaque palier exécute 50 lectures du registre et 50 consultations familiales avec quatre comptes fictifs. Les requêtes sont exécutées en processus avec PostgreSQL et les contrôles d’autorisation. Le nombre de fils représente la concurrence maximale demandée, pas un nombre de personnes distinctes.

| Fils | Lectures réussies | 95e centile | Maximum | Débit |
|---:|---:|---:|---:|---:|
| 8 | 100 | 1,104 s | 1,369 s | 16,4 req/s |
| 16 | 100 | 0,950 s | 1,052 s | 25,1 req/s |
| 24 | 100 | 1,236 s | 1,417 s | 23,6 req/s |

Ces 300 lectures sont sous le seuil de trois secondes. Le premier palier comprend le démarrage à froid. Le débit ne progresse plus entre 16 et 24 fils. Cet essai court ne permet pas de dimensionner le serveur du pilote.

Le [guide d’administration](ADMINISTRATION.md) décrit l’activation sur site. Les essais locaux ont vérifié la syntaxe des unités systemd, la création de secrets et le refus d’écraser une configuration. La notification distante a été simulée sans envoi à un tiers. Les contrôles physiques, juridiques, Android sur appareils, le test de délai en conditions réelles et les signatures listées plus haut restent ouverts.

[Campagne finale GitHub Actions](https://github.com/generalhama27-oss/NigerSCHOOL/actions/runs/53186051180) réussie. Le démarrage Docker par le mode de recette de l’installateur, les accès HTTPS des deux écoles, la détection de l’arrêt de l’API, l’absence de doublon au second contrôle et le rétablissement après redémarrage ont été vérifiés. Le portail, Android sur émulateur et la compilation Firebase avec paramètres fictifs sont validés.
