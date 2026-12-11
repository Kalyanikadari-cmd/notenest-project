# NoteNest — Cloud-Based Online Notes Sharing Platform

A centralized academic notes sharing platform built with **HTML5, CSS3, JavaScript**, **Python + Flask**, and **Firebase** (Authentication, Cloud Firestore, and Firebase Storage).

## Features

- **Separate Login Paths**:
  - **Student Portal**: Student registration & sign-in (`role: "student"` enforced by backend).
  - **Host / Admin Portal**: Sign-in only for authorized `ADMIN_EMAILS` / admin accounts.
- **Student Workspace (`/student`)**:
  - Dashboard with activity summary, quick actions, **Highly Rated Notes**, **Recommended for You**, **Recently Added & Popular Notes**, and **Recent Activity**.
  - **Discover Notes**: Keyword search + Subject, Semester, and Unit filters, inline PDF viewing, PDF download, 1–5 star ratings, bookmarking, and content reporting.
  - **Upload & PDF Content Verification**: Extracts text with `pypdf`, verifies valid PDF structure, filename-to-title consistency, and subject/unit alignment. Uncertain or scanned PDFs are marked **Needs review** and routed to the Admin Review Queue with clear explanations.
  - **My Uploads & Saved Notes**: Track upload/review status, manage your uploads, and revisit bookmarked notes.
- **Host / Admin Console (`/admin`)**:
  - Platform overview metrics, PDF Review Queue (approve/reject/remove with extracted text preview and flagged reasons), Reported Content moderation, All Notes monitoring, and Student Account management (activate/suspend).
  - Protected on the backend by `@require_admin` (`403 Forbidden` for non-admin users).

## Quick Start (Local Demo Mode)

The app runs out-of-the-box in **Demo Mode** (clearly labeled in the top banner, with realistic sample notes tagged `Sample`) before you supply Firebase credentials.

```powershell
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000` in your browser.
- **Demo Student**: `student@notenest.edu` / `Student@123`
- **Demo Host / Admin**: `admin@notenest.edu` / `Admin@123`

## Connecting Live Firebase (Auth, Firestore, Storage)

1. Create a Firebase project in the [Firebase Console](https://console.firebase.google.com/).
2. Enable **Authentication** (Email/Password provider), **Cloud Firestore**, and **Firebase Storage**.
3. Download a **Service Account JSON** from *Project Settings → Service accounts → Generate new private key* and save it as `firebase-service-account.json` in the project root.
4. Copy `.env.example` to `.env` and fill in:
   - `FIREBASE_SERVICE_ACCOUNT_PATH=firebase-service-account.json`
   - `FIREBASE_STORAGE_BUCKET=your-project-id.appspot.com`
   - `ADMIN_EMAILS=your-admin-email@university.edu`
5. Register a Web App in Firebase Console and paste the `firebaseConfig` values into `static/js/firebase-config.js`.
6. Restart `app.py`. The top banner will switch to **Firebase Cloud Mode Active**.

## Deployment

- `firebase.json` is configured for **Firebase Hosting** paired with **Google Cloud Run** (`gunicorn app:app` for the Flask backend).
