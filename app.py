import os 
import time
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader
import io
from functools import wraps
from flask import Flask, jsonify, render_template, request, send_file, session
from werkzeug.utils import secure_filename

from backend.config import Config
from backend.pdf_verifier import verify_pdf_content
from backend.store import DataStore
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
app = Flask(__name__, static_folder="static", template_folder="templates")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
app.config["SECRET_KEY"] = Config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = Config.MAX_UPLOAD_MB * 1024 * 1024

store = DataStore()


def _current_user() -> dict | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer ") and store.firebase_enabled:
        token = auth_header.split(" ", 1)[1].strip()
        try:
            decoded = store.verify_firebase_token(token)
            portal = request.headers.get("X-Portal", "student")
            return store.get_or_sync_firebase_user(decoded, portal=portal)
        except Exception:
            return None

    uid = session.get("uid")
    if not uid:
        return None
    user = store.get_user(uid)
    if not user or user.get("status") == "suspended":
        session.clear()
        return None
    return user


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _current_user()
        if not user:
            return jsonify({"error": "Authentication required."}), 401
        return fn(user, *args, **kwargs)

    return wrapper


def require_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _current_user()
        if not user:
            return jsonify({"error": "Authentication required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Forbidden: Host/Admin access required."}), 403
        return fn(user, *args, **kwargs)

    return wrapper


# ----------------------------------------------------------------------
# Page Routes
# ----------------------------------------------------------------------
@app.get("/")
def index_page():
    return render_template("index.html")


@app.get("/student")
def student_page():
    return render_template("student.html")


@app.get("/admin")
def admin_page():
    return render_template("admin.html")


# ----------------------------------------------------------------------
# System & Auth API
# ----------------------------------------------------------------------
@app.get("/api/config/status")
def config_status():
    return jsonify(
        {
            "firebase_enabled": store.firebase_enabled,
            "mode": "firebase" if store.firebase_enabled else "demo",
            "init_error": store.init_error,
        }
    )


@app.post("/api/auth/register")
def api_register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    semester = (data.get("semester") or "Semester 1").strip()
    department = (data.get("department") or "Computer Science").strip()
    followed = data.get("followed_subjects") or ["Data Structures"]
    id_token = data.get("id_token")

    if not name or not email:
        return jsonify({"error": "Full name and email are required."}), 400

    try:
        firebase_uid = None
        if id_token and store.firebase_enabled:
            decoded = store.verify_firebase_token(id_token)
            firebase_uid = decoded["uid"]
            email = decoded.get("email") or email

        user = store.register_student(
            name=name,
            email=email,
            password=password,
            semester=semester,
            department=department,
            followed_subjects=followed,
            firebase_uid=firebase_uid,
        )
        session["uid"] = user["uid"]
        session["role"] = "student"
        return jsonify({"user": user}), 201
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    portal = data.get("portal", "student")
    if portal not in {"student", "admin"}:
        return jsonify({"error": "Invalid login portal."}), 400

    id_token = data.get("id_token")
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""

    try:
        if id_token and store.firebase_enabled:
            decoded = store.verify_firebase_token(id_token)
            user = store.get_or_sync_firebase_user(decoded, portal=portal)
        else:
            if not email or not password:
                return jsonify({"error": "Email and password are required."}), 400
            user = store.authenticate_demo_user(email=email, password=password, portal=portal)

        session["uid"] = user["uid"]
        session["role"] = user["role"]
        return jsonify({"user": user})
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 401


@app.post("/api/auth/logout")
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/auth/me")
def api_me():
    user = _current_user()
    if not user:
        return jsonify({"user": None}), 401
    return jsonify({"user": user})


# ----------------------------------------------------------------------
# Student & Notes API
# ----------------------------------------------------------------------
@app.get("/api/student/dashboard")
@require_auth
def api_student_dashboard(user):
    return jsonify(store.get_student_dashboard(user))


@app.get("/api/notes")
@require_auth
def api_list_notes(user):
    q = request.args.get("q", "")
    subject = request.args.get("subject", "")
    semester = request.args.get("semester", "")
    unit = request.args.get("unit", "")
    mine = request.args.get("mine", "false").lower() == "true"
    saved_only = request.args.get("saved", "false").lower() == "true"

    notes = store.list_notes(
        uid=user["uid"],
        q=q,
        subject=subject,
        semester=semester,
        unit=unit,
        uploader_uid=user["uid"] if mine else "",
    )
    if saved_only:
        notes = [n for n in notes if n.get("saved")]
    return jsonify({"notes": notes})


@app.post("/api/notes/upload")
@require_auth
def api_upload_note(user):
    if "file" not in request.files:
        return jsonify({"error": "Please attach a PDF file."}), 400

    file = request.files["file"]
    filename = secure_filename(file.filename or "")
    if not filename or not filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files (.pdf) are allowed."}), 400

    title = (request.form.get("title") or "").strip()
    subject = (request.form.get("subject") or "").strip()
    semester = (request.form.get("semester") or "").strip()
    unit_raw = (request.form.get("unit") or "").strip()
    description = (request.form.get("description") or "").strip()

    if not title or not subject or not semester or not unit_raw:
        return jsonify({"error": "Title, subject, semester, and unit are required."}), 400

    try:
        unit = int(unit_raw)
        if unit < 1 or unit > 10:
            raise ValueError()
    except ValueError:
        return jsonify({"error": "Unit number must be between 1 and 10."}), 400

    file_bytes = file.read()
    if not file_bytes:
        return jsonify({"error": "Uploaded file is empty."}), 400

    verification = verify_pdf_content(
        file_bytes=file_bytes,
        filename=file.filename or filename,
        title=title,
        subject=subject,
        semester=semester,
        unit=unit,
    )

    if verification["status"] == "rejected":
        return jsonify(
            {
                "error": "Invalid PDF file.",
                "verification": verification,
            }
        ), 400

    note = store.create_note(
        uploader=user,
        title=title,
        subject=subject,
        semester=semester,
        unit=unit,
        description=description,
        filename=file.filename or filename,
        file_bytes=file_bytes,
        verification=verification,
    )
    return jsonify({"note": note, "verification": verification}), 201


