# NigerSCHOOL — Guide d’administration, phase 9

## 1. Préparer le serveur

Ce guide cible Linux avec systemd, PostgreSQL 16 dans Docker, Docker Compose v2 récent, Bash, Node.js 24 et npm, Python 3.12, OpenSSL, Restic, tar et util-linux. Utiliser un compte d’administration habilité. Les commandes partent de la racine du dépôt dans `/opt/NigerSCHOOL`. Le code, les unités et la configuration exécutés avec privilèges doivent être protégés en écriture.

Monter à `/mnt/nigerschool-backup` un volume **indépendant et chiffré**, accessible au démarrage avant Docker. Vérifier la persistance du montage et la disponibilité des clés de secours. L’archive physique et les journaux PostgreSQL contiennent toutes les écoles et ne bénéficient pas du chiffrement Restic. Réserver un répertoire vide à cette instance exclusivement. Ne jamais partager une archive WAL entre deux clusters.

### Installation neuve

1. Lancer `bash scripts/install.sh init`. Cette commande crée un fichier .env privé et refuse de remplacer un fichier existant. Sauvegarder les secrets hors machine, notamment NS_MFA_KEY.
2. Adapter NS_LAN_BIND à l’adresse privée de l’école et NS_TUNNEL_BIND uniquement à l’interface WireGuard. Les deux entrées écoutent initialement sur la boucle locale. Ne jamais exposer l’entrée locale au public. Limiter les ports avec le pare-feu. Le réseau distant utilise le relais PROXY protocol. Ni PostgreSQL ni FastAPI ne doivent être directement accessibles.
3. Placer le certificat, sa chaîne et sa clé dans infrastructure/nginx/certs sous les noms fullchain.pem et privkey.pem. Vérifier le nom DNS, la chaîne et les permissions. Exécuter les commandes suivantes sur le serveur préparé.

```sh
bash scripts/install.sh check
bash scripts/install.sh install
docker compose ps
curl -fsS https://ecole.example/api/v1/health
```

Remplacer ecole.example par le nom réel. L’installation construit le portail et les images, prépare les répertoires privés d’archive, lance les migrations et les services, vérifie Nginx et crée une copie physique dont le manifeste est contrôlé. Une construction initiale nécessite Internet ou un miroir local. Si une étape échoue, consulter les journaux et conserver les données. Ne jamais recréer les secrets pour réparer un démarrage.

### Premier établissement

```sh
docker compose run --rm migrate python -m app.cli create-establishment --code NS --name "École pilote"
docker compose run --rm migrate python -m app.cli create-user --establishment NS --username direction1 --role direction
docker compose run --rm migrate python -m app.cli portal-admin --establishment NS --username direction1
```

Saisir le mot de passe au clavier. Se connecter sur le réseau local et terminer l’assistant. Contrôler les cycles, périodes, modules, barèmes et habilitations avant l’import. Ne jamais charger les données fictives sur le serveur de production. Les responsabilités de direction et d’administration du portail peuvent être séparées en retirant le privilège avec `portal-admin --revoke` après nomination d’un autre administrateur.

## 2. Activer les tâches planifiées

Préparer la clé privée et le fichier /etc/nigerschool/backup.env selon le [guide Restic](../infrastructure/backup/README.md). Initialiser une seule fois le dépôt vide avec les valeurs RESTIC_REPOSITORY et RESTIC_PASSWORD_FILE de ce fichier. Utiliser un répertoire différent de postgres sur le support indépendant. Ne pas écraser un dépôt existant.

Créer /etc/nigerschool/monitor.env en mode 600. Exemple minimal à personnaliser avant activation.

```ini
NS_HEALTH_URL=https://ecole.example/api/v1/health
# NS_CA_FILE=/etc/nigerschool/autorite-interne.pem
# NS_ALERT_URL=https://supervision.example/point-de-reception-secret
```

Le destinataire HTTPS facultatif doit accepter un POST JSON et répondre en 2xx sans redirection. Le message comporte service, status (incident ou recovered), alerts et time en secondes Unix. Aucun nom d’élève ni jeton de connexion n’est transmis. Sans destinataire, les événements restent dans le journal systemd. Restreindre l’accès à l’URL et tester le canal avant le pilote.

```sh
bash scripts/install.sh services
systemctl start nigerschool-monitor.service
systemctl list-timers 'nigerschool-*'
journalctl -u nigerschool-monitor.service -n 30
```

| Tâche | Fréquence | Contrôle |
|---|---|---|
| PostgreSQL basic_archive | En continu, changement de segment après 300 s en présence d’écritures | pg_stat_archiver, segments en attente |
| Copie physique | 00 h 15 à Niamey, décalage maximal 5 min | pg_verifybackup, répertoire UTC terminé par Z |
| Sauvegarde Restic | 02 h à Niamey, décalage maximal 5 min | Vérification du dépôt, rétention et horodatage du succès |
| Supervision | Chaque minute | HTTPS, PostgreSQL, archivage, montage, stockage, certificat et fraîcheur des copies |

Une alerte inchangée est répétée au bout d’une heure. Un échec de transmission est retenté au contrôle suivant si l’incident persiste. Les seuils sont 15 % d’espace libre, 14 jours de validité TLS, 5 minutes d’attente d’un segment prêt, 30 h sans sauvegarde Restic et 32 h sans copie physique. Adapter le chemin de stockage Docker du moniteur si Docker utilise un autre répertoire que /var/lib/docker.

