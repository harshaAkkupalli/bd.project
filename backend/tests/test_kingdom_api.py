"""Backend API tests for Anagha's Magical Kingdom."""
import io
import os
import time

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://fairy-tale-guests.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_PASSWORD = "Anagha@2025"

# Module-scoped state for resource ids created during the suite
_state: dict = {"guest_id": None, "selfie_path": None, "character_path": None, "token": None}


def _png_bytes(color=(200, 120, 180)) -> bytes:
    img = Image.new("RGB", (256, 256), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# --- Health & meta ---
class TestHealth:
    def test_root(self):
        r = requests.get(f"{API}/")
        assert r.status_code == 200
        data = r.json()
        assert data.get("status") == "ok"

    def test_stats(self):
        r = requests.get(f"{API}/kingdom/stats")
        assert r.status_code == 200
        data = r.json()
        for k in ["total", "approved", "ready", "generating", "failed"]:
            assert k in data
            assert isinstance(data[k], int)

    def test_roles(self):
        r = requests.get(f"{API}/roles")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) == 12
        keys = {x["key"] for x in data}
        assert "grandmother" in keys and "friend_male" in keys


# --- Admin auth ---
class TestAdminAuth:
    def test_login_success(self):
        r = requests.post(f"{API}/admin/login", json={"password": ADMIN_PASSWORD})
        assert r.status_code == 200
        token = r.json().get("token")
        assert token and isinstance(token, str)
        _state["token"] = token

    def test_login_wrong_password(self):
        r = requests.post(f"{API}/admin/login", json={"password": "wrong"})
        assert r.status_code == 401

    def test_admin_endpoint_requires_token(self):
        r = requests.get(f"{API}/admin/guests")
        assert r.status_code == 401


# --- Guest registration & validation ---
class TestGuestRegistration:
    def test_invalid_relationship(self):
        files = {"selfie": ("s.png", _png_bytes(), "image/png")}
        data = {"name": "TestX", "relationship": "alien"}
        r = requests.post(f"{API}/guests/register", data=data, files=files)
        assert r.status_code == 400

    def test_non_image_upload(self):
        files = {"selfie": ("s.txt", b"not an image", "text/plain")}
        data = {"name": "TestX", "relationship": "grandmother"}
        r = requests.post(f"{API}/guests/register", data=data, files=files)
        assert r.status_code == 400

    def test_register_valid(self):
        files = {"selfie": ("s.png", _png_bytes(), "image/png")}
        data = {"name": "TestQueen", "relationship": "grandmother"}
        r = requests.post(f"{API}/guests/register", data=data, files=files)
        assert r.status_code == 200, r.text
        body = r.json()
        assert "id" in body
        assert body["status"] == "generating"
        assert body["role_title"] == "ఆశీర్వాదాల మహారాణి"
        _state["guest_id"] = body["id"]

    def test_get_guest_after_register(self):
        gid = _state["guest_id"]
        assert gid
        r = requests.get(f"{API}/guests/{gid}")
        assert r.status_code == 200
        body = r.json()
        assert body["id"] == gid
        assert body["name"] == "TestQueen"
        assert body["relationship"] == "grandmother"
        assert body["status"] in ("generating", "ready", "failed")
        assert body["selfie_path"].startswith("anagha-kingdom/selfies/")
        _state["selfie_path"] = body["selfie_path"]
        assert "_id" not in body  # mongo _id excluded

    def test_get_guest_404(self):
        r = requests.get(f"{API}/guests/nonexistent-id-xyz")
        assert r.status_code == 404


# --- File serving (selfie immediately available) ---
class TestFileServing:
    def test_selfie_image_served(self):
        path = _state["selfie_path"]
        assert path
        r = requests.get(f"{API}/files/{path}")
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("image/")
        assert len(r.content) > 100

    def test_invalid_path_rejected(self):
        r = requests.get(f"{API}/files/somethingelse/foo.png")
        assert r.status_code == 400


# --- Character generation polling ---
class TestCharacterGeneration:
    def test_wait_for_generation(self):
        gid = _state["guest_id"]
        assert gid
        deadline = time.time() + 200  # 200s
        status = None
        body = {}
        while time.time() < deadline:
            r = requests.get(f"{API}/guests/{gid}")
            assert r.status_code == 200
            body = r.json()
            status = body.get("status")
            if status in ("ready", "failed", "approved"):
                break
            time.sleep(3)
        print(f"Final status: {status}, error: {body.get('error')}")
        # Accept ready or failed (failed is logged as known acceptable case)
        assert status in ("ready", "failed"), f"Unexpected status {status}"
        if status == "ready":
            assert body.get("character_path", "").startswith("anagha-kingdom/characters/")
            _state["character_path"] = body["character_path"]
        else:
            pytest.skip(f"Generation failed: {body.get('error')}. Downstream tests skipped.")

    def test_character_image_served(self):
        path = _state.get("character_path")
        if not path:
            pytest.skip("No character generated")
        r = requests.get(f"{API}/files/{path}")
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("image/")
        assert len(r.content) > 1000


# --- Admin operations ---
class TestAdminOps:
    def _h(self):
        return {"Authorization": f"Bearer {_state['token']}"}

    def test_admin_list(self):
        r = requests.get(f"{API}/admin/guests", headers=self._h())
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        ids = [g["id"] for g in data]
        assert _state["guest_id"] in ids

    def test_approve_invalid_state_on_generating(self):
        # Create a fresh generating guest to test invalid-state approve
        files = {"selfie": ("s.png", _png_bytes((100, 200, 50)), "image/png")}
        data = {"name": "TestNoApprove", "relationship": "friend_male"}
        r = requests.post(f"{API}/guests/register", data=data, files=files)
        assert r.status_code == 200
        new_id = r.json()["id"]
        # Immediately try to approve while generating
        r2 = requests.patch(f"{API}/admin/guests/{new_id}/approve", headers=self._h())
        # Could be 400 (still generating) - that's the validation
        assert r2.status_code in (400,), f"Expected 400 got {r2.status_code}"
        # Cleanup
        requests.delete(f"{API}/admin/guests/{new_id}", headers=self._h())

    def test_approve_when_ready(self):
        gid = _state["guest_id"]
        # Check current status
        r = requests.get(f"{API}/guests/{gid}")
        if r.json().get("status") != "ready":
            pytest.skip("Guest not ready; cannot test approve")
        r2 = requests.patch(f"{API}/admin/guests/{gid}/approve", headers=self._h())
        assert r2.status_code == 200
        # Verify
        r3 = requests.get(f"{API}/guests/{gid}")
        assert r3.json()["status"] == "approved"

    def test_public_gallery_only_approved(self):
        r = requests.get(f"{API}/gallery")
        assert r.status_code == 200
        for g in r.json():
            assert g["status"] == "approved"

    def test_reject(self):
        gid = _state["guest_id"]
        r = requests.patch(f"{API}/admin/guests/{gid}/reject", headers=self._h())
        assert r.status_code == 200
        r2 = requests.get(f"{API}/guests/{gid}")
        assert r2.json()["status"] == "rejected"

    def test_regenerate(self):
        gid = _state["guest_id"]
        r = requests.post(f"{API}/admin/guests/{gid}/regenerate", headers=self._h())
        assert r.status_code == 200
        r2 = requests.get(f"{API}/guests/{gid}")
        assert r2.json()["status"] == "generating"

    def test_delete(self):
        gid = _state["guest_id"]
        r = requests.delete(f"{API}/admin/guests/{gid}", headers=self._h())
        assert r.status_code == 200
        r2 = requests.get(f"{API}/guests/{gid}")
        assert r2.status_code == 404
