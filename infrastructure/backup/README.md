# Sauvegarde nocturne de NigerSCHOOL

Le minuteur systemd lance le script de sauvegarde à 2 h à Niamey, avec un décalage maximal de cinq minutes et un rattrapage après arrêt. Le minuteur ne s’active pas lors d’une mise à jour Git. Le déploiement cible un hôte Linux avec Docker Compose, Restic, tar et flock.

## Mise en service sur le serveur de l’école

1. Installer le projet dans /opt/NigerSCHOOL avec son fichier .env protégé. Utiliser le même nom de projet Compose que pour le déploiement. Le service lance les outils PostgreSQL 16 du conteneur db. Vérifier le montage indépendant /mnt/nigerschool-backup. Le service refuse de démarrer si ce répertoire n’est pas un point de montage.
2. Créer /etc/nigerschool en mode 700 et y stocker un fichier restic.key de mode 600 avec un secret aléatoire unique. Conserver deux copies sécurisées indépendantes hors du serveur. Pour éviter de perdre l’accès aux sauvegardes, ne jamais remplacer une clé existante sans procédure de rotation Restic. Initialiser une seule fois un dépôt Restic dédié et vide sur le support indépendant.
3. Créer /etc/nigerschool/backup.env en mode 600. Adapter PGDATABASE à NS_DB_NAME. DOCS_DIR est facultatif pour les éventuels documents externes. Il doit désigner un répertoire de documents distinct du dépôt, des clés et du répertoire temporaire. Les pièces gérées en base sont incluses dans le dump. Utiliser des chemins absolus.

```ini
PGDATABASE=nigerschool
PGUSER=ns_owner
RESTIC_REPOSITORY=/mnt/nigerschool-backup/restic
RESTIC_PASSWORD_FILE=/etc/nigerschool/restic.key
# DOCS_DIR=/srv/nigerschool/documents
```

4. Depuis la racine, en tant qu’administrateur, après vérification du montage et initialisation du dépôt, installer et tester avant activation.

```sh
install -m 644 infrastructure/backup/nigerschool-backup.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl start nigerschool-backup.service
journalctl -u nigerschool-backup.service -n 20
systemctl enable --now nigerschool-backup.timer
systemctl list-timers nigerschool-backup.timer
```

## Contrôles

Vérifier quotidiennement le résultat et la date du dernier instantané. Le service crée db.dump, roles.sql et, si configuré, documents.tar. Le stockage temporaire avant chiffrement doit être protégé et suffisamment dimensionné. Restic chiffre le dépôt et vérifie sa structure avant la rétention de 14 sauvegardes quotidiennes, 8 hebdomadaires et 12 mensuelles par hôte. Surveiller les échecs de montage et l’espace disponible. Conserver également la configuration, les certificats et les clés MFA séparément.

La commande `bash scripts/recette.sh` teste le même script avec deux écoles fictives et une instance PostgreSQL vierge. Chaque mois, restaurer aussi une vraie copie sur un hôte de secours isolé, valider les rôles, les documents, les paiements, les bulletins et consigner les délais. Ne jamais rejouer roles.sql sur la base active. La sauvegarde quotidienne ne garantit pas une perte maximale de quinze minutes. L’archivage continu et la copie hors site nécessitent une configuration distincte.
