# NigerSCHOOL — décisions applicables à la V1

Le [cahier des charges v2.1](NIGER_SCHOOL_Cahier_des_charges_v2.1.docx) fait foi. Le SQL v3 et les diagrammes importés décrivent l’ancien périmètre. Pour installer ou faire évoluer une base, utiliser Alembic. Ne pas charger le fichier SQL historique en complément.

## Écarts et décisions

| Décision | État et suite à donner |
|---|---|
| D1, D2 | Web pour le personnel, Android pour les parents. Les comptes élèves de démonstration restent disponibles pour les tests V2. La V1 refuse la connexion, le renouvellement et les jetons élèves existants. |
| D3 | Le proxy distingue les entrées locale et distante. Le personnel distant conserve le second facteur. Le test Docker simule le relais avec PROXY protocol, sans liaison WireGuard réelle. |
| D4 à D6 | Le premier lot inclut la soumission par l’enseignant, la validation par le responsable de cycle et la publication par la direction. Conserver les compétences en maternelle et configurer les périodes et barèmes par cycle. |
| D7 | Le paramètre infirmerie est rétabli désactivé. Aucun dossier médical dans la V1 standard. Discipline et demandes administratives restent prévues. |
| D8 | La migration 0006 rétablit les devoirs et la trace de réalisation par élève avec isolation entre écoles. Elle ne récupère pas les données supprimées par 0003. La migration 0015 ajoute la diffusion aux inscrits, le suivi parental et les écrans de classe. Calendrier en V1. Dépôt de cours et QR en V2. |
| D9, D10 | IA, GPS et assistant hors V1. SMS et courriel après sélection du prestataire. |
| D11 | Phase 3. Le compte parent conserve une école d’origine. Une invitation vérifiée rattache une fiche par autre établissement. Le parent choisit son école dans la vue famille. Seuls les enfants sous sa responsabilité légale sont visibles. Les comptes déjà créés restent distincts. |
| D12 | Confirmer équipe, budget et échéances avant engagement de livraison. |
| D13 à D16 | Avant le pilote, mesurer la perte maximale de 15 minutes et la reprise en 4 heures. Valider machine de secours et autonomie électrique de 4 heures. Avis juridique préalable au relais et à la copie hors site. |

## Suivi des exigences fonctionnelles

| Référence | Priorité | Étape de validation |
|---|---|---|
| EF-01 | 1 | Phases 0 à 2. Authentification et isolation testées, permissions métier à compléter par module. |
| EF-02 | 1 | Phases 1 et 2. Configurer deux écoles sans modifier le code. |
| EF-03 à EF-05 | 1 | Phase 3. Matricule, responsables légaux, inscription atomique et contrôle de capacité. |
| EF-06 et EF-07 | 1 | Phase 4. Personnel et statuts, pièces jointes, affectations annuelles, horaires actuels et futurs, conflits, appel, justificatifs, bilans archivés et notifications dans Mes enfants. Canaux externes selon D9 et D10. |
| EF-08 à EF-11 | 1 | Phase 5 testée sur les deux écoles fictives. Notes, compétences, absences, dispenses, validation par cycle, publication collective, corrections, classements, décisions et PDF périodiques et annuels versionnés. Règles et modèle à valider sur une école pilote. |
| EF-12 et EF-13 | 1 | Phase 6 testée sur les deux écoles. Grilles par niveau, échéances, facturation individuelle et collective en XOF, PDF, soldes familiaux et rapprochement des espèces avec contre-passations motivées. |
| EF-14 | 1 | Phases 7 et 8. Consultation parentale des présences, devoirs, résultats publiés et soldes. |
| EF-15 à EF-17 | 2 | Phases 4 et 7. Horaires sans conflit, devoirs, annonces de classe, fils privés et pièces jointes disponibles. Calendrier, filtres, annonces par cycle et établissement, notifications du portail et accusés de lecture testés sur les deux écoles. |
| EF-18 à EF-20 | 2 | Demandes de documents livrées en phase 7 avec traitement par la direction et le secrétariat. Incidents réservés à la direction et aux surveillants, indicateurs par classe et exports CSV et XLSX en phase 9. |
| EF-21 | 1 | Dès la phase 2 puis Android. Français, anglais et haoussa. |