@app.post("/api/notes/<note_id>/summarize")
@require_auth
def api_summarize_note(user, note_id):
    if not client:
        return jsonify({"error": "Gemini API key is not configured."}), 500

    note = store.get_note_raw(note_id)
    if not note:
        return jsonify({"error": "Note not found."}), 404

    is_owner = note.get("uploader_uid") == user["uid"]
    is_admin = user.get("role") == "admin"

    if note.get("status") != "published" and not (is_owner or is_admin):
        return jsonify({"error": "You do not have permission to view this note."}), 403

    try:
        pdf_bytes = store.get_note_pdf_bytes(note)
        reader = PdfReader(io.BytesIO(pdf_bytes))

        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        if not pdf_text.strip():
            return jsonify({"error": "No readable text found in this PDF."}), 400

        prompt = (
            "Summarize these study notes in simple language. "
            "Use clear headings and important bullet points. "
            "Preserve important facts.\n\n"
            + pdf_text[:40000]
        )

        start_time = time.time()

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        elapsed_time = time.time() - start_time
        app.logger.info(
            f"Gemini response time: {elapsed_time:.2f} seconds"
        )

        if not response.text:
            return jsonify({"error": "The AI returned an empty summary."}), 500

        return jsonify({"summary": response.text})

    except Exception:
        app.logger.exception("PDF summarization failed")
        return jsonify({"error": "Could not summarize this PDF. Please try again."}), 500



@app.get("/api/notes/<note_id>/file")
@require_auth
def api_get_note_file(user, note_id):
    note = store.get_note_raw(note_id)
    if not note:
        return jsonify({"error": "Note not found."}), 404

    is_owner = note.get("uploader_uid") == user["uid"]
    is_admin = user.get("role") == "admin"
    if note.get("status") != "published" and not (is_owner or is_admin):
        return jsonify({"error": "You do not have permission to view this note."}), 403

    try:
        pdf_bytes = store.get_note_pdf_bytes(note)
    except FileNotFoundError:
        return jsonify({"error": "PDF file is missing from storage."}), 404

    as_download = request.args.get("download", "0") == "1"
    if as_download:
        store.increment_download(note_id)

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=as_download,
        download_name=note.get("filename") or f"{note_id}.pdf",
    )


@app.post("/api/notes/<note_id>/rate")
@require_auth
def api_rate_note(user, note_id):
    data = request.get_json(silent=True) or {}
    try:
        rating = int(data.get("rating", 0))
        updated = store.rate_note(note_id, user["uid"], rating)
        return jsonify({"note": updated})
    except KeyError:
        return jsonify({"error": "Note not found."}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/notes/<note_id>/save")
@require_auth
def api_toggle_save(user, note_id):
    try:
        saved = store.toggle_saved_note(user["uid"], note_id)
        return jsonify({"saved": saved})
    except KeyError:
        return jsonify({"error": "Note not found."}), 404


@app.post("/api/notes/<note_id>/report")
@require_auth
def api_report_note(user, note_id):
    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "").strip()
    if len(reason) < 5:
        return jsonify({"error": "Please provide a brief reason (at least 5 characters)."}), 400
    try:
        report = store.create_report(note_id, user, reason)
        return jsonify({"report": report}), 201
    except KeyError:
        return jsonify({"error": "Note not found."}), 404


@app.delete("/api/notes/<note_id>")
@require_auth
def api_delete_own_note(user, note_id):
    try:
        store.delete_own_note(note_id, user["uid"])
        return jsonify({"ok": True})
    except KeyError:
        return jsonify({"error": "Note not found."}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403


# ----------------------------------------------------------------------
# Host / Admin API (Strictly protected by @require_admin)
# ----------------------------------------------------------------------
@app.get("/api/admin/overview")
@require_admin
def api_admin_overview(user):
    return jsonify(store.get_admin_overview())


@app.post("/api/admin/notes/<note_id>/moderate")
@require_admin
def api_admin_moderate_note(user, note_id):
    data = request.get_json(silent=True) or {}
    action = data.get("action", "")
    admin_note = (data.get("admin_note") or "").strip()
    try:
        result = store.moderate_note(note_id, action, admin_note)
        return jsonify({"result": result})
    except KeyError:
        return jsonify({"error": "Note not found."}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/admin/reports/<report_id>/resolve")
@require_admin
def api_admin_resolve_report(user, report_id):
    data = request.get_json(silent=True) or {}
    action = data.get("action", "")
    try:
        result = store.resolve_report(report_id, action)
        return jsonify({"report": result})
    except KeyError:
        return jsonify({"error": "Report not found."}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/admin/users/<uid>/status")
@require_admin
def api_admin_user_status(user, uid):
    data = request.get_json(silent=True) or {}
    status = data.get("status", "")
    try:
        updated = store.set_user_status(uid, status)
        return jsonify({"user": updated})
    except KeyError:
        return jsonify({"error": "User not found."}), 404
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
