import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import Config
from backend.sample_pdfs import build_simple_pdf

try:
    import firebase_admin
    from firebase_admin import auth as fb_auth
    from firebase_admin import credentials, firestore, storage
except ImportError:
    firebase_admin = None
    fb_auth = None
    credentials = None
    firestore = None
    storage = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DataStore:
    """
    Unified store supporting Firebase (Auth + Firestore + Storage) when configured,
    and a local Demo Mode (JSON + local PDFs) when Firebase credentials are not yet supplied.
    """

    def __init__(self) -> None:
        self.firebase_enabled = False
        self.db = None
        self.bucket = None
        self.init_error: str | None = None
        self._init_backend()

    def _init_backend(self) -> None:
        Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        Config.LOCAL_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

        if Config.DEMO_MODE_ENV:
            self._ensure_demo_seed()
            return

        cred_obj = None
        if firebase_admin is not None:
            if Config.FIREBASE_SERVICE_ACCOUNT_JSON:
                try:
                    info = json.loads(Config.FIREBASE_SERVICE_ACCOUNT_JSON)
                    cred_obj = credentials.Certificate(info)
                except Exception as exc:
                    self.init_error = f"Invalid FIREBASE_SERVICE_ACCOUNT_JSON: {exc}"
            elif Path(Config.FIREBASE_SERVICE_ACCOUNT_PATH).exists():
                try:
                    cred_obj = credentials.Certificate(Config.FIREBASE_SERVICE_ACCOUNT_PATH)
                except Exception as exc:
                    self.init_error = f"Invalid service account file: {exc}"

        if cred_obj is not None:
            try:
                if not firebase_admin._apps:
                    opts = {}
                    if Config.FIREBASE_STORAGE_BUCKET:
                        opts["storageBucket"] = Config.FIREBASE_STORAGE_BUCKET
                    firebase_admin.initialize_app(cred_obj, opts or None)
                self.db = firestore.client()
                if Config.FIREBASE_STORAGE_BUCKET:
                    self.bucket = storage.bucket()
                self.firebase_enabled = True
                return
            except Exception as exc:
                self.init_error = f"Firebase initialization failed: {exc}"

        self._ensure_demo_seed()

    # ------------------------------------------------------------------
    # Demo seed data (clearly marked is_sample=True)
    # ------------------------------------------------------------------
    def _ensure_demo_seed(self) -> None:
        if Config.DEMO_DB_PATH.exists():
            return

        sample_users = {
            "student-demo-1": {
                "uid": "student-demo-1",
                "name": "Aarav Sharma",
                "email": "student@notenest.edu",
                "password_hash": generate_password_hash("Student@123"),
                "role": "student",
                "semester": "Semester 4",
                "department": "Computer Science",
                "followed_subjects": ["Data Structures", "Database Management Systems", "Operating Systems"],
                "status": "active",
                "created_at": _now_iso(),
            },
            "student-demo-2": {
                "uid": "student-demo-2",
                "name": "Meera Nair",
                "email": "meera@notenest.edu",
                "password_hash": generate_password_hash("Student@123"),
                "role": "student",
                "semester": "Semester 4",
                "department": "Computer Science",
                "followed_subjects": ["Operating Systems", "Computer Networks"],
                "status": "active",
                "created_at": _now_iso(),
            },
            "admin-demo-1": {
                "uid": "admin-demo-1",
                "name": "Dr. Kavita Rao (Host)",
                "email": "admin@notenest.edu",
                "password_hash": generate_password_hash("Admin@123"),
                "role": "admin",
                "semester": "Faculty / Host",
                "department": "Academic Administration",
                "followed_subjects": [],
                "status": "active",
                "created_at": _now_iso(),
            },
        }

        sample_specs = [
            {
                "id": "note-sample-1",
                "title": "Trees, BST & AVL Rotations",
                "subject": "Data Structures",
                "semester": "Semester 3",
                "unit": 3,
                "filename": "Trees_BST_AVL_Unit3.pdf",
                "uploader_uid": "student-demo-1",
                "uploader_name": "Aarav Sharma",
                "status": "published",
                "match_status": "verified",
                "is_sample": True,
                "rating_sum": 19,
                "rating_count": 4,
                "downloads": 42,
                "description": "Concise lecture summary covering binary trees, BST insertion/deletion, and AVL rotations.",
                "body": [
                    "Unit 3: Hierarchical Data Structures - Trees, BST, and AVL",
                    "1. Binary Search Tree (BST): Left subtree < Root < Right subtree.",
                    "2. Traversal orders: Inorder, Preorder, Postorder, and Level-order (BFS).",
                    "3. AVL Trees: Self-balancing BST with balance factor in {-1, 0, +1}.",
                    "4. Rotations: LL, RR, LR, RL rotations to restore O(log n) height.",
                ],
                "review_reasons": [],
            },
            {
                "id": "note-sample-2",
                "title": "Normalization & BCNF Worked Examples",
                "subject": "Database Management Systems",
                "semester": "Semester 4",
                "unit": 2,
                "filename": "DBMS_Normalization_Unit2.pdf",
                "uploader_uid": "student-demo-2",
                "uploader_name": "Meera Nair",
                "status": "published",
                "match_status": "verified",
                "is_sample": True,
                "rating_sum": 14,
                "rating_count": 3,
                "downloads": 31,
                "description": "Step-by-step functional dependencies, 1NF, 2NF, 3NF, and BCNF decomposition.",
                "body": [
                    "Unit 2: Relational Database Design and Normalization",
                    "1. Functional Dependencies (FD) and Armstrong's Axioms.",
                    "2. First Normal Form (1NF): Atomic attributes, no repeating groups.",
                    "3. Second & Third Normal Forms (2NF, 3NF): Removing partial and transitive dependencies.",
                    "4. Boyce-Codd Normal Form (BCNF): Every determinant is a candidate key.",
                ],
                "review_reasons": [],
            },
            {
                "id": "note-sample-3",
                "title": "CPU Scheduling & Deadlock Prevention",
                "subject": "Operating Systems",
                "semester": "Semester 4",
                "unit": 2,
                "filename": "OS_Scheduling_Deadlock_Unit2.pdf",
                "uploader_uid": "student-demo-1",
                "uploader_name": "Aarav Sharma",
                "status": "published",
                "match_status": "verified",
                "is_sample": True,
                "rating_sum": 9,
                "rating_count": 2,
                "downloads": 27,
                "description": "FCFS, SJF, Round Robin Gantt charts plus Banker's algorithm for deadlock avoidance.",
                "body": [
                    "Unit 2: Process Scheduling and Deadlocks in Operating Systems",
                    "1. Scheduling criteria: CPU utilization, throughput, turnaround, waiting time.",
                    "2. Algorithms: FCFS, SJF, SRTF, Priority, and Round Robin.",
                    "3. Deadlock conditions: Mutual exclusion, hold & wait, no preemption, circular wait.",
                    "4. Banker's Algorithm for safe state verification.",
                ],
                "review_reasons": [],
            },
            {
                "id": "note-sample-4",
                "title": "TCP Congestion Control & Sliding Window",
                "subject": "Computer Networks",
                "semester": "Semester 5",
                "unit": 4,
                "filename": "CN_TCP_Congestion_Unit4.pdf",
                "uploader_uid": "student-demo-2",
                "uploader_name": "Meera Nair",
                "status": "published",
                "match_status": "verified",
                "is_sample": True,
                "rating_sum": 0,
                "rating_count": 0,
                "downloads": 12,
                "description": "Transport layer reliability, slow start, congestion avoidance, and fast retransmit.",
                "body": [
                    "Unit 4: Transport Layer Protocols - TCP and UDP",
                    "1. TCP Three-Way Handshake and connection teardown.",
                    "2. Flow control via advertised receiver window (rwnd).",
                    "3. Congestion control: Slow start, AIMD, fast retransmit, fast recovery.",
                ],
                "review_reasons": [],
            },
            {
                "id": "note-sample-5",
                "title": "Graph Algorithms & Shortest Paths",
                "subject": "Data Structures",
                "semester": "Semester 3",
                "unit": 5,
                "filename": "scan_upload_09.pdf",
                "uploader_uid": "student-demo-2",
                "uploader_name": "Meera Nair",
                "status": "needs_review",
                "match_status": "needs_review",
                "is_sample": True,
                "rating_sum": 0,
                "rating_count": 0,
                "downloads": 0,
                "description": "Uploaded PDF flagged because filename does not match title and Unit 5 reference was uncertain.",
                "body": [
                    "Lecture Summary: Dijkstra and Bellman-Ford shortest path overview.",
                    "Includes BFS/DFS adjacency list examples.",
                ],
                "review_reasons": [
                    "Filename 'scan_upload_09.pdf' does not clearly match entered title 'Graph Algorithms & Shortest Paths'.",
                    "Could not find a clear reference to Unit 5 in the PDF text.",
                ],
            },
        ]

        notes: dict[str, Any] = {}
        for spec in sample_specs:
            pdf_bytes = build_simple_pdf(
                spec["title"], spec["subject"], spec["semester"], spec["unit"], spec["body"]
            )
            storage_key = f"{spec['id']}.pdf"
            (Config.LOCAL_UPLOADS_DIR / storage_key).write_bytes(pdf_bytes)
            notes[spec["id"]] = {
                "id": spec["id"],
                "title": spec["title"],
                "subject": spec["subject"],
                "semester": spec["semester"],
                "unit": spec["unit"],
                "filename": spec["filename"],
                "storage_key": storage_key,
                "uploader_uid": spec["uploader_uid"],
                "uploader_name": spec["uploader_name"],
                "status": spec["status"],
                "match_status": spec["match_status"],
                "checks": {
                    "valid_pdf": True,
                    "readable_text": True,
                    "filename_title_match": spec["status"] == "published",
                    "subject_match": True,
                    "unit_match": spec["status"] == "published",
                },
                "review_reasons": spec["review_reasons"],
                "extracted_preview": " ".join(spec["body"])[:240],
                "page_count": 1,
                "is_sample": True,
                "rating_sum": spec["rating_sum"],
                "rating_count": spec["rating_count"],
                "ratings_by_user": {},
                "downloads": spec["downloads"],
                "description": spec["description"],
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
            }

        demo_db = {
            "users": sample_users,
            "notes": notes,
            "saved_notes": {
                "student-demo-1": ["note-sample-2", "note-sample-3"],
            },
            "reports": [
                {
                    "id": "report-sample-1",
                    "note_id": "note-sample-4",
                    "note_title": "TCP Congestion Control & Sliding Window",
                    "reported_by_uid": "student-demo-1",
                    "reported_by_name": "Aarav Sharma",
                    "reason": "Sample moderation item: please verify diagram clarity on page 1.",
                    "status": "open",
                    "is_sample": True,
                    "created_at": _now_iso(),
                }
            ],
            "activities": [
                {
                    "id": "act-1",
                    "type": "upload_verified",
                    "message": "Published 'CPU Scheduling & Deadlock Prevention' after PDF verification.",
                    "uid": "student-demo-1",
                    "subject": "Operating Systems",
                    "created_at": _now_iso(),
                },
                {
                    "id": "act-2",
                    "type": "new_note",
                    "message": "New note added in Database Management Systems: 'Normalization & BCNF Worked Examples'.",
                    "uid": "student-demo-2",
                    "subject": "Database Management Systems",
                    "created_at": _now_iso(),
                },
            ],
        }
        self._save_demo_db(demo_db)

    def _load_demo_db(self) -> dict[str, Any]:
        self._ensure_demo_seed()
        return json.loads(Config.DEMO_DB_PATH.read_text(encoding="utf-8"))

    def _save_demo_db(self, data: dict[str, Any]) -> None:
        Config.DEMO_DB_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # Authentication & Users
    # ------------------------------------------------------------------
    def verify_firebase_token(self, id_token: str) -> dict[str, Any]:
        if not self.firebase_enabled or fb_auth is None:
            raise ValueError("Firebase is not enabled")
        return fb_auth.verify_id_token(id_token)

    def is_admin_email(self, email: str) -> bool:
        return email.strip().lower() in Config.ADMIN_EMAILS

    def register_student(
        self,
        name: str,
        email: str,
        password: str | None = None,
        semester: str = "Semester 1",
        department: str = "Computer Science",
        followed_subjects: list[str] | None = None,
        firebase_uid: str | None = None,
    ) -> dict[str, Any]:
        email_norm = email.strip().lower()
        if self.is_admin_email(email_norm):
            raise PermissionError("This email is reserved for platform administration.")

        user_doc = {
            "uid": firebase_uid or f"student-{uuid.uuid4().hex[:10]}",
            "name": name.strip(),
            "email": email_norm,
            "role": "student",  # Always enforced as student
            "semester": semester,
            "department": department,
            "followed_subjects": followed_subjects or ["Data Structures"],
            "status": "active",
            "created_at": _now_iso(),
        }

        if self.firebase_enabled:
            ref = self.db.collection("users").document(user_doc["uid"])
            existing = ref.get()
            if existing.exists:
                data = existing.to_dict()
                data["role"] = data.get("role", "student")
                return data
            ref.set(user_doc)
            return user_doc

        db = self._load_demo_db()
        for existing in db["users"].values():
            if existing["email"] == email_norm:
                raise ValueError("An account with this email already exists.")
        if not password or len(password) < 6:
            raise ValueError("Password must be at least 6 characters.")
        user_doc["password_hash"] = generate_password_hash(password)
        db["users"][user_doc["uid"]] = user_doc
        self._save_demo_db(db)
        return self._public_user(user_doc)

    def authenticate_demo_user(self, email: str, password: str, portal: str) -> dict[str, Any]:
        email_norm = email.strip().lower()
        db = self._load_demo_db()
        user = next((u for u in db["users"].values() if u["email"] == email_norm), None)
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            raise ValueError("Invalid email or password.")
        if user.get("status") == "suspended":
            raise PermissionError("Your account has been suspended by an administrator.")
        if portal == "admin" and user.get("role") != "admin":
            raise PermissionError("Access denied. This account is not an authorized Host/Admin.")
        if portal == "student" and user.get("role") == "admin":
            raise PermissionError("Please use the Host / Admin Login portal for administrator accounts.")
        return self._public_user(user)

    def get_or_sync_firebase_user(self, decoded: dict[str, Any], portal: str) -> dict[str, Any]:
        uid = decoded["uid"]
        email = (decoded.get("email") or "").strip().lower()
        name = decoded.get("name") or email.split("@")[0]

        ref = self.db.collection("users").document(uid)
        snap = ref.get()
        if snap.exists:
            user = snap.to_dict()
        else:
            role = "admin" if self.is_admin_email(email) else "student"
            if portal == "admin" and role != "admin":
                raise PermissionError("Access denied. This account is not authorized for Host/Admin access.")
            user = {
                "uid": uid,
                "name": name,
                "email": email,
                "role": role,
                "semester": "Faculty / Host" if role == "admin" else "Semester 1",
                "department": "Academic Administration" if role == "admin" else "General",
                "followed_subjects": [],
                "status": "active",
                "created_at": _now_iso(),
            }
            ref.set(user)

        if user.get("status") == "suspended":
            raise PermissionError("Your account has been suspended by an administrator.")

        is_admin = user.get("role") == "admin" or self.is_admin_email(email)
        if portal == "admin" and not is_admin:
            raise PermissionError("Access denied. Only authorized Host/Admin accounts can sign in here.")
        if is_admin and user.get("role") != "admin":
            user["role"] = "admin"
            ref.update({"role": "admin"})
        return self._public_user(user)

    def get_user(self, uid: str) -> dict[str, Any] | None:
        if self.firebase_enabled:
            snap = self.db.collection("users").document(uid).get()
            return self._public_user(snap.to_dict()) if snap.exists else None
        db = self._load_demo_db()
        user = db["users"].get(uid)
        return self._public_user(user) if user else None

    def list_students(self) -> list[dict[str, Any]]:
        if self.firebase_enabled:
            docs = self.db.collection("users").where("role", "==", "student").stream()
            return [self._public_user(d.to_dict()) for d in docs]
        db = self._load_demo_db()
        return [
            self._public_user(u)
            for u in db["users"].values()
            if u.get("role") == "student"
        ]

    def set_user_status(self, uid: str, status: str) -> dict[str, Any]:
        if status not in {"active", "suspended"}:
            raise ValueError("Invalid status")
        if self.firebase_enabled:
            ref = self.db.collection("users").document(uid)
            snap = ref.get()
            if not snap.exists:
                raise KeyError("User not found")
            if snap.to_dict().get("role") == "admin":
                raise PermissionError("Cannot suspend an admin account")
            ref.update({"status": status})
            return self._public_user(ref.get().to_dict())
        db = self._load_demo_db()
        user = db["users"].get(uid)
        if not user:
            raise KeyError("User not found")
        if user.get("role") == "admin":
            raise PermissionError("Cannot suspend an admin account")
        user["status"] = status
        self._save_demo_db(db)
        return self._public_user(user)

    @staticmethod
    def _public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in user.items() if k != "password_hash"}

    # ------------------------------------------------------------------
    # Notes & PDF Storage
    # ------------------------------------------------------------------
    def _format_note(self, note: dict[str, Any], saved_ids: set[str] | None = None) -> dict[str, Any]:
        rc = int(note.get("rating_count", 0))
        rs = int(note.get("rating_sum", 0))
        avg = round(rs / rc, 1) if rc > 0 else None
        out = {
            "id": note["id"],
            "title": note["title"],
            "subject": note["subject"],
            "semester": note["semester"],
            "unit": note["unit"],
            "filename": note["filename"],
            "uploader_uid": note["uploader_uid"],
            "uploader_name": note["uploader_name"],
            "status": note["status"],
            "match_status": note.get("match_status", "needs_review"),
            "checks": note.get("checks", {}),
            "review_reasons": note.get("review_reasons", []),
            "extracted_preview": note.get("extracted_preview", ""),
            "page_count": note.get("page_count", 0),
            "is_sample": bool(note.get("is_sample", False)),
            "rating_avg": avg,
            "rating_count": rc,
            "downloads": int(note.get("downloads", 0)),
            "description": note.get("description", ""),
            "created_at": note.get("created_at"),
            "updated_at": note.get("updated_at"),
            "saved": note["id"] in saved_ids if saved_ids is not None else False,
        }
        return out

    def create_note(
        self,
        uploader: dict[str, Any],
        title: str,
        subject: str,
        semester: str,
        unit: int,
        description: str,
        filename: str,
        file_bytes: bytes,
        verification: dict[str, Any],
    ) -> dict[str, Any]:
        note_id = f"note-{uuid.uuid4().hex[:10]}"
        storage_key = f"{note_id}.pdf"

        if self.firebase_enabled and self.bucket is not None:
            blob = self.bucket.blob(f"notes/{storage_key}")
            blob.upload_from_string(file_bytes, content_type="application/pdf")
        else:
            (Config.LOCAL_UPLOADS_DIR / storage_key).write_bytes(file_bytes)

        note_doc = {
            "id": note_id,
            "title": title.strip(),
            "subject": subject.strip(),
            "semester": semester.strip(),
            "unit": int(unit),
            "filename": filename,
            "storage_key": storage_key,
            "uploader_uid": uploader["uid"],
            "uploader_name": uploader["name"],
            "status": verification["status"],
            "match_status": verification["match_status"],
            "checks": verification["checks"],
            "review_reasons": verification["review_reasons"],
            "extracted_preview": verification["extracted_preview"],
            "page_count": verification["page_count"],
            "is_sample": False,
            "rating_sum": 0,
            "rating_count": 0,
            "ratings_by_user": {},
            "downloads": 0,
            "description": description.strip(),
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }

        if self.firebase_enabled:
            self.db.collection("notes").document(note_id).set(note_doc)
        else:
            db = self._load_demo_db()
            db["notes"][note_id] = note_doc
            db["activities"].insert(
                0,
                {
                    "id": f"act-{uuid.uuid4().hex[:8]}",
                    "type": "upload_verified" if note_doc["status"] == "published" else "needs_review",
                    "message": (
                        f"Published '{note_doc['title']}' in {note_doc['subject']}."
                        if note_doc["status"] == "published"
                        else f"'{note_doc['title']}' sent to admin review queue."
                    ),
                    "uid": uploader["uid"],
                    "subject": note_doc["subject"],
                    "created_at": _now_iso(),
                },
            )
            db["activities"] = db["activities"][:30]
            self._save_demo_db(db)

        return self._format_note(note_doc)

    def get_note_raw(self, note_id: str) -> dict[str, Any] | None:
        if self.firebase_enabled:
            snap = self.db.collection("notes").document(note_id).get()
            return snap.to_dict() if snap.exists else None
        db = self._load_demo_db()
        return db["notes"].get(note_id)

    def get_note_pdf_bytes(self, note: dict[str, Any]) -> bytes:
        storage_key = note["storage_key"]
        if self.firebase_enabled and self.bucket is not None:
            blob = self.bucket.blob(f"notes/{storage_key}")
            return blob.download_as_bytes()
        path = Config.LOCAL_UPLOADS_DIR / storage_key
        if not path.exists():
            raise FileNotFoundError("PDF file not found in storage")
        return path.read_bytes()

    def list_notes(
        self,
        uid: str | None = None,
        q: str = "",
        subject: str = "",
        semester: str = "",
        unit: str = "",
        include_all_statuses: bool = False,
        uploader_uid: str = "",
    ) -> list[dict[str, Any]]:
        saved_ids = self.get_saved_note_ids(uid) if uid else set()
        if self.firebase_enabled:
            raw_notes = [d.to_dict() for d in self.db.collection("notes").stream()]
        else:
            db = self._load_demo_db()
            raw_notes = list(db["notes"].values())

        q_lower = q.strip().lower()
        subj_lower = subject.strip().lower()
        sem_lower = semester.strip().lower()

        results: list[dict[str, Any]] = []
        for n in raw_notes:
            if uploader_uid:
                if n.get("uploader_uid") != uploader_uid:
                    continue
            elif not include_all_statuses and n.get("status") != "published":
                continue

            if subj_lower and subj_lower != "all" and n.get("subject", "").lower() != subj_lower:
                continue
            if sem_lower and sem_lower != "all" and n.get("semester", "").lower() != sem_lower:
                continue
            if unit and unit.lower() != "all":
                try:
                    if int(n.get("unit", 0)) != int(unit):
                        continue
                except ValueError:
                    continue
            if q_lower:
                haystack = " ".join(
                    [
                        n.get("title", ""),
                        n.get("subject", ""),
                        n.get("description", ""),
                        n.get("uploader_name", ""),
                    ]
                ).lower()
                if q_lower not in haystack:
                    continue

            results.append(self._format_note(n, saved_ids))

        results.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return results

    def increment_download(self, note_id: str) -> None:
        if self.firebase_enabled:
            self.db.collection("notes").document(note_id).update(
                {"downloads": firestore.Increment(1)}
            )
            return
        db = self._load_demo_db()
        if note_id in db["notes"]:
            db["notes"][note_id]["downloads"] = int(db["notes"][note_id].get("downloads", 0)) + 1
            self._save_demo_db(db)

    def rate_note(self, note_id: str, uid: str, rating: int) -> dict[str, Any]:
        if rating < 1 or rating > 5:
            raise ValueError("Rating must be between 1 and 5.")
        if self.firebase_enabled:
            ref = self.db.collection("notes").document(note_id)
            snap = ref.get()
            if not snap.exists:
                raise KeyError("Note not found")
            note = snap.to_dict()
            by_user = note.get("ratings_by_user", {})
            prev = by_user.get(uid)
            if prev is None:
                note["rating_sum"] = int(note.get("rating_sum", 0)) + rating
                note["rating_count"] = int(note.get("rating_count", 0)) + 1
            else:
                note["rating_sum"] = int(note.get("rating_sum", 0)) - int(prev) + rating
            by_user[uid] = rating
            note["ratings_by_user"] = by_user
            ref.update(
                {
                    "rating_sum": note["rating_sum"],
                    "rating_count": note["rating_count"],
                    "ratings_by_user": by_user,
                }
            )
            return self._format_note(note, self.get_saved_note_ids(uid))

        db = self._load_demo_db()
        note = db["notes"].get(note_id)
        if not note:
            raise KeyError("Note not found")
        by_user = note.setdefault("ratings_by_user", {})
        prev = by_user.get(uid)
        if prev is None:
            note["rating_sum"] = int(note.get("rating_sum", 0)) + rating
            note["rating_count"] = int(note.get("rating_count", 0)) + 1
        else:
            note["rating_sum"] = int(note.get("rating_sum", 0)) - int(prev) + rating
        by_user[uid] = rating
        self._save_demo_db(db)
        return self._format_note(note, self.get_saved_note_ids(uid))

    # ------------------------------------------------------------------
    # Saved Notes
    # ------------------------------------------------------------------
    def get_saved_note_ids(self, uid: str) -> set[str]:
        if not uid:
            return set()
        if self.firebase_enabled:
            snap = self.db.collection("saved_notes").document(uid).get()
            if not snap.exists:
                return set()
            return set(snap.to_dict().get("note_ids", []))
        db = self._load_demo_db()
        return set(db.get("saved_notes", {}).get(uid, []))

    def toggle_saved_note(self, uid: str, note_id: str) -> bool:
        if self.firebase_enabled:
            ref = self.db.collection("saved_notes").document(uid)
            snap = ref.get()
            ids = list(snap.to_dict().get("note_ids", [])) if snap.exists else []
            if note_id in ids:
                ids.remove(note_id)
                saved = False
            else:
                ids.append(note_id)
                saved = True
            ref.set({"note_ids": ids})
            return saved

        db = self._load_demo_db()
        if note_id not in db["notes"]:
            raise KeyError("Note not found")
        ids = db.setdefault("saved_notes", {}).setdefault(uid, [])
        if note_id in ids:
            ids.remove(note_id)
            saved = False
        else:
            ids.append(note_id)
            saved = True
        self._save_demo_db(db)
        return saved

    # ------------------------------------------------------------------
    # Student Dashboard Recommendations & Activity
    # ------------------------------------------------------------------
    def get_student_dashboard(self, user: dict[str, Any]) -> dict[str, Any]:
        published = self.list_notes(uid=user["uid"])
        my_uploads = self.list_notes(uid=user["uid"], uploader_uid=user["uid"])
        saved_ids = self.get_saved_note_ids(user["uid"])

        # Highly rated: only notes that actually have >= 1 rating
        highly_rated = sorted(
            [n for n in published if n["rating_count"] > 0],
            key=lambda n: (n["rating_avg"] or 0, n["rating_count"]),
            reverse=True,
        )[:4]

        # Recommended: score by user's followed_subjects + semester + downloads
        followed = {s.lower() for s in user.get("followed_subjects", [])}
        user_sem = (user.get("semester") or "").lower()

        def rec_score(n: dict[str, Any]) -> tuple[int, int, float]:
            subj_hit = 2 if n["subject"].lower() in followed else 0
            sem_hit = 1 if n["semester"].lower() == user_sem else 0
            return (subj_hit + sem_hit, n["downloads"], n["rating_avg"] or 0.0)

        recommended = sorted(published, key=rec_score, reverse=True)[:4]
        popular_recent = sorted(
            published, key=lambda n: (n["downloads"], n["created_at"] or ""), reverse=True
        )[:4]

        if self.firebase_enabled:
            activities = []
        else:
            db = self._load_demo_db()
            activities = db.get("activities", [])[:8]

        return {
            "stats": {
                "my_uploads": len(my_uploads),
                "published_uploads": sum(1 for n in my_uploads if n["status"] == "published"),
                "needs_review_uploads": sum(1 for n in my_uploads if n["status"] == "needs_review"),
                "saved_count": len(saved_ids),
                "available_notes": len(published),
            },
            "highly_rated": highly_rated,
            "recommended": recommended,
            "popular_recent": popular_recent,
            "activities": activities,
        }

    # ------------------------------------------------------------------
    # Reports & Admin Moderation
    # ------------------------------------------------------------------
    def create_report(self, note_id: str, reporter: dict[str, Any], reason: str) -> dict[str, Any]:
        note = self.get_note_raw(note_id)
        if not note:
            raise KeyError("Note not found")
        report = {
            "id": f"rep-{uuid.uuid4().hex[:8]}",
            "note_id": note_id,
            "note_title": note["title"],
            "reported_by_uid": reporter["uid"],
            "reported_by_name": reporter["name"],
            "reason": reason.strip(),
            "status": "open",
            "is_sample": False,
            "created_at": _now_iso(),
        }
        if self.firebase_enabled:
            self.db.collection("reports").document(report["id"]).set(report)
        else:
            db = self._load_demo_db()
            db.setdefault("reports", []).insert(0, report)
            self._save_demo_db(db)
        return report

    def get_admin_overview(self) -> dict[str, Any]:
        all_notes = self.list_notes(include_all_statuses=True)
        students = self.list_students()
        if self.firebase_enabled:
            reports = [d.to_dict() for d in self.db.collection("reports").stream()]
        else:
            db = self._load_demo_db()
            reports = db.get("reports", [])

        review_queue = [n for n in all_notes if n["status"] == "needs_review"]
        open_reports = [r for r in reports if r.get("status") == "open"]

        return {
            "stats": {
                "total_students": len(students),
                "active_students": sum(1 for s in students if s.get("status") == "active"),
                "total_notes": len(all_notes),
                "published_notes": sum(1 for n in all_notes if n["status"] == "published"),
                "needs_review_count": len(review_queue),
                "open_reports_count": len(open_reports),
                "total_downloads": sum(n["downloads"] for n in all_notes),
            },
            "review_queue": review_queue,
            "reports": reports,
            "all_notes": all_notes,
            "students": students,
        }

    def moderate_note(self, note_id: str, action: str, admin_note: str = "") -> dict[str, Any]:
        if action not in {"approve", "reject", "remove"}:
            raise ValueError("Invalid moderation action")

        if self.firebase_enabled:
            ref = self.db.collection("notes").document(note_id)
            snap = ref.get()
            if not snap.exists:
                raise KeyError("Note not found")
            if action == "remove":
                note = snap.to_dict()
                if self.bucket is not None:
                    blob = self.bucket.blob(f"notes/{note['storage_key']}")
                    if blob.exists():
                        blob.delete()
                ref.delete()
                return {"id": note_id, "status": "removed"}
            new_status = "published" if action == "approve" else "rejected"
            updates: dict[str, Any] = {"status": new_status, "updated_at": _now_iso()}
            if action == "approve":
                updates["match_status"] = "admin_approved"
            if admin_note:
                updates["review_reasons"] = [f"Admin decision: {admin_note}"]
            ref.update(updates)
            return self._format_note(ref.get().to_dict())

        db = self._load_demo_db()
        note = db["notes"].get(note_id)
        if not note:
            raise KeyError("Note not found")
        if action == "remove":
            pdf_path = Config.LOCAL_UPLOADS_DIR / note["storage_key"]
            if pdf_path.exists():
                pdf_path.unlink()
            del db["notes"][note_id]
            self._save_demo_db(db)
            return {"id": note_id, "status": "removed"}

        note["status"] = "published" if action == "approve" else "rejected"
        if action == "approve":
            note["match_status"] = "admin_approved"
        if admin_note:
            note["review_reasons"] = [f"Admin decision: {admin_note}"]
        note["updated_at"] = _now_iso()
        db["activities"].insert(
            0,
            {
                "id": f"act-{uuid.uuid4().hex[:8]}",
                "type": f"admin_{action}",
                "message": f"Admin {action}d '{note['title']}'.",
                "uid": note["uploader_uid"],
                "subject": note["subject"],
                "created_at": _now_iso(),
            },
        )
        self._save_demo_db(db)
        return self._format_note(note)

    def resolve_report(self, report_id: str, action: str) -> dict[str, Any]:
        if action not in {"dismiss", "remove_note"}:
            raise ValueError("Invalid report action")
        if self.firebase_enabled:
            ref = self.db.collection("reports").document(report_id)
            snap = ref.get()
            if not snap.exists:
                raise KeyError("Report not found")
            rep = snap.to_dict()
            if action == "remove_note":
                try:
                    self.moderate_note(rep["note_id"], "remove")
                except KeyError:
                    pass
            ref.update({"status": "resolved", "resolution": action})
            return ref.get().to_dict()

        db = self._load_demo_db()
        rep = next((r for r in db.get("reports", []) if r["id"] == report_id), None)
        if not rep:
            raise KeyError("Report not found")
        if action == "remove_note":
            try:
                self.moderate_note(rep["note_id"], "remove")
            except KeyError:
                pass
            db = self._load_demo_db()
            rep = next((r for r in db.get("reports", []) if r["id"] == report_id), rep)
        rep["status"] = "resolved"
        rep["resolution"] = action
        self._save_demo_db(db)
        return rep

    def delete_own_note(self, note_id: str, uid: str) -> None:
        note = self.get_note_raw(note_id)
        if not note:
            raise KeyError("Note not found")
        if note.get("uploader_uid") != uid:
            raise PermissionError("You can only delete your own uploaded notes.")
        self.moderate_note(note_id, "remove")
