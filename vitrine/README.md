# Vitrine NigerSCHOOL

Ouvrir index.html depuis une copie complète du dossier ou lancer à la racine du dépôt la commande suivante.

```sh
python -m http.server 8787 --bind 127.0.0.1 --directory vitrine
```

Le site est autonome. Déployer uniquement index.html, site.js, style.css et assets sur un hébergement statique HTTPS distinct du portail. Servir les APK en téléchargement avec le type application/vnd.android.package-archive. Vérifier les conditions de diffusion et les mentions légales avant mise en ligne.

## Contenu

- Les quatre captures viennent des données fictives du pilote. L’image de classe est une illustration générée, sans partenariat revendiqué.
- Les tarifs reprennent le [dossier de partenariat](../docs/pilote/partenariat/Dossier-NigerSCHOOL.pdf). Modifier ensemble la grille, la fonction estimate et ses tests après validation.
- Le formulaire prépare une demande publique GitHub à confirmer par le visiteur. Il ne collecte pas de texte libre et ne réserve pas de créneau. Les réponses sont publiques. Avant d’ajouter un canal privé, confirmer les coordonnées auprès de la direction du projet.
- L’APK 0.8.4 est un build de développement signé avec un certificat de test. Le réserver à des appareils de test sans données réelles. Lors d’une mise à jour, vérifier la signature avec apksigner, remplacer le fichier et sa référence dans index.html, puis recalculer SHA256SUMS depuis assets avec sha256sum. Ne jamais inclure de clé de signature dans le dépôt.

## Recette

Avec Playwright Python 1.58 et Chromium installés, lancer depuis la racine du dépôt.

```sh
CHROMIUM="$(command -v chromium)" python scripts/test_vitrine.py
```

Le test utilise un serveur local temporaire et intercepte le départ vers GitHub. Il n’ouvre aucune demande réelle.
