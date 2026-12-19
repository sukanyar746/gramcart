"""Accounts, roles, sessions and the audit log for the web portals.

Roles: admin, distributor, collector (staff, password login) and villager (name + phone, no password: a prototype
shortcut, see README). Passwords are stored only as PBKDF2-SHA256 hashes with a random salt.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass, field

SESSION_SECONDS = 12 * 3600
PBKDF2_ROUNDS = 200_000
ROLES = ("admin", "distributor", "collector")


class PortalError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class Actor:
    role: str                       # admin | distributor | collector | villager
    id: int | None = None
    username: str = ""
    name: str = ""
    distributor_id: str | None = None
    villages: list = field(default_factory=list)   # collector's assigned villages
    phone: str | None = None                       # villager
    village: str | None = None                     # villager

    def label(self) -> str:
        return f"{self.name or self.username or self.phone} ({self.role})"

    def public(self) -> dict:
        return {"role": self.role, "id": self.id, "username": self.username, "name": self.name,
                "distributor_id": self.distributor_id, "villages": self.villages,
                "phone": self.phone, "village": self.village}


SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, display_name TEXT, role TEXT NOT NULL,
    salt TEXT NOT NULL, pw_hash TEXT NOT NULL, distributor_id TEXT, active INTEGER NOT NULL DEFAULT 1,
    demo INTEGER NOT NULL DEFAULT 0, created_at REAL);
CREATE TABLE IF NOT EXISTS account_villages (account_id INTEGER, village TEXT, PRIMARY KEY (account_id, village));
CREATE TABLE IF NOT EXISTS villages (id TEXT PRIMARY KEY, name TEXT NOT NULL, district TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL, account_id INTEGER, phone TEXT, village TEXT,
    name TEXT, expires_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actor TEXT, role TEXT, action TEXT, entity TEXT, entity_id TEXT,
    before_json TEXT, after_json TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS chat_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, who TEXT, text TEXT, payload_json TEXT, created_at REAL);
"""


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return salt.hex(), digest.hex()


