# NIGER SCHOOL — Fichiers d'infrastructure (étape 4)
- relais/ : Nginx (transmission TLS sans déchiffrement) et WireGuard du VPS
- serveur/ : WireGuard et Nginx de l'école
- sauvegarde/ : backup.sh (quotidien) et restore-test.sh (mensuel), à lancer avec l'utilisateur système postgres

Testé ici : syntaxe des deux configurations Nginx ; sauvegarde puis restauration sur la base d'essai.
Non testé : tunnel WireGuard réel, certificats, proxy_protocol de bout en bout, Docker Compose.
Restauration sur un serveur neuf : appliquer d'abord roles.sql, puis pg_restore, puis recopier les documents.
Le squelette Docker Compose reste à adapter (port 8443 limité au tunnel, certificats, volumes, upstream api).
Accès distant : parents, élèves et personnel passent par le même tunnel ; l'API exige le code à usage unique du personnel lorsque X-Access vaut remote.
Aucune clé ni aucun mot de passe réel ne doit être placé dans Git.
