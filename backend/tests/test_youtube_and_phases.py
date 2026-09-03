"""Tests for TASK 2 (memories_show phase) and TASK 3 (YouTube background music)."""
import os
import pytest
import requests


def _load_backend_url():
    v = os.environ.get("REACT_APP_BACKEND_URL")
    if v:
        return v.rstrip("/")
    env_file = "/app/frontend/.env"
    with open(env_file) as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                return line.split("=", 1)[1].strip().rstrip("/")
    raise RuntimeError("REACT_APP_BACKEND_URL not set")


BASE_URL = _load_backend_url()
ADMIN_PASSWORD = "Anagha@2025"


@pytest.fixture(scope="module")
def admin_headers():
    r = requests.post(f"{BASE_URL}/api/admin/login", json={"password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


# ---------- TASK 2: memories_show phase ----------
class TestMemoriesShowPhase:
    def test_set_memories_show_phase_valid(self, admin_headers):
        r = requests.post(f"{BASE_URL}/api/admin/event/state",
                          json={"phase": "memories_show"}, headers=admin_headers, timeout=15)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("phase") == "memories_show"

    def test_get_state_reflects(self):
        r = requests.get(f"{BASE_URL}/api/event/state", timeout=15)
        assert r.status_code == 200
        assert r.json().get("phase") == "memories_show"

    def test_invalid_phase_returns_400(self, admin_headers):
        r = requests.post(f"{BASE_URL}/api/admin/event/state",
                          json={"phase": "not_a_phase"}, headers=admin_headers, timeout=15)
        assert r.status_code == 400
        assert "invalid" in r.text.lower() or "allowed" in r.text.lower()

    def test_reset_to_auto(self, admin_headers):
        r = requests.post(f"{BASE_URL}/api/admin/event/state",
                          json={"phase": "auto"}, headers=admin_headers, timeout=15)
        assert r.status_code == 200
        assert r.json().get("phase") == "auto"


# ---------- TASK 3: YouTube background music CRUD ----------
class TestYoutubeTracks:
    created_ids = []

    def test_initial_list_public(self, admin_headers):
        # First clean anything present
        current = requests.get(f"{BASE_URL}/api/director/youtube", timeout=15).json()
        for t in current:
            requests.delete(f"{BASE_URL}/api/admin/director/youtube/{t['id']}",
                            headers=admin_headers, timeout=15)
        r = requests.get(f"{BASE_URL}/api/director/youtube", timeout=15)
        assert r.status_code == 200
        assert r.json() == []

    def test_add_valid_track(self, admin_headers):
        payload = {"scene": "sky", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}
        r = requests.post(f"{BASE_URL}/api/admin/director/youtube",
                          json=payload, headers=admin_headers, timeout=15)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["video_id"] == "dQw4w9WgXcQ"
        assert body["scene"] == "sky"
        assert body["url"] == payload["url"]
        assert "id" in body
        TestYoutubeTracks.created_ids.append(body["id"])

    def test_get_after_add_returns_track(self):
        r = requests.get(f"{BASE_URL}/api/director/youtube", timeout=15)
        assert r.status_code == 200
        tracks = r.json()
        assert any(t["video_id"] == "dQw4w9WgXcQ" and t["scene"] == "sky" for t in tracks)

    def test_add_invalid_url_returns_400(self, admin_headers):
        r = requests.post(f"{BASE_URL}/api/admin/director/youtube",
                          json={"scene": "sky", "url": "notaurl"}, headers=admin_headers, timeout=15)
        assert r.status_code == 400
        assert "parse" in r.text.lower()

    def test_add_invalid_scene_returns_400(self, admin_headers):
        r = requests.post(f"{BASE_URL}/api/admin/director/youtube",
                          json={"scene": "invalid", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
                          headers=admin_headers, timeout=15)
        assert r.status_code == 400
        assert "invalid scene" in r.text.lower()

    def test_add_without_admin_returns_401(self):
        r = requests.post(f"{BASE_URL}/api/admin/director/youtube",
                          json={"scene": "sky", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
                          timeout=15)
        assert r.status_code == 401

    def test_delete_track(self, admin_headers):
        assert TestYoutubeTracks.created_ids, "expected a created track id"
        tid = TestYoutubeTracks.created_ids[0]
        r = requests.delete(f"{BASE_URL}/api/admin/director/youtube/{tid}",
                            headers=admin_headers, timeout=15)
        assert r.status_code == 200
        # Verify list is empty
        r2 = requests.get(f"{BASE_URL}/api/director/youtube", timeout=15)
        assert r2.status_code == 200
        assert not any(t["id"] == tid for t in r2.json())

    def test_delete_nonexistent_returns_404(self, admin_headers):
        r = requests.delete(f"{BASE_URL}/api/admin/director/youtube/does-not-exist",
                            headers=admin_headers, timeout=15)
        assert r.status_code == 404


# ---------- TASK 1: verify /thank-you-bg.png loads ----------
class TestPosterBackground:
    def test_thank_you_bg_asset(self):
        r = requests.get(f"{BASE_URL}/thank-you-bg.png", timeout=15)
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("image/")
        assert len(r.content) > 1000
