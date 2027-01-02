# Identité visuelle et prospection de NigerSCHOOL

![Logo de NigerSCHOOL](Logo.svg)

Le logo de référence de la phase 10 est disponible en [SVG](Logo.svg) et [PNG](Logo.png). Les variantes Logo-blanc, Logo-noir et Symbole existent dans les deux formats. La version blanche nécessite un fond sombre.

| Support | À personnaliser | À imprimer |
|---|---|---|
| Charte graphique | [Word](Charte.docx) | [PDF](Charte.pdf) |
| Brochure commerciale | [Word](Brochure.docx) | [PDF](Brochure.pdf) |
| Demande d’audience | [Word](Audience.docx) | [PDF](Audience.pdf) |
| Devis | [Word](Devis.docx) | [PDF](Devis.pdf) |
| Facture | [Word](Facture.docx) | [PDF](Facture.pdf) |

Dupliquer les modèles en privé. Remplacer les champs entre crochets dans la lettre et joindre la brochure. Ajouter les coordonnées du prestataire pour une diffusion séparée.

Les [tarifs du partenariat](../partenariat/Dossier-NigerSCHOOL.pdf) restent indicatifs. Obtenir leur validation avant tout devis. Les calculs sont manuels. Multiplier chaque quantité par son prix HT, additionner les lignes et ajouter les taxes applicables. Déduire du TTC uniquement les acomptes effectivement reçus sur la facture. Exemple fictif pour 150 000 XOF TTC et 75 000 XOF encaissés, le solde est de 75 000 XOF.

Avant émission, faire vérifier par le comptable la numérotation, le régime fiscal, les mentions obligatoires et le dispositif de facturation applicable au Niger. Conserver les pièces renseignées et signées hors de GitHub.

## Intégration du logo validé

Le portail et l’assistant utilisent la signature blanche sur fond vert et le symbole en favicon. L’application Parents 0.8.4 reprend le symbole au démarrage et dans son icône adaptative. Les documents scolaires conservent le nom de l’établissement en tête. La signature en pied de page identifie le logiciel. Les PDF déjà émis restent inchangés.

Pour remplacer les ressources lors d’une prochaine évolution, copier les fichiers sans réexporter le dessin.

| Source | Destination depuis la racine du dépôt |
|---|---|
| Logo-blanc.svg et Symbole.svg | web/public/ |
| Logo-blanc.png | android/app/src/main/res/drawable-nodpi/brand_white.png |
| Symbole.png | android/app/src/main/res/drawable-nodpi/symbol.png |
| Logo.png | backend/app/brand.png |

Rejouer le [parcours des deux écoles](../REPETITION.md), vérifier le chargement des images dans Chromium et contrôler la lisibilité des PDF à l’impression. Renouveler aussi les captures intégrées à la [présentation](../Presentation-NigerSCHOOL.pdf) et à la [brochure](Brochure.pdf).