def check_password(password: str, salt_hex: str, hash_hex: str) -> bool:
    _, digest = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(digest, hash_hex)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Accounts:
    def __init__(self, store):
        self.db = store.db
        self.db.executescript(SCHEMA)
        self.db.commit()
        self._fails: dict[str, list[float]] = {}

    # --- audit ---
    def audit(self, actor: Actor | None, action: str, entity: str, entity_id="", before=None, after=None, reason=""):
        self.db.execute(
            "INSERT INTO audit_logs (ts, actor, role, action, entity, entity_id, before_json, after_json, reason) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (time.time(), actor.label() if actor else "system", actor.role if actor else "system", action, entity,
             str(entity_id), json.dumps(before, ensure_ascii=False, default=str) if before is not None else None,
             json.dumps(after, ensure_ascii=False, default=str) if after is not None else None, reason or ""))
        self.db.commit()

    def audit_log(self, limit: int = 100, village: str | None = None) -> list[dict]:
        rows = self.db.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # --- accounts ---
    def create(self, username: str, password: str, role: str, name: str = "", distributor_id: str | None = None,
               villages: list | None = None, demo: bool = False, actor: Actor | None = None) -> int:
        username = (username or "").strip().lower()
        if role not in ROLES:
            raise PortalError(400, "role must be admin, distributor or collector")
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", username):
            raise PortalError(400, "username: 3-32 letters, digits, dot, dash or underscore")
        if len(password or "") < 8:
            raise PortalError(400, "password must be at least 8 characters")
        if role == "distributor" and not distributor_id:
            raise PortalError(400, "a distributor account needs a distributor")
        if self.db.execute("SELECT 1 FROM accounts WHERE username = ?", (username,)).fetchone():
            raise PortalError(409, "username already exists")
        salt, h = hash_password(password)
        cur = self.db.execute(
            "INSERT INTO accounts (username, display_name, role, salt, pw_hash, distributor_id, demo, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)", (username, name, role, salt, h, distributor_id, int(demo), time.time()))
        aid = cur.lastrowid
        for v in villages or []:
            self.db.execute("INSERT OR IGNORE INTO account_villages VALUES (?, ?)", (aid, v))
        self.db.commit()
        self.audit(actor, "account.create", "account", aid, None, {"username": username, "role": role,
                                                                     "distributor_id": distributor_id,
                                                                     "villages": villages or []})
        return aid

    def _actor(self, row) -> Actor:
        villages = [r[0] for r in self.db.execute("SELECT village FROM account_villages WHERE account_id = ?",
                                                  (row["id"],))]
        return Actor(role=row["role"], id=row["id"], username=row["username"], name=row["display_name"] or "",
                     distributor_id=row["distributor_id"], villages=villages)

    def login(self, username: str, password: str) -> tuple[str, Actor]:
        username = (username or "").strip().lower()
        recent = [t for t in self._fails.get(username, []) if time.time() - t < 60]
        if len(recent) >= 5:
            raise PortalError(429, "Too many wrong attempts. Wait a minute and try again.")
        row = self.db.execute("SELECT * FROM accounts WHERE username = ? AND active = 1", (username,)).fetchone()
        ok = bool(row) and check_password(password or "", row["salt"], row["pw_hash"])
        if not ok:
            if not row:  # same cost as a real check, so timing does not reveal which usernames exist
                hash_password(password or "")
            self._fails[username] = recent + [time.time()]
            raise PortalError(401, "Wrong username or password")
        self._fails.pop(username, None)
        actor = self._actor(row)
        return self._new_session("staff", account_id=row["id"]), actor

    def villager_login(self, name: str, phone: str, village: str) -> tuple[str, Actor]:
        phone = re.sub(r"[^\d+]", "", phone or "")
        if not re.fullmatch(r"\+?\d{10,13}", phone):
            raise PortalError(400, "Enter a valid mobile number (10 digits)")
        name = (name or "").strip()[:60] or "Villager"
        token = self._new_session("villager", phone=phone, village=village, name=name)
        return token, Actor(role="villager", name=name, phone=phone, village=village)

    def _new_session(self, kind, account_id=None, phone=None, village=None, name=None) -> str:
        token = secrets.token_urlsafe(32)
        self.db.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
        self.db.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?,?)",
                        (_token_hash(token), kind, account_id, phone, village, name, time.time() + SESSION_SECONDS))
        self.db.commit()
        return token

    def actor_for(self, token: str | None) -> Actor | None:
        if not token:
            return None
        row = self.db.execute("SELECT * FROM sessions WHERE token_hash = ? AND expires_at > ?",
                              (_token_hash(token), time.time())).fetchone()
        if not row:
            return None
        if row["kind"] == "villager":
            return Actor(role="villager", name=row["name"] or "", phone=row["phone"], village=row["village"])
        acc = self.db.execute("SELECT * FROM accounts WHERE id = ? AND active = 1", (row["account_id"],)).fetchone()
        return self._actor(acc) if acc else None

    def logout(self, token: str | None) -> None:
        if token:
            self.db.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))
            self.db.commit()

    def list_accounts(self, role: str | None = None) -> list[dict]:
        q = "SELECT id, username, display_name, role, distributor_id, active, demo FROM accounts"
        rows = self.db.execute(q + (" WHERE role = ?" if role else "") + " ORDER BY id", (role,) if role else ()).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["villages"] = [v[0] for v in self.db.execute(
                "SELECT village FROM account_villages WHERE account_id = ?", (r["id"],))]
            out.append(d)
        return out

    def set_active(self, actor: Actor, account_id: int, active: bool) -> None:
        self.db.execute("UPDATE accounts SET active = ? WHERE id = ?", (int(active), account_id))
        if not active:
            self.db.execute("DELETE FROM sessions WHERE account_id = ?", (account_id,))
        self.db.commit()
        self.audit(actor, "account.activate" if active else "account.deactivate", "account", account_id)

    def assign_villages(self, actor: Actor, account_id: int, villages: list) -> None:
        before = [r[0] for r in self.db.execute("SELECT village FROM account_villages WHERE account_id = ?", (account_id,))]
        self.db.execute("DELETE FROM account_villages WHERE account_id = ?", (account_id,))
        for v in villages:
            self.db.execute("INSERT OR IGNORE INTO account_villages VALUES (?, ?)", (account_id, v))
        self.db.commit()
        self.audit(actor, "collector.assign_villages", "account", account_id, before, villages)

    # --- chat log (so a page reload keeps the conversation) ---
    def chat_add(self, phone: str, who: str, text: str, payload: dict | None = None) -> None:
        self.db.execute("INSERT INTO chat_log (phone, who, text, payload_json, created_at) VALUES (?,?,?,?,?)",
                        (phone, who, text, json.dumps(payload or {}, ensure_ascii=False, default=str), time.time()))
        self.db.commit()

    def chat_history(self, phone: str, limit: int = 200) -> list[dict]:
        rows = self.db.execute("SELECT * FROM chat_log WHERE phone = ? ORDER BY id DESC LIMIT ?", (phone, limit)).fetchall()
        return [{"who": r["who"], "text": r["text"], "payload": json.loads(r["payload_json"] or "{}"),
                 "ts": r["created_at"]} for r in reversed(rows)]
