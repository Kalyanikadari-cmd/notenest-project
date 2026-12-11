/**
 * Firebase Web SDK Configuration for NoteNest.
 *
 * To connect your live Firebase project:
 * 1. Open Firebase Console -> Project Settings -> Your apps (Web app).
 * 2. Copy your firebaseConfig object values below.
 * 3. Also configure FIREBASE_SERVICE_ACCOUNT_PATH & FIREBASE_STORAGE_BUCKET in .env.
 *
 * When apiKey is left empty, NoteNest automatically runs in Demo Mode using Flask's
 * local JSON/PDF store so you can test every feature immediately.
 */
export const FIREBASE_CONFIG = {
  apiKey: "",
  authDomain: "",
  projectId: "",
  storageBucket: "",
  messagingSenderId: "",
  appId: ""
};

export function isFirebaseClientConfigured() {
  return Boolean(FIREBASE_CONFIG.apiKey && FIREBASE_CONFIG.projectId);
}