**Panne complète du serveur** — installer également la sonde sur un second hôte disposant d’un accès HTTPS au portail. Copier monitor.py et les deux unités nigerschool-monitor, conserver les mêmes chemins ou adapter WorkingDirectory et ExecStart. Configurer NS_REMOTE_ONLY=1, NS_HEALTH_URL et un canal d’alerte autonome. Activer seulement nigerschool-monitor.timer. Une sonde locale ne peut pas signaler sa propre coupure électrique. Le mode distant teste le point de santé, pas les disques.

## 3. Exploitation quotidienne

```sh
docker compose ps
docker compose logs --tail 60 api nginx
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -x -c "TABLE pg_stat_archiver"'
journalctl -u nigerschool-base.service -u nigerschool-backup.service -n 30
df -h /mnt/nigerschool-backup /var/lib/docker
```

- **API indisponible** — vérifier DNS, alimentation, réseau local, certificat, Nginx, puis santé de la base. Après diagnostic, relancer uniquement le composant en défaut. Contrôler le retour de la sonde et les accès des deux profils.
- **WAL en retard** — contrôler montage, droits du compte postgres, capacité et dernier échec. Corriger la cause avant saturation. Ne jamais supprimer de fichiers de pg_wal. En cas de rupture de chaîne, conserver les anciens fichiers et établir une nouvelle copie physique vérifiée.
- **Capacité** — les copies physiques quotidiennes et le WAL sont indépendants de la rotation Restic. Ils ne sont pas purgés automatiquement. Budgéter au moins la taille du cluster par copie plus les segments de 16 Mio. Examiner la croissance quotidiennement. Après un essai réussi, conserver au moins deux chaînes vérifiées. Faire valider par le responsable PostgreSQL tout retrait de copies obsolètes et de segments antérieurs à la plus ancienne copie conservée, en tenant compte des changements de chronologie. Ne jamais purger selon le seul âge des fichiers.
- **TLS** — renouveler avant expiration, vérifier la nouvelle chaîne et la clé, puis exécuter `docker compose exec nginx nginx -t` et `docker compose exec nginx nginx -s reload`.
- **Mise à jour** — sauvegarder .env, configurations, clé MFA et version déployée. Tester une restauration, planifier l’interruption et arrêter les écritures. Appliquer le code validé, reconstruire web/dist, lancer `docker compose up -d --build --wait`, vérifier la migration, l’accès local et le relais. Pour une installation antérieure sans WAL, prévoir une fenêtre de redémarrage PostgreSQL, préparer les mêmes répertoires avec les permissions postgres et ajouter le fichier Compose WAL sans changer le nom du projet ni son volume de données. Ne jamais utiliser down -v en exploitation.

## 4. Restaurer à un instant choisi

Sur une machine de secours isolée, partir d’une copie physique **terminée avant** l’incident. Utiliser la même version majeure, architecture et extensions. Conserver les originaux en lecture seule. Relever le dernier instant sûr en UTC, l’horodatage du dernier segment reçu et l’heure de début de l’intervention.

1. Suspendre les écritures et isoler le primaire. Vérifier le manifeste de la copie avec pg_verifybackup. Dupliquer le répertoire vers un répertoire de données vide appartenant à postgres, mode 700. Monter les segments sous /archive/wal en lecture seule. Ne pas utiliser le volume du primaire.
2. Dans la copie uniquement, ajouter les paramètres ci-dessous à postgresql.auto.conf. Remplacer impérativement la date d’exemple. Créer le fichier vide recovery.signal dans cette copie.

```ini
restore_command = 'cp /archive/wal/%f %p'
recovery_target_time = '2026-10-15 09:42:00+00'
recovery_target_action = 'pause'
archive_mode = off
listen_addresses = ''
```

3. Démarrer PostgreSQL isolé sans la surcharge Compose WAL du primaire. Suivre les journaux et confirmer la pause avec pg_is_in_recovery() et pg_is_wal_replay_paused(). Vérifier les écoles, derniers paiements, corrections et effectifs via socket local. Si la cible n’est pas atteinte, rechercher le segment manquant ou choisir une autre chaîne. Ne jamais valider une reprise incomplète.
4. Après validation, terminer la récupération avec pg_wal_replay_resume(), confirmer la sortie du mode récupération et établir une nouvelle chaîne d’archivage sur un emplacement distinct. Restaurer séparément documents externes, certificats, configuration et secrets. Écarter l’ancien primaire avant réouverture. Consigner la perte effective et la durée totale.

Les objectifs de 15 minutes de perte maximale et de 4 heures de reprise concernent tout le site. Un changement de segment toutes les cinq minutes ne les garantit pas. L’essai automatisé utilise un point nommé et force la rotation pour limiter le temps de test. Refaire chaque mois une restauration depuis le support indépendant, sans rotation forcée, et contrôler aussi la sonde sur panne physique.

## 5. Recette reproductible

Sur une machine de test uniquement, installer les dépendances backend/requirements-dev.txt, puis lancer `bash scripts/recette.sh` et `bash scripts/check-compose.sh`. La première commande vérifie la sauvegarde logique, la lecture sous charge et la restauration ciblée. La seconde utilise un projet jetable avec certificats de test, données fictives, démarrage par l’installateur et interruption de l’API. Pour les tests unitaires de livraison des alertes, lancer `python -m unittest infrastructure.ops.test_monitor`. Les mesures détaillées et les réserves de réception figurent dans le [procès-verbal](RECETTE-V2.1.md).
