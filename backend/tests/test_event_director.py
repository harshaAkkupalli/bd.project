"""Tests for Event Director: /api/event/config, /api/admin/event/config, and auto-publish gallery."""
import io
import os
import time

import pytest
import requests
from PIL import Image

def _load_backend_url():
    v = os.environ.get("REACT_APP_BACKEND_URL")
    if v:
        return v.rstrip("/")
    env_file = "/app/frontend/.env"
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    return line.split("=", 1)[1].strip().rstrip("/")
    raise RuntimeError("REACT_APP_BACKEND_URL not set")


BASE_URL = _load_backend_url()
ADMIN_PASSWORD = "Anagha@2025"

DEFAULT_KEYS = {"start", "cake", "dinner", "end"}


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{BASE_URL}/api/admin/login", json={"password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


# ---------------- Event Config ----------------
class TestEventConfig:
    def test_get_config_returns_defaults_or_persisted(self):
        r = requests.get(f"{BASE_URL}/api/event/config", timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert DEFAULT_KEYS.issubset(set(data.keys()))
        for k in DEFAULT_KEYS:
            assert isinstance(data[k], str) and len(data[k]) > 0

    def test_put_config_requires_admin(self):
        payload = {
            "start":  "2026-08-25T14:00:00Z",
            "cake":   "2026-08-25T15:30:00Z",
            "dinner": "2026-08-25T16:00:00Z",
            "end":    "2026-08-25T17:00:00Z",
        }
        r = requests.put(f"{BASE_URL}/api/admin/event/config", json=payload, timeout=15)
        assert r.status_code == 401

    def test_put_config_persists_and_get_reflects(self, auth_headers):
        new_payload = {
            "start":  "2026-09-10T13:00:00Z",
            "cake":   "2026-09-10T14:30:00Z",
            "dinner": "2026-09-10T15:00:00Z",
            "end":    "2026-09-10T16:30:00Z",
        }
        r = requests.put(f"{BASE_URL}/api/admin/event/config", headers=auth_headers,
                         json=new_payload, timeout=15)
        assert r.status_code == 200, r.text
        body = r.json()
        for k, v in new_payload.items():
            assert body[k] == v

        # GET reflects immediately
        r2 = requests.get(f"{BASE_URL}/api/event/config", timeout=15)
        assert r2.status_code == 200
        got = r2.json()
        for k, v in new_payload.items():
            assert got[k] == v, f"Mismatch on {k}: got={got[k]} expected={v}"

    def test_put_config_malformed_datetime_returns_400(self, auth_headers):
        bad = {
            "start":  "2026-08-25T14:00:00Z",
            "cake":   "not-a-datetime",
            "dinner": "2026-08-25T16:00:00Z",
            "end":    "2026-08-25T17:00:00Z",
        }
        r = requests.put(f"{BASE_URL}/api/admin/event/config", headers=auth_headers,
                         json=bad, timeout=15)
        assert r.status_code == 400
        assert "cake" in r.text.lower()

    def test_restore_defaults(self, auth_headers):
        defaults = {
            "start":  "2026-08-25T14:00:00Z",
            "cake":   "2026-08-25T15:30:00Z",
            "dinner": "2026-08-25T16:00:00Z",
            "end":    "2026-08-25T17:00:00Z",
        }
        r = requests.put(f"{BASE_URL}/api/admin/event/config", headers=auth_headers,
                         json=defaults, timeout=15)
        assert r.status_code == 200


# ---------------- Auto-publish gallery (arrival flow) ----------------
def _make_selfie_bytes() -> bytes:
    img = Image.new("RGB", (256, 256), (200, 150, 200))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestGuestAutoPublish:
    def test_register_then_appears_in_public_gallery_within_20s(self):
        selfie = _make_selfie_bytes()
        files = {"selfie": ("TEST_selfie.png", selfie, "image/png")}
        data = {"name": "TEST_DirectorGuest", "relationship": "friend_male"}
        r = requests.post(f"{BASE_URL}/api/guests/register", files=files, data=data, timeout=60)
        assert r.status_code == 200, r.text
        gid = r.json()["id"]

        # Poll gallery for ready status
        found_ready = False
        deadline = time.time() + 25
        while time.time() < deadline:
            g = requests.get(f"{BASE_URL}/api/gallery", timeout=15).json()
            match = next((x for x in g if x.get("id") == gid), None)
            if match and match.get("status") == "ready":
                found_ready = True
                break
            time.sleep(2)
        assert found_ready, f"Guest {gid} did not reach status=ready in public gallery within 25s"

        # Cleanup
        admin = requests.post(f"{BASE_URL}/api/admin/login",
                              json={"password": ADMIN_PASSWORD}, timeout=15).json()["token"]
        requests.delete(f"{BASE_URL}/api/admin/guests/{gid}",
                        headers={"Authorization": f"Bearer {admin}"}, timeout=15)
