import io
import unittest

from app import app
from backend.sample_pdfs import build_simple_pdf


class NoteNestTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_pages_load(self):
        for path in ("/", "/student", "/admin"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"{path} should return 200")

    def test_rbac_student_cannot_access_admin(self):
        res = self.client.post(
            "/api/auth/login",
            json={
                "email": "student@notenest.edu",
                "password": "Student@123",
                "portal": "student",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["user"]["role"], "student")

        # Attempt admin API as student -> 403 Forbidden
        res_admin = self.client.get("/api/admin/overview")
        self.assertEqual(res_admin.status_code, 403)

        # Attempt student login on admin portal -> 403 Forbidden
        res_portal = self.client.post(
            "/api/auth/login",
            json={
                "email": "student@notenest.edu",
                "password": "Student@123",
                "portal": "admin",
            },
        )
        self.assertEqual(res_portal.status_code, 403)

    def test_pdf_verification_published_and_needs_review(self):
        self.client.post(
            "/api/auth/login",
            json={
                "email": "student@notenest.edu",
                "password": "Student@123",
                "portal": "student",
            },
        )

        # 1. Matching PDF -> published
        good_pdf = build_simple_pdf(
            "Binary Search Trees Unit 3",
            "Data Structures",
            "Semester 3",
            3,
            [
                "Unit 3: Binary Search Tree traversal and AVL tree rotations.",
                "Covers inorder, preorder, postorder, and heap complexity.",
            ],
        )
        res_good = self.client.post(
            "/api/notes/upload",
            data={
                "title": "Binary Search Trees Unit 3",
                "subject": "Data Structures",
                "semester": "Semester 3",
                "unit": "3",
                "file": (io.BytesIO(good_pdf), "Binary_Search_Trees_Unit3.pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_good.status_code, 201)
        self.assertEqual(res_good.get_json()["verification"]["status"], "published")

        # 2. Mismatched filename & unit -> needs_review
        res_flag = self.client.post(
            "/api/notes/upload",
            data={
                "title": "Operating Systems Deadlocks",
                "subject": "Operating Systems",
                "semester": "Semester 4",
                "unit": "5",
                "file": (io.BytesIO(good_pdf), "random_scan_123.pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_flag.status_code, 201)
        payload = res_flag.get_json()
        self.assertEqual(payload["verification"]["status"], "needs_review")
        self.assertGreater(len(payload["verification"]["review_reasons"]), 0)

        # 3. Invalid non-PDF -> 400
        res_bad = self.client.post(
            "/api/notes/upload",
            data={
                "title": "Fake PDF",
                "subject": "Data Structures",
                "semester": "Semester 3",
                "unit": "1",
                "file": (io.BytesIO(b"not a pdf"), "fake.pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_bad.status_code, 400)

    def test_admin_login_and_overview(self):
        res = self.client.post(
            "/api/auth/login",
            json={
                "email": "admin@notenest.edu",
                "password": "Admin@123",
                "portal": "admin",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["user"]["role"], "admin")

        ov = self.client.get("/api/admin/overview")
        self.assertEqual(ov.status_code, 200)
        data = ov.get_json()
        self.assertIn("review_queue", data)
        self.assertIn("students", data)


if __name__ == "__main__":
    unittest.main()
