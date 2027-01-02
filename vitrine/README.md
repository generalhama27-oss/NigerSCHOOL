# Vitrine NigerSCHOOL

Ouvrir index.html depuis une copie complète du dossier ou lancer à la racine du dépôt la commande suivante.

```sh
python -m http.server 8787 --bind 127.0.0.1 --directory vitrine
```

Le site est autonome. Déployer uniquement index.html, site.js, style.css et assets sur un hébergement statique HTTPS distinct du portail. Servir les APK en téléchargement avec le type application/vnd.android.package-archive. Vérifier les conditions de diffusion et les mentions légales avant mise en ligne.

## Contenu

- Les quatre captures viennent des données fictives du pilote. L’image de classe est une illustration générée, sans partenariat revendiqué.
- Les tarifs reprennent le [dossier de partenariat](../docs/pilote/partenariat/Dossier-NigerSCHOOL.pdf). Modifier ensemble la grille, la fonction estimate et ses tests après validation.
- Le formulaire prépare un courriel dans la messagerie du visiteur. Seul le visiteur confirme l’envoi. Le texte est aussi disponible à copier. Le site ne conserve aucune demande. Les coordonnées publiques sont celles communiquées par le responsable du projet.
- L’APK 0.8.4 est un build de développement signé avec un certificat de test. Le réserver à des appareils de test sans données réelles. Lors d’une mise à jour, vérifier la signature avec apksigner, remplacer le fichier et sa référence dans index.html, puis recalculer SHA256SUMS depuis assets avec sha256sum. Ne jamais inclure de clé de signature dans le dépôt.

## Recette

Avec Playwright Python 1.58 et Chromium installés, lancer depuis la racine du dépôt.

```sh
CHROMIUM="$(command -v chromium)" python scripts/test_vitrine.py
```

Le test utilise un serveur local temporaire et vérifie les liens de téléphone et de courriel sans les ouvrir. Il n’ouvre aucune demande réelle.

## Publication sur GitHub Pages

[Site public](https://generalhama27-oss.github.io/NigerSCHOOL/). GitHub Pages sert la racine de la branche gh-pages. Les changements sur main restent en préparation jusqu’à la publication d’une nouvelle copie. Depuis la racine du dépôt, après validation du contenu sur main, publier les seuls fichiers publics avec les commandes suivantes.

```bash
git fetch origin main gh-pages
tree=$(git ls-tree origin/main:vitrine -- assets index.html site.js style.css | git mktree)
commit=$(git commit-tree "$tree" -p origin/gh-pages -m "Actualiser la vitrine")
git push origin "$commit:refs/heads/gh-pages"
```

Après le déploiement, vérifier le résultat du flux de contrôle pages.yml ou le lancer manuellement sur main. Il ouvre le site HTTPS et compare les téléchargements aux fichiers de référence. Les essais mobiles utilisent le mode tactile de Chromium.
