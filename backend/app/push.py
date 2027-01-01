"""Exécuter périodiquement avec les identifiants des établissements d'origine."""
import hashlib
import json
import sys
from uuid import UUID

from fastapi import Response
from sqlalchemy import text

from app.api.v1.records import snapshot
from app.core.security import decrypt_secret
from app.db.models import User
from app.db.session import tenant_session
from app.deps import Ctx, load_roles, suspended


def stamp(data):
    fields = dict(posts="staff_reply", papers="updated", bills="balance",
                  alerts="changed_at", reports="version")
    changes = sorted((section, str(row["id"]), str(row["child_id"]), str(row.get(field)))
                     for section, field in fields.items() for row in data[section])
    return hashlib.sha256(json.dumps(changes).encode()).hexdigest()


def dispatch(school, send):
    with tenant_session(school) as db:
        db.execute(text("DELETE FROM mobile_devices WHERE expires<=now()"))
        devices = db.execute(text("SELECT parent,device FROM mobile_devices")).all()
    failures = 0
    for uid, device in devices:
        try:
            with tenant_session(school, uid) as db:
                args = dict(u=uid, d=device)
                where = " WHERE parent=:u AND device=:d"
                row = db.execute(text("SELECT * FROM mobile_devices" + where +
                                      " FOR UPDATE SKIP LOCKED"), args).first()
                if not row:
                    continue
                user = db.get(User, uid)
                roles = load_roles(db, uid)
                if not user or not user.is_active or user.must_change_password or                         "parent" not in roles or suspended(db, uid):
                    db.execute(text("DELETE FROM mobile_devices" + where), args)
                    continue
                current = stamp(snapshot(Response(), Ctx(db, user, roles, "remote")))
                if current == row.stamp:
                    continue
                if send(decrypt_secret(row.encrypted_token)):
                    db.execute(text("UPDATE mobile_devices SET stamp=:s" + where),
                               dict(args, s=current))
                else:
                    db.execute(text("DELETE FROM mobile_devices" + where), args)
        except Exception:
            failures += 1
    return failures


def main():
    import firebase_admin
    from firebase_admin import messaging

    firebase_admin.initialize_app(options={"httpTimeout": 10})

    def send(token):
        try:
            messaging.send(messaging.Message(token=token, data={"sync": "1"},
                android=messaging.AndroidConfig(collapse_key="family")))
            return True
        except messaging.UnregisteredError:
            return False

    if len(sys.argv) < 2:
        raise SystemExit("Indiquer les UUID des établissements")
    if sum(dispatch(UUID(value), send) for value in sys.argv[1:]):
        raise SystemExit("Livraisons à réessayer")


if __name__ == "__main__":
    main()
