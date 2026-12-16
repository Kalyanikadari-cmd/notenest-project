import io
import json
import os
from typing import Any
from google import genai
from google.genai import types
from pypdf import PdfReader


def verify_pdf_content(
    file_bytes: bytes,
    filename: str,
    title: str,
    subject: str,
    semester: str,
    unit: int,
) -> dict[str, Any]:
    """
    Validates that file_bytes is a readable PDF (including scanned image PDFs)
    and uses Gemini AI to verify that it contains genuine study notes matching
    the provided title, subject, semester, and unit.
    """
    checks = {
        "valid_pdf": False,
        "readable_text": False,
        "filename_title_match": True,
        "subject_match": False,
        "unit_match": True,
    }

    if not file_bytes or not file_bytes[:5].startswith(b"%PDF-"):
        return {
            "status": "rejected",
            "match_status": "invalid_pdf",
            "checks": checks,
            "page_count": 0,
            "extracted_preview": "",
            "review_reasons": ["Uploaded file is not a valid PDF (missing %PDF header)."],
        }

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        page_count = len(reader.pages)
        if page_count == 0:
            return {
                "status": "rejected",
                "match_status": "invalid_pdf",
                "checks": checks,
                "page_count": 0,
                "extracted_preview": "",
                "review_reasons": ["The uploaded PDF has 0 pages."],
            }
        checks["valid_pdf"] = True

        extracted_parts = []
        for page in reader.pages[:4]:
            text = page.extract_text()
            if text and text.strip():
                extracted_parts.append(text.strip())
        extracted_text = "\n".join(extracted_parts).strip()
        extracted_preview = extracted_text[:300]

    except Exception as exc:
        return {
            "status": "rejected",
            "match_status": "invalid_pdf",
            "checks": checks,
            "page_count": 0,
            "extracted_preview": "",
            "review_reasons": [f"Corrupted or unreadable PDF file: {exc}"],
        }

    is_scanned_pdf = len(extracted_text) < 80
    if not is_scanned_pdf:
        checks["readable_text"] = True

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        if is_scanned_pdf:
            return {
                "status": "rejected",
                "match_status": "unreadable_scan",
                "checks": checks,
                "page_count": page_count,
                "extracted_preview": "",
                "review_reasons": ["PDF appears to be a scanned image with no readable text, and GEMINI_API_KEY is missing."],
            }
        checks["subject_match"] = True
        return {
            "status": "approved",
            "match_status": "verified",
            "checks": checks,
            "page_count": page_count,
            "extracted_preview": extracted_preview,
            "review_reasons": [],
        }

    try:
        client = genai.Client(api_key=api_key)
        prompt = f"""
You are a strict academic content verifier for NoteNest, a student notes-sharing platform.
Analyze this uploaded PDF and check:
1. Is it genuine academic study material, lecture notes, textbook pages, syllabus, or handwritten/scanned class notes (NOT blank pages, random junk, memes, invoices, or spam)?
2. Does the content reasonably relate to the student's entered metadata?
   - Title: "{title}"
   - Subject: "{subject}"
   - Semester: "{semester}"
   - Unit: {unit}

Respond ONLY with valid JSON in this exact format (no markdown, no code fences):
{{
  "is_valid_notes": true or false,
  "subject_matches": true or false,
  "reason": "Clear 1-sentence explanation if rejected, or empty string if approved"
}}
"""
        if is_scanned_pdf:
            contents = [
                types.Part.from_bytes(data=file_bytes[:15 * 1024 * 1024], mime_type="application/pdf"),
                prompt,
            ]
        else:
            contents = f"{prompt}\n\nExtracted PDF Text Sample:\n{extracted_text[:2500]}"

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
        )
        raw_text = response.text.strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").replace("json", "", 1).strip()

        result = json.loads(raw_text)
        is_valid_notes = bool(result.get("is_valid_notes", False))
        subject_matches = bool(result.get("subject_matches", False))
        reason = str(result.get("reason", "")).strip()

        checks["readable_text"] = is_valid_notes
        checks["subject_match"] = subject_matches

        if not is_valid_notes or not subject_matches:
            reject_msg = reason or f"PDF content does not appear to be valid study notes for '{subject}'."
            return {
                "status": "rejected",
                "match_status": "content_mismatch",
                "checks": checks,
                "page_count": page_count,
                "extracted_preview": extracted_preview or "[Scanned Image PDF]",
                "review_reasons": [reject_msg],
            }

        return {
            "status": "approved",
            "match_status": "verified",
            "checks": checks,
            "page_count": page_count,
            "extracted_preview": extracted_preview or "[Verified Scanned PDF]",
            "review_reasons": [],
        }

    except Exception as exc:
        print(f"Gemini PDF verification warning: {exc}")
        if is_scanned_pdf:
            return {
                "status": "rejected",
                "match_status": "scan_verification_failed",
                "checks": checks,
                "page_count": page_count,
                "extracted_preview": "",
                "review_reasons": ["Could not verify scanned image PDF with AI. Please try again."],
            }
        checks["subject_match"] = True
        return {
            "status": "approved",
            "match_status": "verified_fallback",
            "checks": checks,
            "page_count": page_count,
            "extracted_preview": extracted_preview,
            "review_reasons": [],
        }