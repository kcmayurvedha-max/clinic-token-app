"""Database layer for the Medical Center Token System.

Supports both local SQLite (WAL mode, BEGIN IMMEDIATE) and cloud PostgreSQL
(when DATABASE_URL is set). Enforces 1..25 daily tokens atomically with
schema CHECK/UNIQUE constraints and per-date transaction locking.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MAX_TOKENS_PER_DAY = 25
IST = timezone(timedelta(hours=5, minutes=30))

DATA_DIR = Path(os.environ.get("CLINIC_DATA_DIR", Path(__file__).parent / "data"))
DB_PATH = Path(os.environ.get("CLINIC_DB_PATH", DATA_DIR / "clinic_tokens.db"))


def _database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


class _DBWrapper:
    """Thin adapter unifying sqlite3 and psycopg2 connections."""

    def __init__(self, raw_conn: Any, is_pg: bool):
        self.raw = raw_conn
        self.is_pg = is_pg

    def _sql(self, query: str) -> str:
        return query.replace("?", "%s") if self.is_pg else query

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        q = self._sql(query)
        if self.is_pg:
            cur = self.raw.cursor()
            cur.execute(q, params)
            return cur
        return self.raw.execute(q, params)

    def begin_immediate(self) -> None:
        if self.is_pg:
            # Transaction already starts automatically on first statement in psycopg2
            self.execute("LOCK TABLE tokens IN SHARE ROW EXCLUSIVE MODE")
        else:
            self.raw.execute("BEGIN IMMEDIATE;")

    def commit(self) -> None:
        self.raw.commit()

    def rollback(self) -> None:
        self.raw.rollback()

    def close(self) -> None:
        self.raw.close()


def now_ist() -> datetime:
    """Return current time in Asia/Kolkata (IST, UTC+05:30)."""
    return datetime.now(IST)


def today_str() -> str:
    return now_ist().strftime("%Y-%m-%d")


def tomorrow_str() -> str:
    return (now_ist() + timedelta(days=1)).strftime("%Y-%m-%d")


def normalize_phone(raw: str) -> str:
    """Normalize phone number to digits (stripping +91/0 prefix on Indian numbers)."""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def hash_password(password: str, salt: str | None = None) -> str:
    """Return 'salt$pbkdf2_hex' password hash."""
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against 'salt$pbkdf2_hex'."""
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    actual = hash_password(password, salt)
    return hmac.compare_digest(actual, f"{salt}${expected_hex}")


def generate_verify_code() -> str:
    """Generate a short unambiguous 4-char verification code (excludes 0/O, 1/I/L)."""
    alphabet = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
    return "".join(secrets.choice(alphabet) for _ in range(4))


def get_conn() -> _DBWrapper:
    url = _database_url()
    if url:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        conn = psycopg2.connect(url, cursor_factory=RealDictCursor)
        return _DBWrapper(conn, is_pg=True)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return _DBWrapper(conn, is_pg=False)


