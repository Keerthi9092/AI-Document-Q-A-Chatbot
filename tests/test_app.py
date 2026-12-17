"""Run: python -m unittest discover tests   (uses a fake AI, no API key needed)"""
import io
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rag
from app import create_app


def fake_embed(texts, task_type):
    return np.array([[1.0, 0.0]] * len(texts), dtype=np.float32)


class AppTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "TESTING": True})

    def user(self, email):
        client = self.app.test_client()
        client.get("/register")
        with client.session_transaction() as s:
            token = s["csrf"]
        client.post("/register", data={"csrf": token, "name": "A", "email": email, "password": "password123"})
        client.get("/")
        with client.session_transaction() as s:
            return client, {"X-CSRF-Token": s["csrf"]}

    @mock.patch.object(rag, "generate_answer", return_value="Python [1]")
    @mock.patch.object(rag, "embed", side_effect=fake_embed)
    def test_upload_ask_delete_and_privacy(self, *_):
        a, ha = self.user("a@example.com")
        res = a.post("/api/documents", headers=ha,
                     data={"file": (io.BytesIO(b"I know Python and Flask."), "cv.txt")})
        self.assertEqual(res.status_code, 201)
        doc_id = res.get_json()["id"]
        res = a.post("/api/ask", headers=ha, json={"question": "Which language?"})
        self.assertEqual(res.get_json()["answer"], "Python [1]")
        self.assertEqual(res.get_json()["sources"][0]["document"], "cv.txt")
        self.assertEqual(len(a.get("/api/state").get_json()["messages"]), 2)

        b, hb = self.user("b@example.com")
        self.assertEqual(b.get("/api/state").get_json()["documents"], [])
        self.assertEqual(b.delete(f"/api/documents/{doc_id}", headers=hb).status_code, 404)
        self.assertEqual(a.delete(f"/api/documents/{doc_id}", headers=ha).status_code, 204)

    def test_login_required_and_csrf(self):
        client = self.app.test_client()
        self.assertEqual(client.get("/api/state").status_code, 401)
        self.assertEqual(client.post("/login", data={}).status_code, 400)

    def test_missing_key_and_bad_file(self):
        a, h = self.user("c@example.com")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            res = a.post("/api/documents", headers=h, data={"file": (io.BytesIO(b"hello"), "x.txt")})
        self.assertIn("API key", res.get_json()["error"])
        res = a.post("/api/documents", headers=h, data={"file": (io.BytesIO(b"x"), "x.exe")})
        self.assertEqual(res.status_code, 400)

    def test_chunking(self):
        chunks = rag.split_chunks([(3, "word " * 1000)])
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(p == 3 and len(t) <= rag.CHUNK_SIZE for p, t in chunks))


if __name__ == "__main__":
    unittest.main()
