"""Fast, dependency-free HTTP server for the Medical Center Token Web App."""

from __future__ import annotations

import base64
import csv
import hmac
import hashlib
import io
import json
import mimetypes
import os
import re
import threading
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import db

STATIC_DIR = Path(__file__).parent / "static"
SESSION_COOKIE_NAME = "clinic_admin_session"
SESSION_TTL_SECONDS = 12 * 60 * 60  # 12 hours

# Simple thread-safe in-memory rate limiter for login & booking endpoints
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, list[float]] = {}


def check_rate_limit(key: str, max_hits: int, window_seconds: int) -> bool:
    now = time.monotonic()
    with _RATE_LOCK:
        hits = [t for t in _RATE_BUCKETS.get(key, []) if now - t < window_seconds]
        if len(hits) >= max_hits:
            _RATE_BUCKETS[key] = hits
            return False
        hits.append(now)
        _RATE_BUCKETS[key] = hits
        return True


def _get_session_secret() -> bytes:
    settings = db.get_settings()
    secret = settings.get("session_secret", "")
    return secret.encode("utf-8")


def sign_session(username: str) -> str:
    exp = int(time.time()) + SESSION_TTL_SECONDS
    payload = f"{username}|{exp}".encode("utf-8")
    b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session(token: str) -> str | None:
    try:
        b64, sig = token.split(".", 1)
    except ValueError:
        return None
    expected_sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    padded = b64 + "=" * (-len(b64) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        username, exp_str = raw.rsplit("|", 1)
        if int(exp_str) < int(time.time()):
            return None
        return username
    except Exception:
        return None


class ClinicHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Concise request logging
        print(f"[{db.now_ist().strftime('%H:%M:%S')}] {self.client_address[0]} - {format % args}")

    def _client_ip(self) -> str:
        fwd = self.headers.get("X-Forwarded-For")
        if fwd:
            return fwd.split(",")[0].strip()
        return self.client_address[0]

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 64 * 1024:
            raise ValueError("Invalid request body size")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object")
        return data

    def _send_json(self, status: int, payload: Any, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, cache_control: str = "no-cache") -> None:
        if not path.is_file():
            self._send_json(404, {"error": "Not found"})
            return
        data = path.read_bytes()
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix == ".svg":
            ctype = "image/svg+xml"
        elif path.suffix == ".webmanifest" or path.name == "manifest.json":
            ctype = "application/manifest+json; charset=utf-8"
        elif ctype and ctype.startswith("text/"):
            ctype = f"{ctype}; charset=utf-8"
        elif ctype == "application/javascript":
            ctype = "application/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _current_admin(self) -> str | None:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return None
        jar = cookies.SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            return None
        morsel = jar.get(SESSION_COOKIE_NAME)
        if not morsel:
            return None
        return verify_session(morsel.value)

    def _require_admin(self) -> str | None:
        admin = self._current_admin()
        if not admin:
            self._send_json(401, {"error": "Authentication required", "code": "UNAUTHORIZED"})
            return None
        return admin

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._send_file(STATIC_DIR / "index.html", cache_control="no-cache")
            return
        if path == "/admin" or path == "/admin.html":
            self._send_file(STATIC_DIR / "admin.html", cache_control="no-cache")
            return
        if path in ("/styles.css", "/app.js", "/admin.js", "/manifest.json", "/sw.js", "/icon.svg"):
            cache = "public, max-age=3600" if path == "/icon.svg" else "no-cache"
            self._send_file(STATIC_DIR / path.lstrip("/"), cache_control=cache)
            return

        if path == "/api/health":
            self._send_json(200, {"ok": True, "time": db.now_ist().isoformat()})
            return

        if path == "/api/status":
            self._send_json(200, db.get_public_status())
            return

        if path == "/api/tokens/lookup":
            phone = (qs.get("phone") or [""])[0]
            tokens = db.lookup_tokens_by_phone(phone)
            self._send_json(200, {"tokens": tokens})
            return

        if path == "/api/admin/me":
            admin = self._current_admin()
            if not admin:
                self._send_json(401, {"authenticated": False})
                return
            self._send_json(200, {"authenticated": True, "username": admin})
            return

        if path == "/api/admin/tokens":
            if not self._require_admin():
                return
            target_date = (qs.get("date") or [db.today_str()])[0]
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", target_date):
                self._send_json(400, {"error": "Invalid date format"})
                return
            self._send_json(200, db.get_tokens_for_date(target_date))
            return

        if path == "/api/admin/settings":
            if not self._require_admin():
                return
            s = db.get_settings()
            s.pop("session_secret", None)
            self._send_json(200, s)
            return

        if path == "/api/admin/export":
            if not self._require_admin():
                return
            target_date = (qs.get("date") or [db.today_str()])[0]
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", target_date):
                self._send_json(400, {"error": "Invalid date format"})
                return
            data = db.get_tokens_for_date(target_date)
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["Date", "Token #", "Patient Name", "Phone", "Verify Code", "Source", "Status", "Notes", "Booked At", "Completed At"])
            for t in data["tokens"]:
                writer.writerow([
                    t["booking_date"],
                    t["token_number"],
                    t["patient_name"],
                    t["phone"],
                    t["verify_code"],
                    t["source"],
                    t["status"],
                    t["notes"],
                    t["created_at"],
                    t["completed_at"] or "",
                ])
            csv_bytes = buf.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="clinic-tokens-{target_date}.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json() if int(self.headers.get("Content-Length", "0") or "0") > 0 else {}
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/tokens":
            ip = self._client_ip()
            if not check_rate_limit(f"book:{ip}", max_hits=15, window_seconds=60):
                self._send_json(429, {"error": "Too many requests. Please wait a moment.", "code": "RATE_LIMITED"})
                return
            try:
                token = db.book_token(
                    booking_date=str(body.get("booking_date", db.today_str())),
                    patient_name=str(body.get("patient_name", "")),
                    phone=str(body.get("phone", "")),
                    notes=str(body.get("notes", "")),
                    source="web",
                    allow_duplicate_phone=False,
                )
                self._send_json(201, {"token": token, "status": db.get_public_status()})
            except db.BookingError as err:
                payload: dict[str, Any] = {"error": err.message, "code": err.code}
                payload.update(err.extra)
                self._send_json(err.status, payload)
            return

        if path == "/api/admin/login":
            ip = self._client_ip()
            if not check_rate_limit(f"login:{ip}", max_hits=10, window_seconds=300):
                self._send_json(429, {"error": "Too many login attempts. Try again in 5 minutes."})
                return
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            if not db.authenticate_admin(username, password):
                self._send_json(401, {"error": "Invalid username or password."})
                return
            session_val = sign_session(username)
            cookie_header = f"{SESSION_COOKIE_NAME}={session_val}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_TTL_SECONDS}"
            self._send_json(200, {"ok": True, "username": username}, extra_headers={"Set-Cookie": cookie_header})
            return

        if path == "/api/admin/logout":
            cookie_header = f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
            self._send_json(200, {"ok": True}, extra_headers={"Set-Cookie": cookie_header})
            return

        if path == "/api/admin/tokens":
            if not self._require_admin():
                return
            try:
                token = db.book_token(
                    booking_date=str(body.get("booking_date", db.today_str())),
                    patient_name=str(body.get("patient_name", "")),
                    phone=str(body.get("phone", "")),
                    notes=str(body.get("notes", "")),
                    source="walkin",
                    allow_duplicate_phone=bool(body.get("allow_duplicate_phone", True)),
                )
                self._send_json(201, {"token": token})
            except db.BookingError as err:
                self._send_json(err.status, {"error": err.message, "code": err.code})
            return

        if path == "/api/admin/settings":
            if not self._require_admin():
                return
            try:
                updated = db.update_settings({str(k): str(v) for k, v in body.items()})
                updated.pop("session_secret", None)
                self._send_json(200, updated)
            except (ValueError, TypeError) as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/admin/password":
            admin = self._require_admin()
            if not admin:
                return
            current_pw = str(body.get("current_password", ""))
            new_pw = str(body.get("new_password", ""))
            try:
                ok = db.update_admin_password(admin, current_pw, new_pw)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            if not ok:
                self._send_json(400, {"error": "Current password is incorrect."})
                return
            self._send_json(200, {"ok": True})
            return

        self._send_json(404, {"error": "Not found"})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        m = re.fullmatch(r"/api/admin/tokens/(\d+)", parsed.path)
        if not m:
            self._send_json(404, {"error": "Not found"})
            return
        if not self._require_admin():
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        token_id = int(m.group(1))
        new_status = str(body.get("status", ""))
        try:
            updated = db.update_token_status(token_id, new_status)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        if not updated:
            self._send_json(404, {"error": "Token not found"})
            return
        self._send_json(200, {"token": updated})


def run_server(host: str | None = None, port: int | None = None) -> None:
    db.init_db()
    bind_host = host or os.environ.get("HOST", "0.0.0.0")
    bind_port = port or int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((bind_host, bind_port), ClinicHandler)
    print(f"Clinic Token Web App running at http://{bind_host}:{bind_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    run_server()
