"""Website accounts shared with the ASP.NET backend."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from urllib.parse import parse_qsl
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth")
sessions: dict[str, str] = {}


class Login(BaseModel):
    email: str
    password: str


class Registration(Login):
    name: str


class Launch(BaseModel):
    init_data: str
    role: Literal["user", "shelter", "admin"]


def telegram_id(data: str) -> int:
    token = os.getenv("MINI_BOT_TOKEN")
    if not token:
        raise HTTPException(503, "Вход через Telegram пока не настроен.")
    try:
        if len(data) > 16384:
            raise ValueError
        pairs = parse_qsl(data, keep_blank_values=True, strict_parsing=True)
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError
        signature = fields.pop("hash")
        check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
        key = hmac.digest(b"WebAppData", token.encode(), "sha256")
        expected = hmac.digest(key, check.encode(), "sha256").hex()
        if not hmac.compare_digest(signature, expected) or not -60 <= time.time() - int(fields["auth_date"]) <= 900:
            raise ValueError
        uid = json.loads(fields["user"])["id"]
        if type(uid) is not int or not 0 < uid < 2**63:
            raise ValueError
        return uid
    except (ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(401, "Открой приложение заново из Telegram.")


def session_user(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    return sessions.get(header[7:]) if header.startswith("Bearer ") else None


def require_owner(request: Request, uid: str | None):
    if uid and uid.startswith("usr_") and session_user(request) != uid:
        raise HTTPException(403, "Войди в свой аккаунт.")


def issue(conn, uid):
    row = conn.execute("SELECT id, name, email, role FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        raise HTTPException(401, "Требуется вход.")
    token = "dl_" + secrets.token_hex(16)
    sessions[token] = uid
    return {"status": "ok", "user": dict(row), "token": token}


@router.post("/register")
def register(payload: Registration, request: Request):
    email = payload.email.strip().lower()
    name = payload.name.strip()
    if len(name) < 2 or email.count("@") != 1 or not all(email.split("@")) or len(payload.password) < 4:
        raise HTTPException(422, "Проверь имя, почту и пароль.")
    uid = "usr_" + secrets.token_hex(16)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", payload.password.encode(), salt, 10000)
    stored = ":".join(base64.b64encode(x).decode() for x in (salt, digest))
    with request.app.state.db._connect() as conn:
        try:
            conn.execute("""INSERT INTO users(id,name,email,password_hash,role,created_at)
                            VALUES (?,?,?,?,'user',datetime('now'))""", (uid, name, email, stored))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Эта почта уже зарегистрирована. Выбери «Войти».")
        return issue(conn, uid)


@router.post("/login")
def login(payload: Login, request: Request):
    with request.app.state.db._connect() as conn:
        row = conn.execute("SELECT id,password_hash FROM users WHERE email=?",
                           (payload.email.strip().lower(),)).fetchone()
        if row and row["password_hash"] != "!":
            salt, expected = map(base64.b64decode, row["password_hash"].split(":"))
            digest = hashlib.pbkdf2_hmac("sha256", payload.password.encode(), salt, 10000)
            if hmac.compare_digest(digest, expected):
                return issue(conn, row["id"])
    raise HTTPException(401, "Неверная почта или пароль.")


@router.get("/me")
def me(request: Request):
    with request.app.state.db._connect() as conn:
        row = conn.execute("SELECT id,name,email,role FROM users WHERE id=?", (session_user(request),)).fetchone()
        if not row:
            raise HTTPException(401, "Требуется вход.")
        return {"status": "ok", "user": dict(row)}


@router.post("/telegram")
def telegram(payload: Launch, request: Request):
    tg = telegram_id(payload.init_data)
    role = payload.role
    with request.app.state.db._connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if role == "user":
            linked = conn.execute("""
                SELECT u.id FROM telegram_links l JOIN users u ON u.id=l.user_id
                WHERE l.telegram_id=? AND u.role='user' AND u.id != 'usr_user'
            """, (tg,)).fetchone()
            if linked:
                return issue(conn, linked["id"])
        uid = "usr_" + (secrets.token_hex(16) if role == "user" else role)
        name = {"user": "Друг животных", "admin": "Администратор платформы",
                "shelter": "Приют «Доброе сердце»"}[role]
        conn.execute("""
            INSERT INTO users(id,name,email,password_hash,role,created_at)
            VALUES (?,?,?,'!',?,datetime('now')) ON CONFLICT(id) DO NOTHING
        """, (uid, name, uid + "@telegram.invalid", role))
        if role == "user":
            conn.execute("""
                INSERT INTO telegram_links(telegram_id,user_id) VALUES (?,?)
                ON CONFLICT(telegram_id) DO UPDATE SET user_id=excluded.user_id
            """, (tg, uid))
        return issue(conn, uid)
