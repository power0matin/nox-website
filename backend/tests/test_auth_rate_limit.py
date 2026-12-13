from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

os.environ.setdefault("DATABASE_URL", "sqlite:///./nox-ci-import.db")
os.environ.setdefault("SESSION_SECRET", "test-session-secret-value-at-least-32-chars")
os.environ.setdefault("INTERNAL_API_KEY", "test-internal-api-key-value-at-least-32-chars")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("COOKIE_SECURE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main


class AuthRateLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        main.Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.engine.dispose()

    def setUp(self) -> None:
        self.db = Session(self.engine)
        self.request = Request({
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/api/auth/signup",
            "raw_path": b"/api/auth/signup",
            "query_string": b"",
            "headers": [],
            "client": ("192.0.2.10", 12345),
            "server": ("test", 80),
        })

    def tearDown(self) -> None:
        self.db.close()
        with Session(self.engine) as cleanup:
            cleanup.query(main.AuthAttempt).delete()
            cleanup.commit()

    def test_signup_limit_is_five_attempts_per_ten_minutes(self) -> None:
        for _ in range(5):
            main.enforce_auth_rate_limit(self.request, self.db, "signup")
        with self.assertRaises(HTTPException) as raised:
            main.enforce_auth_rate_limit(self.request, self.db, "signup")
        self.assertEqual(raised.exception.status_code, 429)

    def test_login_limit_is_twelve_attempts_per_ten_minutes(self) -> None:
        for _ in range(12):
            main.enforce_auth_rate_limit(self.request, self.db, "login")
        with self.assertRaises(HTTPException) as raised:
            main.enforce_auth_rate_limit(self.request, self.db, "login")
        self.assertEqual(raised.exception.status_code, 429)


if __name__ == "__main__":
    unittest.main()
