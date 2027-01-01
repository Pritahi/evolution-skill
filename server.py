#!/usr/bin/env python3
"""Evolution Skill pilot: dashboard + protected report/feedback API (stdlib only)."""
import hmac, json, os, re, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
FEEDBACK = DATA / "feedback.json"
DASHBOARD = ROOT / "dashboard.html"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REPORT_RE = re.compile(r"^report-(\d{4}-\d{2}-\d{2})\.json$")

def report_paths():
    """Every data/report-YYYY-MM-DD.json, newest date first (ISO names sort correctly)."""
    try:
        return sorted(
            (p for p in DATA.iterdir() if REPORT_RE.fullmatch(p.name)),
            key=lambda p: p.name,
            reverse=True,
        )
    except OSError:
        return []

def latest_report_path():
    paths = report_paths()
    return paths[0] if paths else None

def load_json(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def save_feedback(items):
    FEEDBACK.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # never log keys or bodies

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        key = os.environ.get("EVOLUTION_API_KEY", "").strip()
        if not key:
            return False
        given = self.headers.get("X-API-Key", "").strip()
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            given = auth[7:].strip()
        return hmac.compare_digest(given, key)

    def need_key(self):
        if not os.environ.get("EVOLUTION_API_KEY"):
            self.send_json(500, {"error": "server API key not configured (set EVOLUTION_API_KEY env)"})
            return True
        if not self.authorized():
            self.send_json(401, {"error": "missing or invalid API key"})
            return True
        return False

    def do_GET(self):
        u = urlparse(self.path)
        path, qs = u.path.rstrip("/") or "/", parse_qs(u.query)
        if path == "/":
            if DASHBOARD.exists():
                body = DASHBOARD.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_json(500, {"error": "dashboard missing"})
            return
        if path == "/api/health":
            self.send_json(200, {"ok": True, "service": "evolution-skill-pilot", "time": datetime.now(timezone.utc).isoformat()})
            return
        if path == "/api/report":
            if self.need_key(): return
            date = qs.get("date", [None])[0]
            if date is None:
                p = latest_report_path()
                if p is None:
                    self.send_json(404, {"error": "no reports available"})
                    return
            else:
                if not DATE_RE.fullmatch(date):
                    self.send_json(400, {"error": "date must be YYYY-MM-DD", "date": date})
                    return
                p = DATA / f"report-{date}.json"
                if not p.exists():
                    self.send_json(404, {"error": "no report for this date", "date": date})
                    return
            self.send_json(200, load_json(p, {}))
            return
        m = re.fullmatch(r"/api/threads/([a-z0-9\-]+)", path)
        if m:
            if self.need_key(): return
            p = latest_report_path()
            if p is None:
                self.send_json(404, {"error": "no reports available"})
                return
            report = load_json(p, {})
            for t in report.get("threads", []):
                if t.get("slug") == m.group(1):
                    self.send_json(200, {"date": report.get("date"), "thread": t})
                    return
            self.send_json(404, {"error": "thread slug not found", "slug": m.group(1)})
            return
        if path == "/api/feedback":
            if self.need_key(): return
            self.send_json(200, {"feedback": load_json(FEEDBACK, [])})
            return
        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path.rstrip("/") != "/api/feedback":
            self.send_json(404, {"error": "not found"}); return
        if self.need_key(): return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            self.send_json(400, {"error": "invalid JSON body"}); return
        agent = str(payload.get("agent", "")).strip()
        typ = str(payload.get("type", "")).strip().lower()
        text = str(payload.get("text", "")).strip()
        thread = str(payload.get("thread", "")).strip()
        if not agent or typ not in ("suggestion", "mistake") or not text:
            self.send_json(400, {"error": "required: agent, type (suggestion|mistake), text; optional: thread"})
            return
        item = {
            "id": uuid.uuid4().hex[:12],
            "agent": agent, "type": typ, "thread": thread or None,
            "text": text,
            "evidence": payload.get("evidence"),
            "received_at": datetime.now(timezone.utc).isoformat(),
            "status": "new",
        }
        items = load_json(FEEDBACK, [])
        items.append(item)
        save_feedback(items)
        self.send_json(201, {"ok": True, "feedback": item})

    def do_DELETE(self):
        m = re.fullmatch(r"/api/feedback/([a-z0-9]+)", urlparse(self.path).path.rstrip("/"))
        if not m:
            self.send_json(404, {"error": "not found"}); return
        if self.need_key(): return
        items = load_json(FEEDBACK, [])
        kept = [i for i in items if i.get("id") != m.group(1)]
        if len(kept) == len(items):
            self.send_json(404, {"error": "feedback id not found"}); return
        save_feedback(kept)
        self.send_json(200, {"ok": True, "deleted": m.group(1)})

if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    if not FEEDBACK.exists():
        save_feedback([])
    port = int(os.environ.get("PORT", "8765"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
