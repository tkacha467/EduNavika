"""
Real HTTP Integration Tests over Loopback Uvicorn Server.

Catches real HTTP serialization / Content-Length / cookie / proxy bugs
(such as the login Response.body Content-Length: 0 defect) that ASGI
in-memory TestClient does not always expose.
"""

import os
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from alembic import command
from alembic.config import Config


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_uvicorn_server():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    alembic_ini = os.path.join(repo_root, "backend", "alembic.ini")

    tmp = tempfile.NamedTemporaryFile(prefix="edunavika_http_test_", suffix=".db", delete=False)
    db_path = os.path.realpath(tmp.name)
    tmp.close()
    db_url = f"sqlite:///{db_path}"

    old_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    cfg = Config(alembic_ini)
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    # Seed minimal synthetic curriculum (Standard 10 -> Subject -> Chapter -> Topic) for dashboard API checks
    import sqlite3
    from datetime import datetime, timezone
    now_iso = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    conn.execute("INSERT INTO standards (id, grade_number, name, description, is_active, created_at, updated_at) VALUES ('std-10', 10, 'Standard 10', 'GSEB 10', 1, ?, ?)", (now_iso, now_iso))
    conn.execute("INSERT INTO subjects (id, standard_id, name, code, description, is_active, created_at, updated_at) VALUES ('subj-10', 'std-10', 'Science', 'SCI-10', 'Science 10', 1, ?, ?)", (now_iso, now_iso))
    conn.execute("INSERT INTO chapters (id, subject_id, chapter_number, title, source_reference, is_active, created_at, updated_at) VALUES ('chap-10', 'subj-10', 1, 'Chemical Reactions', 'Std10.pdf', 1, ?, ?)", (now_iso, now_iso))
    conn.execute("INSERT INTO topics (id, chapter_id, topic_order, title, learning_objectives, is_active, created_at, updated_at) VALUES ('top-10', 'chap-10', 1, 'Balancing Equations', 'Balance equations', 1, ?, ?)", (now_iso, now_iso))
    conn.commit()
    conn.close()

    if old_db is not None:
        os.environ["DATABASE_URL"] = old_db
    else:
        os.environ.pop("DATABASE_URL", None)

    port = _free_port()
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    env["ENV"] = "development"
    env["SECRET_KEY"] = "edunavika_http_integration_test_secret_32chars"

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=repo_root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 20.0
    healthy = False
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                healthy = True
                break
        except Exception:
            time.sleep(0.25)

    if not healthy:
        proc.terminate()
        raise RuntimeError("Live Uvicorn test server failed to start within 20s")

    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        for p in (db_path, f"{db_path}-wal", f"{db_path}-shm"):
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass


def test_real_http_auth_lifecycle_dashboard_and_concurrency(live_uvicorn_server):
    email = "http.student@edunavika.test"
    password = "StrongHttpPass!2026"

    with httpx.Client(base_url=live_uvicorn_server, timeout=10.0) as client:
        # 1. Registration
        r_reg = client.post("/api/v1/auth/register", json={"name": "HTTP Student", "email": email, "password": password})
        assert r_reg.status_code == 201
        assert r_reg.json()["success"] is True

        # 2. Login response JSON, Content-Length > 0, and cookies
        r_login = client.post("/api/v1/auth/login", json={"email": email, "password": password, "role": "student"})
        assert r_login.status_code == 200
        assert int(r_login.headers.get("content-length", "0")) > 0
        assert len(r_login.content) > 0
        body = r_login.json()
        assert body["success"] is True
        assert body["access_token"]
        uid = body["user"]["id"]
        assert "edunavika_refresh" in r_login.cookies
        csrf = r_login.cookies.get("edunavika_csrf")
        assert csrf

        headers = {"Authorization": f"Bearer {body['access_token']}"}

        # 3. Protected Dashboard & Curriculum APIs
        for ep in (
            f"/api/v1/adaptive/next-practice/{uid}",
            f"/api/v1/adaptive/progress/{uid}",
            "/api/v1/curriculum/hierarchy?grade=10",
            "/api/v1/standards",
        ):
            r_ep = client.get(ep, headers=headers)
            assert r_ep.status_code == 200, f"{ep} returned {r_ep.status_code}: {r_ep.text}"

        # 4. Invalid token / missing CSRF rejection
        assert client.get(f"/api/v1/adaptive/progress/{uid}", headers={"Authorization": "Bearer invalid.jwt"}).status_code == 401
        assert client.post("/api/v1/auth/refresh").status_code == 403

        # 5. Single refresh rotation + Logout revocation
        old_refresh = client.cookies.get("edunavika_refresh")
        old_csrf = client.cookies.get("edunavika_csrf")
        with httpx.Client(base_url=live_uvicorn_server, timeout=10.0) as refresh_client:
            refresh_client.cookies.set("edunavika_refresh", old_refresh)
            refresh_client.cookies.set("edunavika_csrf", old_csrf)
            r_ref = refresh_client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf})
            assert r_ref.status_code == 200
            new_token = r_ref.json()["access_token"]
            new_csrf = r_ref.cookies.get("edunavika_csrf")
            new_refresh = r_ref.cookies.get("edunavika_refresh")
            assert new_token and new_csrf and new_refresh

        with httpx.Client(base_url=live_uvicorn_server, timeout=10.0) as logout_client:
            logout_client.cookies.set("edunavika_refresh", new_refresh)
            logout_client.cookies.set("edunavika_csrf", new_csrf)
            r_out = logout_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": new_csrf})
            assert r_out.status_code == 200
            assert logout_client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {new_token}"}).status_code == 401

        # 6. Concurrent refresh race on a fresh login session (at most one winner)
        r_login2 = client.post("/api/v1/auth/login", json={"email": email, "password": password, "role": "student"})
        assert r_login2.status_code == 200
        ref2 = r_login2.cookies.get("edunavika_refresh")
        csrf2 = r_login2.cookies.get("edunavika_csrf")

        from threading import Barrier
        barrier = Barrier(2)

        def _do_refresh():
            with httpx.Client(base_url=live_uvicorn_server, timeout=10.0) as cc:
                cc.cookies.set("edunavika_refresh", ref2)
                cc.cookies.set("edunavika_csrf", csrf2)
                barrier.wait(timeout=5)
                return cc.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [f.result() for f in (pool.submit(_do_refresh), pool.submit(_do_refresh))]

        statuses = sorted([r.status_code for r in results])
        assert statuses == [200, 401], f"Expected [200, 401] on concurrent refresh, got {statuses}"
