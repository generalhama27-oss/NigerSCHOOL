"""Administration avec le compte propriétaire (hors API) : création des établissements et des premiers comptes.

    python -m app.cli create-establishment --code NS --name "Complexe scolaire ..."
    python -m app.cli create-user --establishment NS --username direction1 --role direction
"""
import argparse
import getpass
import os
import sys

from sqlalchemy import create_engine, text

from app.core.security import hash_password, password_is_strong


def owner_engine():
    return create_engine(os.environ["NS_OWNER_DATABASE_URL"])


def create_establishment(engine, code: str, name: str) -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO establishments(code, name) VALUES (:c, :n)"), {"c": code, "n": name})


def create_user(engine, establishment_code: str, username: str, role: str, password: str) -> None:
    if not password_is_strong(password):
        raise ValueError("Mot de passe trop faible (10 caractères et 5 caractères distincts au moins).")
    with engine.begin() as c:
        est = c.execute(text("SELECT id FROM establishments WHERE code=:c"), {"c": establishment_code}).scalar_one()
        role_id = c.execute(text("SELECT id FROM roles WHERE code=:r AND scope='establishment'"), {"r": role}).scalar_one()
        uid = c.execute(text("INSERT INTO users(establishment_id, username, password_hash) VALUES (:e,:u,:h) RETURNING id"),
                        {"e": est, "u": username, "h": hash_password(password)}).scalar_one()
        c.execute(text("INSERT INTO user_roles(user_id, role_id, establishment_id) VALUES (:u,:r,:e)"), {"u": uid, "r": role_id, "e": est})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("create-establishment")
    p.add_argument("--code", required=True)
    p.add_argument("--name", required=True)
    p = sub.add_parser("create-user")
    p.add_argument("--establishment", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--role", required=True)
    p = sub.add_parser("portal-admin")
    p.add_argument("--establishment", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--revoke", action="store_true")
    args = parser.parse_args(argv)
    engine = owner_engine()
    if args.cmd == "portal-admin":
        with engine.begin() as c:
            uid, eid = c.execute(text("""SELECT u.id,e.id FROM users u JOIN establishments e
                ON e.id=u.establishment_id JOIN user_roles ur ON ur.user_id=u.id JOIN roles r
                ON r.id=ur.role_id WHERE r.code='direction' AND u.username=:u AND e.code=:e"""),
                {"u": args.username, "e": args.establishment}).one()
            sql = ("DELETE FROM portal_admins WHERE user_id=:u AND establishment_id=:e" if args.revoke
                   else "INSERT INTO portal_admins VALUES (:u,:e) ON CONFLICT DO NOTHING")
            c.execute(text(sql), {"u": uid, "e": eid})
        return 0
    if args.cmd == "create-establishment":
        create_establishment(engine, args.code, args.name)
    else:
        create_user(engine, args.establishment, args.username, args.role, getpass.getpass("Mot de passe : "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
