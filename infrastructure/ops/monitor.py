"""Sonde locale ou distante. Aucun contenu scolaire dans les alertes."""
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(url, payload=None, ca=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS requis")
    client = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context(cafile=ca)))
    req = Request(url, data=json.dumps(payload).encode() if payload else None,
                  headers={"Content-Type": "application/json"})
    with client.open(req, timeout=6) as reply:
        if not 200 <= reply.status < 300:
            raise ValueError("HTTP")
        if not payload and json.load(reply).get("status") != "ok":
            raise ValueError("API")


def sql(compose=("docker","compose")):
    query = """SELECT current_setting('archive_mode')='on'
        AND current_setting('archive_library')='basic_archive'
        AND (SELECT setting::int BETWEEN 1 AND 300 FROM pg_settings WHERE name='archive_timeout')
        AND last_archived_time IS NOT NULL
        AND (last_failed_time IS NULL OR last_failed_time<last_archived_time)
        AND NOT EXISTS (SELECT FROM pg_ls_dir('pg_wal/archive_status') f
          WHERE f LIKE '%.ready' AND
          (pg_stat_file('pg_wal/archive_status/'||f,true)).modification < now()-interval '5 minutes')
        FROM pg_stat_archiver"""
    return subprocess.check_output(
        [*compose,"exec","-T","db","sh","-ec",
         'psql -XAt -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'],
        input=query.encode(), timeout=12, stderr=subprocess.DEVNULL).strip() == b"t"


def problems():
    errors = []
    try:
        send(os.environ["NS_HEALTH_URL"], ca=os.getenv("NS_CA_FILE"))
    except Exception:
        errors.append("HTTPS/API")
    if os.getenv("NS_REMOTE_ONLY") == "1":
        return errors
    root = Path("/mnt/nigerschool-backup")
    if not os.path.ismount(root):
        errors.append("Support absent")
    for path in (root, Path("/var/lib/docker")):
        try:
            usage = shutil.disk_usage(path)
            if usage.free < usage.total * 0.15:
                errors.append("Espace faible " + str(path))
        except OSError:
            errors.append("Disque inaccessible " + str(path))
    try:
        if not sql():
            errors.append("Archivage WAL")
    except Exception:
        errors.append("PostgreSQL")
    for path, hours, message in [
        (root/"postgres/base", 32, "Copie physique"),
        (Path("/var/lib/nigerschool/backup-ok"), 30, "Sauvegarde Restic"),
    ]:
        try:
            stamp = (max(p.stat().st_mtime for p in path.iterdir() if p.name.endswith("Z")
                         and (p/"backup_manifest").is_file()) if hours == 32 else path.stat().st_mtime)
            if time.time() - stamp > hours * 3600:
                errors.append(message)
        except (OSError, ValueError):
            errors.append(message)
    try:
        subprocess.run(["openssl","x509","-noout","-checkend","1209600","-in",
                        "infrastructure/nginx/certs/fullchain.pem"], check=True,
                       timeout=5, capture_output=True)
    except Exception:
        errors.append("Certificat TLS")
    return errors


def report(errors, state, webhook):
    previous = json.loads(state.read_text()) if state.exists() else {}
    now = time.time()
    if errors == previous.get("alerts", []) and (not errors or now-previous.get("time",0)<3600):
        return
    payload = {"service":"NigerSCHOOL", "status":"incident" if errors else "recovered",
               "alerts":errors, "time":now}
    print(json.dumps(payload), flush=True)
    if webhook:
        send(webhook, payload)
    temp = state.with_suffix(".tmp")
    temp.write_text(json.dumps(payload))
    temp.replace(state)


if __name__ == "__main__":
    current = problems()
    try:
        report(current, Path(os.getenv("NS_STATE", "/var/lib/nigerschool/status.json")),
               os.getenv("NS_ALERT_URL"))
    except Exception:
        sys.exit("Alerte non livrée, nouvelle tentative au prochain contrôle")
    sys.exit(1 if current else 0)
