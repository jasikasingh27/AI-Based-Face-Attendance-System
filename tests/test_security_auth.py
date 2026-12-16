"""
tests/test_security_auth.py

Verifies security hardening and normal authentication workflows
against isolated temporary databases without touching real data.
"""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config import Config
from app.database.db import get_db, init_db
from app.services.auth_service import (
    change_student_password,
    hash_password,
    login_admin,
    login_student,
    register_admin,
)


class TestSecurityAndAuth(unittest.TestCase):
    def setUp(self) -> None:
        self.db_path: Path = Config.TEST_DATABASE_PATH
        if self.db_path.exists():
            self.db_path.unlink()
        init_db(self.db_path)

    def tearDown(self) -> None:
        if self.db_path.exists():
            self.db_path.unlink()

    def test_init_db_does_not_seed_default_admin(self) -> None:
        fresh_db = Config.DATA_DIR / "test_fresh_main.db"
        if fresh_db.exists():
            fresh_db.unlink()
        try:
            with patch.object(Config, "DATABASE_PATH", fresh_db):
                init_db()
                with get_db(fresh_db) as conn:
                    count = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
                self.assertEqual(count, 0)
                ok, _ = login_admin("admin", "admin1234")
                self.assertFalse(ok)
        finally:
            if fresh_db.exists():
                fresh_db.unlink()

    def test_student_login_rejects_legacy_fallbacks_and_preserves_normal_login(self) -> None:
        with patch.object(Config, "DATABASE_PATH", self.db_path):
            with get_db(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO students
                        (student_id, name, roll_number, department, semester, email, password_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    ("TEST001", "Test Student", "R101", "CSE", 4, "test1@example.com", None),
                )

            # Legacy fallbacks must fail
            ok, _, _ = login_student("TEST001", "student123")
            self.assertFalse(ok)
            ok, _, _ = login_student("TEST001", "TEST001")
            self.assertFalse(ok)

            # Initial roll number login works when no password_hash is stored yet
            ok, _, student = login_student("TEST001", "R101")
            self.assertTrue(ok)
            self.assertIsNotNone(student)

            # Change to a real password
            changed, msg = change_student_password("TEST001", "R101", "StrongPass99")
            self.assertTrue(changed, msg)

            # Roll number must NOT bypass existing password_hash
            ok, _, _ = login_student("TEST001", "R101")
            self.assertFalse(ok)

            # Normal login with the new password succeeds
            ok, _, student = login_student("TEST001", "StrongPass99")
            self.assertTrue(ok)
            self.assertEqual(student["student_id"], "TEST001")

    def test_web_app_requires_secret_key_from_env(self) -> None:
        env = os.environ.copy()
        env["SECRET_KEY"] = ""
        proc = subprocess.run(
            [sys.executable, "-c", "import web_app"],
            cwd=str(Config.PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("SECRET_KEY", proc.stderr)

    def test_web_app_login_flows_work_with_secret_key(self) -> None:
        with patch.dict(os.environ, {"SECRET_KEY": "unit-test-secret-key-not-for-prod"}):
            with patch.object(Config, "DATABASE_PATH", self.db_path):
                import web_app
                importlib.reload(web_app)
                web_app.app.config["TESTING"] = True

                ok, msg = register_admin("testadmin", "AdminPass123")
                self.assertTrue(ok, msg)

                with get_db(self.db_path) as conn:
                    conn.execute(
                        """
                        INSERT INTO students
                            (student_id, name, roll_number, department, semester, email, password_hash, must_change_password)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                        """,
                        ("TEST002", "Test Student Two", "R102", "CSE", 4, "test2@example.com", hash_password("StudentPass123")),
                    )

                client = web_app.app.test_client()

                resp = client.get("/login")
                self.assertEqual(resp.status_code, 200)

                # Admin login
                resp = client.post(
                    "/login",
                    data={"login_type": "admin", "username": "testadmin", "password": "AdminPass123"},
                    follow_redirects=True,
                )
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b"Dashboard", resp.data)

                client.get("/logout")

                # Student login
                resp = client.post(
                    "/login",
                    data={"login_type": "student", "student_id": "TEST002", "password": "StudentPass123"},
                    follow_redirects=True,
                )
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b"Test Student Two", resp.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)

