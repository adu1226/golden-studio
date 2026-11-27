import json
import mimetypes
import os
import re
import threading
import urllib.parse
import sqlite3
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "bookings.json"
DB_FILE = ROOT / "bookings.db"
PORT = int(os.environ.get("PORT", "3000"))
WHATSAPP_NUMBER = re.sub(r"\D", "", os.environ.get("WHATSAPP_NUMBER", "917350745098"))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

DB_LOCK = threading.Lock()


def get_db():
    connection = sqlite3.connect(DB_FILE, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                event TEXT NOT NULL,
                date TEXT NOT NULL,
                message TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'waiting',
                package TEXT DEFAULT 'Essential',
                payment_status TEXT DEFAULT 'pending'
            )
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(bookings)").fetchall()}
        if "package" not in columns:
            db.execute("ALTER TABLE bookings ADD COLUMN package TEXT DEFAULT 'Essential'")
        if "payment_status" not in columns:
            db.execute("ALTER TABLE bookings ADD COLUMN payment_status TEXT DEFAULT 'pending'")


def read_bookings():
    with get_db() as db:
        rows = db.execute("SELECT id, name, email, phone, address, event, date, message, created_at AS createdAt, status, package, payment_status AS paymentStatus FROM bookings ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]


init_db()


class StudioHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def is_admin(self):
        return self.headers.get("X-Admin-Password") == ADMIN_PASSWORD

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/health":
            self.send_json(200, {
                "ok": True,
                "service": "Aditya Studio",
                "time": datetime.now(timezone.utc).isoformat()
            })
            return
        if path == "/api/bookings":
            if not self.is_admin():
                self.send_json(401, {"ok": False, "message": "Admin authentication required."})
                return
            bookings = read_bookings()
            totals = {
                "total": len(bookings),
                "waiting": sum(b["status"] == "waiting" for b in bookings),
                "completed": sum(b["status"] == "completed" for b in bookings),
                "cancelled": sum(b["status"] == "cancelled" for b in bookings)
            }
            self.send_json(200, {"ok": True, "totals": totals, "bookings": bookings})
            return

        if path == "/":
            path = "/goldi.html"
        relative = urllib.parse.unquote(path).lstrip("/")
        file_path = (ROOT / relative).resolve()
        if ROOT != file_path and ROOT not in file_path.parents:
            self.send_json(403, {"ok": False, "message": "Forbidden"})
            return
        if not file_path.is_file():
            self.send_error(404, "Page not found")
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_HEAD(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/":
            path = "/goldi.html"
        relative = urllib.parse.unquote(path).lstrip("/")
        file_path = (ROOT / relative).resolve()
        if not file_path.is_file():
            self.send_error(404)
            return
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(file_path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/bookings":
            self.send_json(404, {"ok": False, "message": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 100_000:
                self.send_json(400, {"ok": False, "message": "Request too large"})
                return
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"ok": False, "message": "Invalid JSON"})
            return

        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip()
        phone = str(data.get("phone", "")).strip()
        address = str(data.get("address", "")).strip()
        event = str(data.get("event", "")).strip()
        date = str(data.get("date", "")).strip()
        package = str(data.get("package", "Essential")).strip()
        payment_status = str(data.get("paymentStatus", "pending")).strip().lower()
        if package not in {"Essential", "Signature", "Heirloom"}:
            package = "Essential"
        if payment_status not in {"pending", "paid", "failed"}:
            payment_status = "pending"

        if len(name) < 2:
            self.send_json(400, {"ok": False, "message": "Please enter your name."}); return
        if not re.match(r"^\S+@\S+\.\S+$", email):
            self.send_json(400, {"ok": False, "message": "Please enter a valid email."}); return
        if not re.match(r"^\+?[0-9\s-]{7,15}$", phone):
            self.send_json(400, {"ok": False, "message": "Please enter a valid phone number."}); return
        if len(address) < 5:
            self.send_json(400, {"ok": False, "message": "Please enter your address."}); return
        if not event or event == "Select Event":
            self.send_json(400, {"ok": False, "message": "Please select an event."}); return
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            self.send_json(400, {"ok": False, "message": "Please select a date."}); return
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            self.send_json(400, {"ok": False, "message": "Please select a valid date."}); return
        shoot_date = datetime.strptime(date, "%Y-%m-%d").date()
        if shoot_date < datetime.now().date():
            self.send_json(400, {"ok": False, "message": "Shoot date cannot be in the past."}); return

        booking_id = f"BK-{int(datetime.now().timestamp() * 1000)}-{os.urandom(3).hex().upper()}"
        booking = {
            "id": booking_id,
            "name": name,
            "email": email,
            "phone": phone,
            "address": address,
            "event": event,
            "date": date,
            "message": str(data.get("message", "")).strip(),
            "package": package,
            "paymentStatus": payment_status,
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "status": "waiting"
        }

        try:
            with DB_LOCK:
                with get_db() as db:
                    db.execute("INSERT INTO bookings (id, name, email, phone, address, event, date, message, created_at, status, package, payment_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                        booking_id, name, email, phone, address, event, date, str(data.get("message", "")).strip(), datetime.now(timezone.utc).isoformat(), "waiting", package, payment_status
                    ))
        except sqlite3.Error:
            self.send_json(500, {"ok": False, "message": "Database could not save the booking. Please try again."})
            return

        whatsapp_text = "\n".join([
            "📸 *New Photography Booking*",
            f"Booking ID: {booking_id}",
            f"Name: {name}",
            f"Phone: {phone}",
            f"Email: {email}",
            f"Address: {address}",
            f"Event: {event}",
            f"Shoot Date: {date}",
            f"Message: {booking['message'] or 'None'}",
            f"Package: {package}"
        ])
        whatsapp_url = f"https://wa.me/{WHATSAPP_NUMBER}?text={urllib.parse.quote_plus(whatsapp_text)}"

        self.send_json(201, {
            "ok": True,
            "message": "Booking received successfully!",
            "bookingId": booking_id,
            "whatsappUrl": whatsapp_url
        })

    def do_PUT(self):
        path = urllib.parse.urlparse(self.path).path
        if not path.startswith("/api/bookings/"):
            self.send_json(404, {"ok": False, "message": "Not found"})
            return
        if not self.is_admin():
            self.send_json(401, {"ok": False, "message": "Admin authentication required."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"ok": False, "message": "Invalid JSON"})
            return

        status = str(data.get("status", "")).strip().lower()
        if status not in {"waiting", "completed", "cancelled"}:
            self.send_json(400, {"ok": False, "message": "Invalid status."})
            return

        booking_id = urllib.parse.unquote(path.rsplit("/", 1)[-1])
        with DB_LOCK:
            with get_db() as db:
                result = db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))
        if result.rowcount == 0:
            self.send_json(404, {"ok": False, "message": "Booking not found."})
            return
        self.send_json(200, {"ok": True, "message": "Booking status updated.", "status": status})

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        if not path.startswith("/api/bookings/"):
            self.send_json(404, {"ok": False, "message": "Not found"})
            return
        if not self.is_admin():
            self.send_json(401, {"ok": False, "message": "Admin authentication required."})
            return
        booking_id = urllib.parse.unquote(path.rsplit("/", 1)[-1])
        with DB_LOCK:
            with get_db() as db:
                result = db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        if result.rowcount == 0:
            self.send_json(404, {"ok": False, "message": "Booking not found."})
            return
        self.send_json(200, {"ok": True, "message": "Booking deleted."})


if __name__ == "__main__":
    os.chdir(ROOT)
    server = ThreadingHTTPServer(("0.0.0.0", PORT), StudioHandler)
    print(f"Aditya Studio Python server running at http://localhost:{PORT}")
    print(f"Health check: http://localhost:{PORT}/api/health")
    server.serve_forever()