def init_db() -> None:
    """Create tables, indexes, and default clinic/admin settings if missing."""
    conn = get_conn()
    try:
        id_col = "SERIAL PRIMARY KEY" if conn.is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        statements = [
            f"""
            CREATE TABLE IF NOT EXISTS tokens (
                id {id_col},
                booking_date TEXT NOT NULL,
                token_number INTEGER NOT NULL CHECK (token_number >= 1 AND token_number <= {MAX_TOKENS_PER_DAY}),
                patient_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                verify_code TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'web' CHECK (source IN ('web', 'walkin')),
                status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'serving', 'completed', 'no_show')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE (booking_date, token_number)
            )
            """,
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_tokens_unique_phone_per_day
                ON tokens (booking_date, phone)
                WHERE status != 'no_show'
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_tokens_date_status
                ON tokens (booking_date, status, token_number)
            """,
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS admin_users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
        ]
        for stmt in statements:
            conn.execute(stmt)

        defaults = {
            "clinic_name": "Family Medical Center",
            "clinic_name_ml": "ഫാമിലി മെഡിക്കൽ സെന്റർ",
            "clinic_hours": "9:00 AM – 1:00 PM & 4:00 PM – 8:00 PM",
            "clinic_phone": "",
            "daily_limit": str(MAX_TOKENS_PER_DAY),
            "allow_tomorrow": "1",
            "booking_paused": "0",
            "pause_reason": "",
            "session_secret": secrets.token_hex(32),
        }
        for k, v in defaults.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO NOTHING",
                (k, v),
            )

        admin_user = os.environ.get("CLINIC_ADMIN_USER", "admin")
        admin_pass = os.environ.get("CLINIC_ADMIN_PASS", "clinic2026")
        row = conn.execute("SELECT COUNT(*) AS cnt FROM admin_users").fetchone()
        existing = int(row["cnt"])
        if existing == 0:
            conn.execute(
                "INSERT INTO admin_users (username, password_hash, updated_at) VALUES (?, ?, ?)",
                (admin_user, hash_password(admin_pass), now_ist().isoformat()),
            )
        if conn.is_pg:
            conn.commit()
    finally:
        conn.close()


def get_settings(conn: _DBWrapper | None = None) -> dict[str, str]:
    owns_conn = conn is None
    if conn is None:
        conn = get_conn()
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}
    finally:
        if owns_conn:
            conn.close()


def get_public_status(target_date: str | None = None) -> dict[str, Any]:
    """Return availability and live 'now serving' status for today and tomorrow."""
    t_today = today_str()
    t_tomorrow = tomorrow_str()
    conn = get_conn()
    try:
        settings = get_settings(conn)
        limit = min(MAX_TOKENS_PER_DAY, max(1, int(settings.get("daily_limit", MAX_TOKENS_PER_DAY))))
        allow_tomorrow = settings.get("allow_tomorrow", "1") == "1"
        booking_paused = settings.get("booking_paused", "0") == "1"

        def date_summary(d: str) -> dict[str, Any]:
            row = conn.execute(
                """
                SELECT
                    COALESCE(MAX(token_number), 0) AS issued_count,
                    SUM(CASE WHEN status = 'waiting' THEN 1 ELSE 0 END) AS waiting_count,
                    SUM(CASE WHEN status = 'serving' THEN 1 ELSE 0 END) AS serving_count,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_count
                FROM tokens
                WHERE booking_date = ?
                """,
                (d,),
            ).fetchone()
            issued = int(row["issued_count"] or 0)
            serving_row = conn.execute(
                "SELECT token_number FROM tokens WHERE booking_date = ? AND status = 'serving' ORDER BY token_number DESC LIMIT 1",
                (d,),
            ).fetchone()
            last_done_row = conn.execute(
                "SELECT token_number FROM tokens WHERE booking_date = ? AND status = 'completed' ORDER BY token_number DESC LIMIT 1",
                (d,),
            ).fetchone()
            remaining = max(0, limit - issued)
            return {
                "date": d,
                "limit": limit,
                "issued": issued,
                "remaining": remaining,
                "is_full": issued >= limit,
                "now_serving": serving_row["token_number"] if serving_row else None,
                "last_completed": last_done_row["token_number"] if last_done_row else None,
                "waiting": int(row["waiting_count"] or 0),
                "completed": int(row["completed_count"] or 0),
            }

        dates = {"today": date_summary(t_today)}
        if allow_tomorrow:
            dates["tomorrow"] = date_summary(t_tomorrow)

        return {
            "server_time": now_ist().isoformat(),
            "today": t_today,
            "tomorrow": t_tomorrow,
            "clinic_name": settings.get("clinic_name", "Family Medical Center"),
            "clinic_name_ml": settings.get("clinic_name_ml", "ഫാമിലി മെഡിക്കൽ സെന്റർ"),
            "clinic_hours": settings.get("clinic_hours", ""),
            "clinic_phone": settings.get("clinic_phone", ""),
            "allow_tomorrow": allow_tomorrow,
            "booking_paused": booking_paused,
            "pause_reason": settings.get("pause_reason", ""),
            "dates": dates,
        }
    finally:
        conn.close()


class BookingError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.extra = extra or {}


def book_token(
    *,
    booking_date: str,
    patient_name: str,
    phone: str,
    notes: str = "",
    source: str = "web",
    allow_duplicate_phone: bool = False,
) -> dict[str, Any]:
    """Atomically issue the next token (1..25) for booking_date."""
    t_today = today_str()
    t_tomorrow = tomorrow_str()

    clean_name = " ".join(patient_name.strip().split())
    if len(clean_name) < 2 or len(clean_name) > 80:
        raise BookingError("INVALID_NAME", "Please enter a valid patient name (2-80 characters).")

    clean_phone = normalize_phone(phone)
    if len(clean_phone) < 8 or len(clean_phone) > 15:
        raise BookingError("INVALID_PHONE", "Please enter a valid 10-digit mobile number.")

    clean_notes = notes.strip()[:200]
    if source not in ("web", "walkin"):
        source = "web"

    if booking_date not in (t_today, t_tomorrow):
        raise BookingError("INVALID_DATE", "Tokens can only be booked for today or tomorrow.")

    conn = get_conn()
    try:
        conn.begin_immediate()
        settings = get_settings(conn)
        limit = min(MAX_TOKENS_PER_DAY, max(1, int(settings.get("daily_limit", MAX_TOKENS_PER_DAY))))

        if source == "web":
            if settings.get("booking_paused", "0") == "1":
                reason = settings.get("pause_reason") or "Token booking is temporarily paused by the clinic."
                raise BookingError("BOOKING_PAUSED", reason, status=409)
            if booking_date == t_tomorrow and settings.get("allow_tomorrow", "1") != "1":
                raise BookingError("TOMORROW_DISABLED", "Advance booking for tomorrow is currently turned off.", status=409)

        if not allow_duplicate_phone:
            existing = conn.execute(
                "SELECT * FROM tokens WHERE booking_date = ? AND phone = ? AND status != 'no_show' LIMIT 1",
                (booking_date, clean_phone),
            ).fetchone()
            if existing:
                raise BookingError(
                    "ALREADY_BOOKED",
                    "A token is already registered with this mobile number for the selected date.",
                    status=409,
                    extra={"token": dict(existing)},
                )

        max_row = conn.execute(
            "SELECT COALESCE(MAX(token_number), 0) AS max_num FROM tokens WHERE booking_date = ?",
            (booking_date,),
        ).fetchone()
        next_num = int(max_row["max_num"] or 0) + 1
        if next_num > limit:
            raise BookingError(
                "TOKENS_FULL",
                f"All {limit} tokens for {booking_date} are completed.",
                status=409,
            )

        now_iso = now_ist().isoformat()
        code = generate_verify_code()
        stored_phone = clean_phone
        if allow_duplicate_phone:
            dup = conn.execute(
                "SELECT 1 FROM tokens WHERE booking_date = ? AND phone = ? AND status != 'no_show'",
                (booking_date, stored_phone),
            ).fetchone()
            if dup:
                stored_phone = f"{clean_phone}#w{next_num}"

        insert_sql = """
            INSERT INTO tokens (
                booking_date, token_number, patient_name, phone, verify_code,
                notes, source, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'waiting', ?, ?)
        """
        if conn.is_pg:
            token_row = conn.execute(
                insert_sql + " RETURNING *",
                (booking_date, next_num, clean_name, stored_phone, code, clean_notes, source, now_iso, now_iso),
            ).fetchone()
        else:
            cur = conn.execute(
                insert_sql,
                (booking_date, next_num, clean_name, stored_phone, code, clean_notes, source, now_iso, now_iso),
            )
            token_row = conn.execute("SELECT * FROM tokens WHERE id = ?", (cur.lastrowid,)).fetchone()
        conn.commit()
        return dict(token_row)
    except BookingError:
        conn.rollback()
        raise
    except Exception as exc:
        conn.rollback()
        if "integrity" in exc.__class__.__name__.lower() or "unique" in str(exc).lower():
            raise BookingError("TOKENS_FULL", "Token quota reached or duplicate booking detected.", status=409) from exc
        raise
    finally:
        conn.close()


def lookup_tokens_by_phone(phone: str) -> list[dict[str, Any]]:
    clean_phone = normalize_phone(phone)
    if len(clean_phone) < 8:
        return []
    t_today = today_str()
    t_tomorrow = tomorrow_str()
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, booking_date, token_number, patient_name, phone, verify_code, status, created_at, completed_at
            FROM tokens
            WHERE booking_date IN (?, ?) AND (phone = ? OR phone LIKE ?)
            ORDER BY booking_date ASC, token_number ASC
            """,
            (t_today, t_tomorrow, clean_phone, f"{clean_phone}#%"),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def authenticate_admin(username: str, password: str) -> bool:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT password_hash FROM admin_users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
        if not row:
            return False
        return verify_password(password, row["password_hash"])
    finally:
        conn.close()


def update_admin_password(username: str, current_password: str, new_password: str) -> bool:
    if len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters.")
    conn = get_conn()
    try:
        conn.begin_immediate()
        row = conn.execute(
            "SELECT password_hash FROM admin_users WHERE username = ?",
            (username,),
        ).fetchone()
        if not row or not verify_password(current_password, row["password_hash"]):
            conn.rollback()
            return False
        conn.execute(
            "UPDATE admin_users SET password_hash = ?, updated_at = ? WHERE username = ?",
            (hash_password(new_password), now_ist().isoformat(), username),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def get_tokens_for_date(booking_date: str) -> dict[str, Any]:
    conn = get_conn()
    try:
        settings = get_settings(conn)
        limit = min(MAX_TOKENS_PER_DAY, max(1, int(settings.get("daily_limit", MAX_TOKENS_PER_DAY))))
        rows = conn.execute(
            "SELECT * FROM tokens WHERE booking_date = ? ORDER BY token_number ASC",
            (booking_date,),
        ).fetchall()
        tokens = [dict(r) for r in rows]
        counts = {"waiting": 0, "serving": 0, "completed": 0, "no_show": 0}
        max_num = 0
        for t in tokens:
            counts[t["status"]] = counts.get(t["status"], 0) + 1
            if t["token_number"] > max_num:
                max_num = t["token_number"]
        return {
            "date": booking_date,
            "limit": limit,
            "issued": max_num,
            "remaining": max(0, limit - max_num),
            "counts": counts,
            "tokens": tokens,
        }
    finally:
        conn.close()


def update_token_status(token_id: int, new_status: str) -> dict[str, Any] | None:
    if new_status not in ("waiting", "serving", "completed", "no_show"):
        raise ValueError("Invalid status")
    conn = get_conn()
    try:
        conn.begin_immediate()
        row = conn.execute("SELECT * FROM tokens WHERE id = ?", (token_id,)).fetchone()
        if not row:
            conn.rollback()
            return None
        now_iso = now_ist().isoformat()
        if new_status == "serving":
            conn.execute(
                """
                UPDATE tokens
                SET status = 'completed', completed_at = COALESCE(completed_at, ?), updated_at = ?
                WHERE booking_date = ? AND status = 'serving' AND id != ?
                """,
                (now_iso, now_iso, row["booking_date"], token_id),
            )
        completed_at = now_iso if new_status == "completed" else (row["completed_at"] if new_status == "serving" else None)
        conn.execute(
            "UPDATE tokens SET status = ?, updated_at = ?, completed_at = ? WHERE id = ?",
            (new_status, now_iso, completed_at, token_id),
        )
        updated = conn.execute("SELECT * FROM tokens WHERE id = ?", (token_id,)).fetchone()
        conn.commit()
        return dict(updated)
    finally:
        conn.close()


def update_settings(updates: dict[str, str]) -> dict[str, str]:
    allowed = {
        "clinic_name",
        "clinic_name_ml",
        "clinic_hours",
        "clinic_phone",
        "daily_limit",
        "allow_tomorrow",
        "booking_paused",
        "pause_reason",
    }
    conn = get_conn()
    try:
        conn.begin_immediate()
        for k, v in updates.items():
            if k not in allowed:
                continue
            val = str(v).strip()
            if k == "daily_limit":
                num = max(1, min(MAX_TOKENS_PER_DAY, int(val)))
                val = str(num)
            elif k in ("allow_tomorrow", "booking_paused"):
                val = "1" if val in ("1", "true", "True", "yes") else "0"
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, val[:200]),
            )
        conn.commit()
        return get_settings(conn)
    finally:
        conn.close()
