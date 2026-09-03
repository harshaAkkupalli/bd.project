"""Anagha's Magical Kingdom - Backend API."""
import asyncio
import base64
import io
import logging
import mimetypes
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

import jwt
import requests
from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Response,
    UploadFile,
)
from fastapi.responses import FileResponse
from google import genai
from google.genai import types as genai_types
from motor.motor_asyncio import AsyncIOMotorClient
from PIL import Image
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

import offline_store

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

logger = logging.getLogger("anagha-kingdom")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# --- Env / clients ---
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
EMERGENT_LLM_KEY = os.environ["EMERGENT_LLM_KEY"]
GOOGLE_API_KEY = os.environ["GOOGLE_API_KEY"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
JWT_SECRET = os.environ["JWT_SECRET"]
APP_NAME = os.environ.get("APP_NAME", "anagha-kingdom")
PRINCESS_NAME = os.environ.get("PRINCESS_NAME", "Anagha")
PRINCESS_BIRTHDAY = os.environ.get("PRINCESS_BIRTHDAY", "First Birthday")
PRINCESS_IMAGE_PATH = os.environ.get("PRINCESS_IMAGE_PATH", "anagha-kingdom/princess/anagha.png")
VISION_MODEL = os.environ.get("VISION_MODEL", "gemini-2.5-flash")
TEXT_MODEL = os.environ.get("TEXT_MODEL", "gemini-2.5-flash")
IMAGE_GEN_MODEL = os.environ.get("IMAGE_GEN_MODEL", "flux")
POLLINATIONS_URL = "https://image.pollinations.ai/prompt"
DAILY_FREE_LIMIT = int(os.environ.get("DAILY_FREE_LIMIT", "10000"))

STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"

# Offline venue mode: media is stored/served from local disk, AI calls are skipped.
OFFLINE_MODE = os.environ.get("OFFLINE_MODE", "0") == "1"
MEDIA_DIR = Path(os.environ.get("MEDIA_DIR", str(ROOT_DIR / "media")))

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

genai_client = genai.Client(api_key=GOOGLE_API_KEY)

# --- Object storage helpers ---
storage_key: Optional[str] = None


def init_storage() -> str:
    global storage_key
    if storage_key:
        return storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_LLM_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key


def put_object(path: str, data: bytes, content_type: str) -> dict:
    if OFFLINE_MODE:
        # Venue laptop with no internet: media lives on its local disk.
        return offline_store.save(MEDIA_DIR, path, data)
    key = init_storage()
    resp = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data,
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def get_object(path: str) -> tuple[bytes, str]:
    lp = MEDIA_DIR / path
    if lp.is_file():
        ctype = mimetypes.guess_type(lp.name)[0] or "application/octet-stream"
        return lp.read_bytes(), ctype
    if OFFLINE_MODE:
        raise HTTPException(status_code=404, detail="File not synced for offline use")
    key = init_storage()
    resp = requests.get(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key},
        timeout=60,
    )
    resp.raise_for_status()
    try:
        lp.parent.mkdir(parents=True, exist_ok=True)
        lp.write_bytes(resp.content)
    except OSError:
        pass
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


# --- Relationship → Magical Kingdom role + Nano-Banana scene with Anagha included ---
ANAGHA_DESCRIBE = (
    "Princess Anagha (a one-year-old Indian baby girl with short dark wavy hair, "
    "warm medium-brown skin, big sparkling dark eyes, chubby cheeks, sweet baby smile, "
    "wearing a fluffy pastel-pink princess tutu dress with gold embroidery and a delicate jeweled tiara)"
)

ANAGHA_DESCRIBE = (
    "Princess Anagha — a one-year-old Indian baby girl with short tousled jet-black hair, "
    "warm light-medium brown skin, big sparkling dark brown eyes, round chubby cheeks, "
    "a joyful baby smile showing two tiny front teeth, wearing a fluffy pastel-pink princess "
    "tutu dress with delicate floral applique and a small bow at the waist, "
    "a tiny black-thread baby necklace"
)

ROLE_MAP = {
    "father":        {"label": "ధైర్యపు మహారాజు",        "concept": ""},
    "mother":        {"label": "ప్రేమ మహాసామ్రాజ్ఞి",     "concept": ""},
    "grandfather":   {"label": "కథల మహారాజు",             "concept": ""},
    "grandmother":   {"label": "ఆశీర్వాదాల మహారాణి",       "concept": ""},
    "peddananna":    {"label": "రాజ్య సంరక్షక మహారాజు",   "concept": ""},
    "peddamma":      {"label": "వాత్సల్య మహారాణి",         "concept": ""},
    "chinnanna":     {"label": "చాక్లెట్ నిధి సంరక్షకుడు",   "concept": ""},
    "pinni":         {"label": "ముద్దుల మాయాదేవత",         "concept": ""},
    "attha":         {"label": "పూల మాల మహారాణి",         "concept": ""},
    "mamayya":       {"label": "ఆశ్చర్యాల మామయ్య",         "concept": ""},
    "friend_male":   {"label": "ఆనంద కేరింతల వీరుడు",     "concept": ""},
    "friend_female": {"label": "నవ్వుల స్నేహ తార",         "concept": ""},
}

LOVING_TITLES = {
    "father":        ["ధైర్యపు మహారాజు", "కలల కాపలాదారు", "సింహాసన రక్షకుడు"],
    "mother":        ["ప్రేమ మహాసామ్రాజ్ఞి", "ఊయల పాటల అమ్మ", "హృదయపు రాణి"],
    "grandfather":   ["కథల మహారాజు", "జ్ఞానపు తాతయ్య", "నిద్రకథల వీరుడు"],
    "grandmother":   ["ఆశీర్వాదాల మహారాణి", "ప్రేమల అమ్మమ్మ", "కథల రాణి"],
    "peddananna":    ["రాజ్య సంరక్షక మహారాజు", "పెద్ద మనసు మహారాజు", "ధీర పెద్దనాన్న"],
    "peddamma":      ["వాత్సల్య మహారాణి", "పెద్ద ప్రేమ మహారాణి", "ఆదరణ దేవత"],
    "chinnanna":     ["చాక్లెట్ నిధి సంరక్షకుడు", "నవ్వుల చిన్నాన్న", "ఆశ్చర్యాల వీరుడు"],
    "pinni":         ["ముద్దుల మాయాదేవత", "చిరునవ్వుల పిన్ని", "పూల మాల రాణి"],
    "attha":         ["పూల మాల మహారాణి", "ముద్దుల అత్త", "సంతోషాల దేవత"],
    "mamayya":       ["ఆశ్చర్యాల మామయ్య", "సాహస మామయ్య", "నవ్వుల మామయ్య"],
    "friend_male":   ["ఆనంద కేరింతల వీరుడు", "నవ్వుల తోడు", "ప్రేమ స్నేహితుడు"],
    "friend_female": ["నవ్వుల స్నేహ తార", "మధురిమల స్నేహితురాలు", "నవ్వుల చిన్ని తార"],
}


def _friendly_error(raw: str) -> str:
    """Translate provider errors into guest-friendly messages."""
    low = (raw or "").lower()
    if "resource_exhausted" in low or "quota" in low or "limit: 0" in low:
        return (
            "Gemini Nano Banana needs billing enabled. "
            "Top up the Emergent Universal Key OR enable Google Cloud billing on your project."
        )
    if "budget has been exceeded" in low or "budget exceeded" in low:
        return "The Emergent Universal Key is empty — please top up to continue."
    if "billing_hard_limit" in low or "billing hard limit" in low:
        return "The API key has hit its billing limit — please top up to continue."
    if "rate limit" in low or "429" in low or "too many requests" in low:
        return "The artisans are overwhelmed. Please try again in a moment."
    if "safety" in low or "blocked" in low or "policy" in low or "prohibited" in low:
        return "The portrait could not be drawn from this photo. Try a clearer selfie."
    if "no image returned" in low:
        return "The portrait did not come through. Please regenerate."
    return "The magic faltered. Please regenerate or try again."


# --- Models ---
class Guest(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    relationship: str
    role_title: str
    loving_title: Optional[str] = None
    personal_message: Optional[str] = None
    selfie_path: str
    character_path: Optional[str] = None
    status: str = "pending"
    error: Optional[str] = None
    phone: Optional[str] = None
    poster_sent_at: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class LoginPayload(BaseModel):
    password: str


class TokenResponse(BaseModel):
    token: str


# --- Auth ---
def create_token() -> str:
    payload = {
        "sub": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(days=2),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def require_admin(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    token = authorization.split(" ", 1)[1]
    try:
        jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    return True


# --- App ---
app = FastAPI(title="Anagha's Magical Kingdom")
api = APIRouter(prefix="/api")


@app.on_event("startup")
async def on_startup():
    if OFFLINE_MODE:
        logger.info("OFFLINE_MODE enabled — serving media from %s", MEDIA_DIR)
        return
    try:
        init_storage()
        logger.info("Object storage initialized.")
    except Exception as exc:  # noqa: BLE001
        logger.error("Storage init failed: %s", exc)


@app.on_event("shutdown")
async def on_shutdown():
    client.close()


# --- Routes ---
@api.get("/")
async def root():
    return {"app": "anagha-kingdom", "status": "ok"}


@api.post("/admin/login", response_model=TokenResponse)
async def admin_login(payload: LoginPayload):
    if payload.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid password")
    return TokenResponse(token=create_token())


def _serialize(doc: dict) -> dict:
    doc.pop("_id", None)
    return doc


@api.post("/guests/register")
async def register_guest(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    relationship: str = Form(...),
    selfie: UploadFile = File(...),
):
    if relationship not in ROLE_MAP:
        raise HTTPException(status_code=400, detail="Invalid relationship")
    if not selfie.content_type or not selfie.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Selfie must be an image")

    raw = await selfie.read()
    if len(raw) > 12 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 12 MB)")

    # Normalize to PNG via Pillow for OpenAI compatibility
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        # Resize for faster gen if huge
        img.thumbnail((1024, 1024))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Invalid image: {exc}")

    guest_id = str(uuid.uuid4())
    selfie_path = f"{APP_NAME}/selfies/{guest_id}.png"
    put_object(selfie_path, png_bytes, "image/png")

    role_info = ROLE_MAP.get(relationship, ROLE_MAP["friend_male"])
    guest = Guest(
        id=guest_id,
        name=name.strip(),
        relationship=relationship,
        role_title=role_info["label"],
        selfie_path=selfie_path,
        status="generating",
    )
    await db.guests.insert_one(guest.model_dump())

    background_tasks.add_task(generate_character_task, guest_id)
    return {"id": guest_id, "status": guest.status, "role_title": guest.role_title}


# --- AI Title + Message Generation (FREE via Gemini text) ---
def _fallback_title(relationship: str, name: str) -> str:
    import random as _r
    pool = LOVING_TITLES.get(relationship) or LOVING_TITLES["friend_male"]
    return _r.choice(pool)


def generate_title_and_message(name: str, relationship: str, attrs: str) -> tuple[str, str]:
    """Generate a Telugu loving title + Telugu personal message via Gemini."""
    role_label = ROLE_MAP.get(relationship, ROLE_MAP["friend_male"])["label"]
    prompt = (
        f"You write keepsake content for the 1st birthday of {PRINCESS_NAME} (అనఘ), an Indian baby girl.\n"
        f"Guest name: {name}\n"
        f"Guest relationship to Anagha: {role_label} (English key: {relationship})\n\n"
        "Output STRICT JSON only — no markdown, no code fences. Two fields, BOTH in Telugu (తెలుగు script):\n"
        '{\n'
        '  "title": "<a short 3-5 word loving whimsical Telugu title for this guest. Examples: '
        '\'చాక్లెట్ నిధి సంరక్షకుడు\', \'నవ్వుల రాజు\', \'ఆశీర్వాదాల మహారాణి\'>",\n'
        '  "message": "<a 2-sentence heartfelt thank-you message FROM Anagha (1 year old) TO this guest, '
        'in TELUGU script. Address them by their name. Warm, innocent, uniquely personal.>"\n'
        '}\n'
    )
    try:
        resp = genai_client.models.generate_content(model=TEXT_MODEL, contents=[prompt])
        text = (resp.text or "").strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.lower().startswith("json"):
                text = text[4:].strip()
        import json as _json
        data = _json.loads(text)
        title = str(data.get("title", "")).strip()[:80] or _fallback_title(relationship, name)
        message = str(data.get("message", "")).strip()[:400] or _fallback_message(name)
        return title, message
    except Exception as exc:  # noqa: BLE001
        logger.warning("Title/message generation fell back: %s", str(exc)[:120])
        return _fallback_title(relationship, name), _fallback_message(name)


def _fallback_message(name: str) -> str:
    return (
        f"ప్రియమైన {name}, నా మొదటి పుట్టినరోజు వేడుకలో పాల్గొన్నందుకు చాలా ధన్యవాదాలు. "
        "మీ ప్రేమ నా ప్రపంచాన్ని మరింత అందంగా చేస్తోంది."
    )


VISION_DESCRIBE_PROMPT = (
    "Describe ONLY the human in this photo for a photographer creating a realistic portrait. "
    "Output ONE concise sentence (<=35 words) covering: perceived gender, approximate age range, "
    "hair color, hair length/style, skin tone, facial structure (round, oval, etc.), eye shape and color if visible, "
    "and 1-2 distinctive features (e.g., glasses, beard, mustache, freckles, dimples). "
    "Do NOT describe clothing or background. "
    "If no person is clearly visible, reply with exactly: NO_PERSON"
)


def describe_selfie(selfie_bytes: bytes) -> str:
    """Use FREE Gemini 2.5 Flash vision to extract attributes from the selfie.
    Bulletproof — always returns a string, never raises."""
    import time as _time

    try:
        pil_img = Image.open(io.BytesIO(selfie_bytes))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not open selfie for vision: %s", exc)
        return "a person with warm welcoming features"

    last_err: Optional[str] = None
    for attempt in range(5):
        try:
            resp = genai_client.models.generate_content(
                model=VISION_MODEL,
                contents=[VISION_DESCRIBE_PROMPT, pil_img],
            )
            text = (resp.text or "").strip()
            if not text or "NO_PERSON" in text.upper():
                return "a person with friendly features"
            return text[:240]
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
            logger.warning("Gemini vision attempt %s failed: %s", attempt + 1, last_err[:120])
            # 503/429 hint — back off longer
            if "503" in last_err or "429" in last_err or "RESOURCE_EXHAUSTED" in last_err:
                _time.sleep(4.0 * (attempt + 1))
            else:
                _time.sleep(1.5 * (attempt + 1))
    logger.warning("Gemini vision failed after 5 retries, using generic description")
    return "a person with warm welcoming features"


def generate_portrait_image(prompt: str, seed: int) -> bytes:
    """FREE Pollinations Flux text-to-image (no auth, unlimited).
    Generates a luxury-photograph-style portrait from a richly descriptive prompt
    that includes both the guest's attributes and Anagha's description."""
    import time as _time
    import urllib.parse

    enc = urllib.parse.quote(prompt, safe="")
    last_err = ""
    for attempt in range(3):
        try:
            url = (
                f"{POLLINATIONS_URL}/{enc}"
                f"?model={IMAGE_GEN_MODEL}&nologo=true&width=1024&height=1024"
                f"&seed={seed + attempt * 17}&enhance=true"
            )
            r = requests.get(url, timeout=180)
            if r.status_code == 200 and len(r.content) > 5000:
                return r.content
            last_err = f"HTTP {r.status_code}: {r.text[:200]}"
            logger.warning("Pollinations attempt %s failed: %s", attempt + 1, last_err)
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
            logger.warning("Pollinations attempt %s exception: %s", attempt + 1, last_err[:120])
        _time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Image generation error: {last_err}")


async def _increment_daily_usage() -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    res = await db.usage.find_one_and_update(
        {"_id": today},
        {"$inc": {"count": 1}},
        upsert=True,
        return_document=True,
    )
    return res["count"] if res else 1


async def generate_character_task(guest_id: str):
    """Avatar mode: NO AI image generation.
    The guest's cropped selfie IS their avatar face.
    We immediately mark ready and reuse selfie_path as character_path,
    plus generate a loving Telugu title + message via Gemini text (free)."""
    try:
        doc = await db.guests.find_one({"id": guest_id})
        if not doc:
            return
        if OFFLINE_MODE:
            # No internet: skip AI and use fallback title/message (admin letter wins).
            admin_letter = await db.love_letters.find_one({"_id": doc["relationship"]})
            message = _fallback_message(doc["name"])
            if admin_letter and admin_letter.get("message"):
                message = admin_letter["message"].replace("{name}", doc["name"])
            await db.guests.update_one(
                {"id": guest_id},
                {"$set": {
                    "character_path": doc["selfie_path"],
                    "loving_title": _fallback_title(doc["relationship"], doc["name"]),
                    "personal_message": message,
                    "status": "ready",
                    "error": None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }},
            )
            return
        selfie_bytes, _ = get_object(doc["selfie_path"])
        attrs = describe_selfie(selfie_bytes)

        # If admin has saved a love letter template for this role, use it
        # (replaces AI-generated message). Supports {name} placeholder.
        admin_letter = await db.love_letters.find_one({"_id": doc["relationship"]})

        def _text() -> tuple[str, str]:
            t, m = generate_title_and_message(doc["name"], doc["relationship"], attrs)
            if admin_letter and admin_letter.get("message"):
                m = admin_letter["message"].replace("{name}", doc["name"])
            return t, m

        title, message = await asyncio.wait_for(asyncio.to_thread(_text), timeout=60)
        await _increment_daily_usage()

        await db.guests.update_one(
            {"id": guest_id},
            {"$set": {
                "character_path": doc["selfie_path"],
                "loving_title": title,
                "personal_message": message,
                "status": "ready",
                "error": None,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }},
        )
        logger.info("Avatar ready for guest %s — title: %s", guest_id, title)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Avatar setup failed for %s", guest_id)
        # Still mark ready with fallback content — face is the priority
        doc = await db.guests.find_one({"id": guest_id})
        if doc:
            await db.guests.update_one(
                {"id": guest_id},
                {"$set": {
                    "character_path": doc["selfie_path"],
                    "loving_title": _fallback_title(doc["relationship"], doc["name"]),
                    "personal_message": _fallback_message(doc["name"]),
                    "status": "ready",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }},
            )


@api.get("/guests/{guest_id}")
async def get_guest(guest_id: str):
    doc = await db.guests.find_one({"id": guest_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    return _serialize(doc)


@api.get("/guests")
async def list_guests(status: Optional[str] = None, limit: int = 200):
    query: dict = {}
    if status:
        query["status"] = status
    docs = await db.guests.find(query).sort("created_at", -1).to_list(limit)
    # Only expose approved / ready for public gallery — admin uses /admin/guests
    return [_serialize(d) for d in docs]


@api.get("/gallery")
async def public_gallery(limit: int = 200):
    """Public gallery: all visible guests (ready or approved). The Royal Dance Floor needs
    immediate visibility — admin approval is post-event curation, not a live gate."""
    docs = await db.guests.find({"status": {"$in": ["ready", "approved"]}}).sort("created_at", -1).to_list(limit)
    return [_serialize(d) for d in docs]


@api.get("/admin/guests", dependencies=[Depends(require_admin)])
async def admin_list(limit: int = 500):
    docs = await db.guests.find({}).sort("created_at", -1).to_list(limit)
    return [_serialize(d) for d in docs]


@api.patch("/admin/guests/{guest_id}/approve", dependencies=[Depends(require_admin)])
async def approve(guest_id: str):
    res = await db.guests.update_one(
        {"id": guest_id, "status": {"$in": ["ready", "rejected"]}},
        {"$set": {"status": "approved", "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    if not res.matched_count:
        raise HTTPException(status_code=400, detail="Cannot approve in current state")
    return {"ok": True}


@api.patch("/admin/guests/{guest_id}/reject", dependencies=[Depends(require_admin)])
async def reject(guest_id: str):
    res = await db.guests.update_one(
        {"id": guest_id},
        {"$set": {"status": "rejected", "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


@api.post("/admin/guests/{guest_id}/regenerate", dependencies=[Depends(require_admin)])
async def regenerate(guest_id: str, background_tasks: BackgroundTasks):
    doc = await db.guests.find_one({"id": guest_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    await db.guests.update_one(
        {"id": guest_id},
        {"$set": {"status": "generating", "error": None, "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    background_tasks.add_task(generate_character_task, guest_id)
    return {"ok": True}


@api.delete("/admin/guests/{guest_id}", dependencies=[Depends(require_admin)])
async def delete_guest(guest_id: str):
    res = await db.guests.delete_one({"id": guest_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ---------------- Phone / WhatsApp send tracking ----------------
class PhonePayload(BaseModel):
    phone: Optional[str] = None  # e.g. "+919876543210" or "9876543210"


@api.patch("/admin/guests/{guest_id}/phone", dependencies=[Depends(require_admin)])
async def update_guest_phone(guest_id: str, payload: PhonePayload):
    phone = (payload.phone or "").strip() or None
    res = await db.guests.update_one(
        {"id": guest_id},
        {"$set": {"phone": phone, "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"id": guest_id, "phone": phone}


class MarkSentPayload(BaseModel):
    sent: bool = True


@api.patch("/admin/guests/{guest_id}/mark-sent", dependencies=[Depends(require_admin)])
async def mark_poster_sent(guest_id: str, payload: MarkSentPayload):
    new_val = datetime.now(timezone.utc).isoformat() if payload.sent else None
    res = await db.guests.update_one(
        {"id": guest_id},
        {"$set": {"poster_sent_at": new_val, "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"id": guest_id, "poster_sent_at": new_val}


# Public poster payload — exposes only the fields the poster page needs.
@api.get("/poster/{guest_id}")
async def get_poster_data(guest_id: str):
    g = await db.guests.find_one({"id": guest_id})
    if not g:
        raise HTTPException(status_code=404, detail="Not found")
    return {
        "id": g["id"],
        "name": g.get("name"),
        "relationship": g.get("relationship"),
        "role_title": g.get("role_title"),
        "loving_title": g.get("loving_title"),
        "personal_message": g.get("personal_message"),
        "selfie_path": g.get("selfie_path"),
        "character_path": g.get("character_path"),
        "status": g.get("status"),
    }


@api.get("/files/{file_path:path}")
async def serve_file(file_path: str, download: int = 0, name: Optional[str] = None):
    """Serve images from object storage. Public — these are party photos meant to be shared."""
    if not file_path.startswith(f"{APP_NAME}/"):
        raise HTTPException(status_code=400, detail="Invalid path")
    try:
        data, ctype = get_object(file_path)
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response else 500
        raise HTTPException(status_code=status, detail="File not found")
    headers = {"Cache-Control": "public, max-age=86400"}
    if download:
        ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else "jpg"
        safe = "".join(ch for ch in (name or "photo") if ch.isalnum() or ch in "-_ ").strip() or "photo"
        headers["Content-Disposition"] = f'attachment; filename="{safe}.{ext}"'
    return Response(content=data, media_type=ctype, headers=headers)


@api.get("/love-letters")
async def list_love_letters():
    """Public: returns dict of {role: message} for admin-curated templates."""
    docs = await db.love_letters.find({}).to_list(50)
    return {d["_id"]: d.get("message", "") for d in docs}


class LoveLetter(BaseModel):
    role: str
    message: str


@api.put("/admin/love-letters", dependencies=[Depends(require_admin)])
async def save_love_letter(payload: LoveLetter):
    if payload.role not in ROLE_MAP:
        raise HTTPException(status_code=400, detail="Invalid role")
    await db.love_letters.update_one(
        {"_id": payload.role},
        {"$set": {"message": payload.message, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    # Propagate to existing guests of this role so projector + reveal show fresh message live
    if payload.message:
        async for g in db.guests.find({"relationship": payload.role}):
            fresh = payload.message.replace("{name}", g.get("name", ""))
            await db.guests.update_one(
                {"id": g["id"]},
                {"$set": {
                    "personal_message": fresh,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }},
            )
    return {"ok": True}


@api.delete("/admin/love-letters/{role}", dependencies=[Depends(require_admin)])
async def delete_love_letter(role: str):
    await db.love_letters.delete_one({"_id": role})
    return {"ok": True}


@api.get("/kingdom/info")
async def kingdom_info():
    return {
        "app_name": "అనఘ రాజ్యం",
        "app_name_en": "Anagha's Kingdom",
        "tagline": "మా చిన్నారి... మా ప్రపంచం",
        "princess_name": PRINCESS_NAME,
        "princess_name_te": "అనఘ",
        "occasion": "మొదటి పుట్టినరోజు",
        "princess_image": PRINCESS_IMAGE_PATH,
    }


@api.get("/kingdom/stats")
async def stats():
    total = await db.guests.count_documents({})
    approved = await db.guests.count_documents({"status": "approved"})
    ready = await db.guests.count_documents({"status": "ready"})
    generating = await db.guests.count_documents({"status": "generating"})
    failed = await db.guests.count_documents({"status": "failed"})
    today = datetime.now(timezone.utc).date().isoformat()
    usage_doc = await db.usage.find_one({"_id": today})
    used_today = usage_doc.get("count", 0) if usage_doc else 0
    return {
        "total": total,
        "approved": approved,
        "ready": ready,
        "generating": generating,
        "failed": failed,
        "daily": {
            "used": used_today,
            "limit": DAILY_FREE_LIMIT,
            "remaining": max(DAILY_FREE_LIMIT - used_today, 0),
        },
    }


@api.get("/roles")
async def roles():
    return [{"key": k, "title": v["label"]} for k, v in ROLE_MAP.items()]


# ---------------- Music playlist (admin uploads MP3s; dance floor plays through them) ----------------
@api.post("/admin/music", dependencies=[Depends(require_admin)])
async def upload_music(file: UploadFile = File(...)):
    if not file.content_type or "audio" not in file.content_type and not file.filename.lower().endswith((".mp3", ".m4a", ".ogg", ".wav")):
        raise HTTPException(status_code=400, detail="Only audio files allowed")
    raw = await file.read()
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 25 MB)")
    track_id = str(uuid.uuid4())
    safe_name = file.filename or "track.mp3"
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else "mp3"
    path = f"{APP_NAME}/music/{track_id}.{ext}"
    put_object(path, raw, file.content_type or "audio/mpeg")
    doc = {
        "id": track_id,
        "name": safe_name,
        "path": path,
        "size": len(raw),
        "content_type": file.content_type or "audio/mpeg",
        # Per-slot selection. `selected` is kept as a legacy alias for dance_floor.
        "for_director": True,
        "for_dance_floor": True,
        "selected": True,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.music.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/music")
async def list_music():
    docs = await db.music.find({}).sort("uploaded_at", 1).to_list(100)
    out = []
    for d in docs:
        # Backfill — older docs only had `selected`; treat that as both slots.
        legacy = bool(d.get("selected", True))
        for_director = bool(d.get("for_director", legacy))
        for_dance = bool(d.get("for_dance_floor", legacy))
        out.append({
            "id": d["id"],
            "name": d.get("name", "track"),
            "path": d["path"],
            "selected": for_dance,         # legacy field — dance floor playback
            "for_director": for_director,  # plays on /director sky-of-stars
            "for_dance_floor": for_dance,  # plays on /dance
            "uploaded_at": d.get("uploaded_at"),
        })
    return out


class MusicSelect(BaseModel):
    selected: Optional[bool] = None
    for_director: Optional[bool] = None
    for_dance_floor: Optional[bool] = None


@api.patch("/admin/music/{track_id}", dependencies=[Depends(require_admin)])
async def update_music(track_id: str, payload: MusicSelect):
    update = {}
    if payload.for_director is not None:
        update["for_director"] = payload.for_director
    if payload.for_dance_floor is not None:
        update["for_dance_floor"] = payload.for_dance_floor
        # keep legacy alias in sync
        update["selected"] = payload.for_dance_floor
    if payload.selected is not None and payload.for_dance_floor is None:
        update["selected"] = payload.selected
        update["for_dance_floor"] = payload.selected
    if not update:
        raise HTTPException(status_code=400, detail="No fields to update")
    res = await db.music.update_one({"id": track_id}, {"$set": update})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True, **update}


@api.delete("/admin/music/{track_id}", dependencies=[Depends(require_admin)])
async def delete_music(track_id: str):
    res = await db.music.delete_one({"id": track_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ---------------- YouTube background music per Director scene ------------
VALID_YT_SCENES = {"pre", "anticipation", "sky", "memories", "cake_prep", "cake_celebrate", "dinner", "farewell"}


def _extract_yt_id(url: str) -> Optional[str]:
    """Return the YouTube video id from any common URL form. None if invalid."""
    if not url:
        return None
    import re
    patterns = [
        r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/shorts/)([A-Za-z0-9_-]{11})",
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    return None


class YtTrackPayload(BaseModel):
    scene: str
    url: str


@api.get("/director/youtube")
async def list_yt_tracks():
    """Public: list all YouTube tracks grouped by scene, for the Director player."""
    docs = await db.director_yt.find({}).sort("added_at", 1).to_list(200)
    out = []
    for d in docs:
        out.append({
            "id": d["id"],
            "scene": d.get("scene"),
            "url": d.get("url"),
            "video_id": d.get("video_id"),
            "title": d.get("title") or d.get("url"),
            "added_at": d.get("added_at"),
        })
    return out


@api.post("/admin/director/youtube", dependencies=[Depends(require_admin)])
async def add_yt_track(payload: YtTrackPayload):
    if payload.scene not in VALID_YT_SCENES:
        raise HTTPException(status_code=400, detail=f"Invalid scene. Allowed: {sorted(VALID_YT_SCENES)}")
    vid = _extract_yt_id(payload.url)
    if not vid:
        raise HTTPException(status_code=400, detail="Could not parse a YouTube video id from that URL")
    track_id = str(uuid.uuid4())
    doc = {
        "id": track_id,
        "scene": payload.scene,
        "url": payload.url,
        "video_id": vid,
        "title": payload.url,
        "added_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.director_yt.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.delete("/admin/director/youtube/{track_id}", dependencies=[Depends(require_admin)])
async def delete_yt_track(track_id: str):
    res = await db.director_yt.delete_one({"id": track_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ---------------- Memory Photos (admin uploads Anagha photos for slideshow) ----------------
@api.post("/admin/photos", dependencies=[Depends(require_admin)])
async def upload_photo(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files allowed")
    raw = await file.read()
    photo_id = str(uuid.uuid4())
    safe_name = file.filename or "photo.jpg"
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else "jpg"
    path = f"{APP_NAME}/memories/{photo_id}.{ext}"
    put_object(path, raw, file.content_type or "image/jpeg")
    doc = {
        "id": photo_id,
        "name": safe_name,
        "path": path,
        "size": len(raw),
        "content_type": file.content_type or "image/jpeg",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.memory_photos.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/photos")
async def list_photos():
    docs = await db.memory_photos.find({}).sort("uploaded_at", 1).to_list(500)
    return [{"id": d["id"], "name": d.get("name", "photo"), "path": d["path"], "uploaded_at": d.get("uploaded_at")} for d in docs]


@api.delete("/admin/photos/{photo_id}", dependencies=[Depends(require_admin)])
async def delete_photo(photo_id: str):
    res = await db.memory_photos.delete_one({"id": photo_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


@api.post("/admin/photos/{photo_id}/feature", dependencies=[Depends(require_admin)])
async def feature_photo(photo_id: str):
    """Admin clicked a memory photo — show it on the slideshow screen immediately."""
    doc = await db.memory_photos.find_one({"id": photo_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    now_iso = datetime.now(timezone.utc).isoformat()
    await db.event_state.update_one(
        {"_id": "featured_photo"},
        {"$set": {"photo_id": photo_id, "featured_at": now_iso}},
        upsert=True,
    )
    return {"photo_id": photo_id, "featured_at": now_iso}


@api.get("/photos/featured")
async def get_featured_photo():
    doc = await db.event_state.find_one({"_id": "featured_photo"})
    if not doc:
        return {"photo_id": None, "featured_at": None}
    return {"photo_id": doc.get("photo_id"), "featured_at": doc.get("featured_at")}


# ---------------- WhatsApp broadcast (admin's own contacts + one custom message) ----------------
class WaMessagePayload(BaseModel):
    message: str


class WaContactPayload(BaseModel):
    name: str = ""
    phone: str


def _normalize_phone(p: str) -> str:
    digits = "".join(ch for ch in p if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    return digits


@api.get("/admin/whatsapp/message", dependencies=[Depends(require_admin)])
async def get_wa_message():
    doc = await db.wa_broadcast.find_one({"_id": "message"})
    return {"message": (doc or {}).get("message", "")}


@api.put("/admin/whatsapp/message", dependencies=[Depends(require_admin)])
async def save_wa_message(payload: WaMessagePayload):
    msg = payload.message.strip()[:2000]
    await db.wa_broadcast.update_one(
        {"_id": "message"},
        {"$set": {"message": msg, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return {"message": msg}


@api.delete("/admin/whatsapp/message", dependencies=[Depends(require_admin)])
async def delete_wa_message():
    await db.wa_broadcast.delete_one({"_id": "message"})
    return {"ok": True}


@api.get("/admin/whatsapp/contacts", dependencies=[Depends(require_admin)])
async def list_wa_contacts():
    docs = await db.wa_contacts.find({}).sort("created_at", 1).to_list(500)
    return [{"id": d["id"], "name": d.get("name", ""), "phone": d["phone"]} for d in docs]


@api.post("/admin/whatsapp/contacts", dependencies=[Depends(require_admin)])
async def add_wa_contact(payload: WaContactPayload):
    phone = _normalize_phone(payload.phone)
    if len(phone) < 10:
        raise HTTPException(status_code=400, detail="Enter a valid phone number (10+ digits)")
    if await db.wa_contacts.find_one({"phone": phone}):
        raise HTTPException(status_code=400, detail="This number is already in the list")
    doc = {
        "id": str(uuid.uuid4()),
        "name": payload.name.strip()[:80],
        "phone": phone,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.wa_contacts.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.delete("/admin/whatsapp/contacts/{contact_id}", dependencies=[Depends(require_admin)])
async def delete_wa_contact(contact_id: str):
    res = await db.wa_contacts.delete_one({"id": contact_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ---------------- Guest photo shares (admin uploads → public share link → WhatsApp) ----------------
DEFAULT_SHARE_MESSAGE = (
    "ప్రియమైన {name} గారు,\n\n"
    "అనఘ మొదటి పుట్టినరోజు వేడుకలోని మీ అందమైన ఫోటోలు ఇక్కడ ఉన్నాయి. "
    "లింక్ తెరిచి చూడండి, డౌన్‌లోడ్ చేసుకోండి:\n{link}\n\n"
    "ప్రేమతో,\n- రామ్ & ప్రజ్వల"
)


@api.get("/admin/shares/message", dependencies=[Depends(require_admin)])
async def get_share_message():
    doc = await db.wa_broadcast.find_one({"_id": "share_message"})
    return {"message": (doc or {}).get("message") or DEFAULT_SHARE_MESSAGE, "default": DEFAULT_SHARE_MESSAGE}


@api.put("/admin/shares/message", dependencies=[Depends(require_admin)])
async def save_share_message(payload: WaMessagePayload):
    msg = payload.message.strip()[:2000]
    await db.wa_broadcast.update_one(
        {"_id": "share_message"},
        {"$set": {"message": msg, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return {"message": msg or DEFAULT_SHARE_MESSAGE}


@api.post("/admin/shares", dependencies=[Depends(require_admin)])
async def create_share(guest_name: str = Form(...), files: List[UploadFile] = File(...)):
    guest_name = guest_name.strip()[:80]
    if not guest_name:
        raise HTTPException(status_code=400, detail="Guest name is required")
    if not files:
        raise HTTPException(status_code=400, detail="Pick at least one photo")
    if len(files) > 15:
        raise HTTPException(status_code=400, detail="Max 15 photos per share")
    share_id = str(uuid.uuid4())
    paths = []
    for i, f in enumerate(files):
        if not f.content_type or not f.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Only image files allowed")
        raw = await f.read()
        ext = (f.filename or "photo.jpg").rsplit(".", 1)[-1].lower() if "." in (f.filename or "") else "jpg"
        path = f"{APP_NAME}/shares/{share_id}/{i}.{ext}"
        put_object(path, raw, f.content_type or "image/jpeg")
        paths.append(path)
    doc = {
        "id": share_id,
        "guest_name": guest_name,
        "photos": paths,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.photo_shares.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/admin/shares", dependencies=[Depends(require_admin)])
async def list_shares():
    docs = await db.photo_shares.find({}).sort("created_at", -1).to_list(500)
    return [{"id": d["id"], "guest_name": d["guest_name"], "photos": d["photos"], "created_at": d.get("created_at")} for d in docs]


@api.delete("/admin/shares/{share_id}", dependencies=[Depends(require_admin)])
async def delete_share(share_id: str):
    res = await db.photo_shares.delete_one({"id": share_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


@api.get("/shares/{share_id}")
async def get_share(share_id: str):
    doc = await db.photo_shares.find_one({"id": share_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Share not found")
    return {"id": doc["id"], "guest_name": doc["guest_name"], "photos": doc["photos"]}


# ---------------- Event Schedule (admin-editable phase timings) ----------------
# Defaults: 25 Aug 2026 IST (UTC+5:30) → store as ISO strings.
EVENT_DEFAULTS = {
    "start":  "2026-08-25T14:00:00Z",  # 7:30 PM IST
    "cake":   "2026-08-25T15:30:00Z",  # 9:00 PM IST
    "dinner": "2026-08-25T16:00:00Z",  # 9:30 PM IST
    "end":    "2026-08-25T17:00:00Z",  # 10:30 PM IST
}


class EventConfig(BaseModel):
    start: str
    cake: str
    dinner: str
    end: str


@api.get("/event/config")
async def get_event_config():
    doc = await db.event_config.find_one({"_id": "schedule"})
    if not doc:
        return EVENT_DEFAULTS
    return {k: doc.get(k, EVENT_DEFAULTS[k]) for k in EVENT_DEFAULTS}


@api.put("/admin/event/config", dependencies=[Depends(require_admin)])
async def save_event_config(payload: EventConfig):
    data = payload.model_dump()
    parsed = {}
    for k, v in data.items():
        try:
            parsed[k] = datetime.fromisoformat(v.replace("Z", "+00:00"))
        except Exception:
            raise HTTPException(status_code=400, detail=f"Invalid datetime for {k}: {v}")
    if not (parsed["start"] < parsed["cake"] < parsed["dinner"] <= parsed["end"]):
        raise HTTPException(
            status_code=400,
            detail="Schedule must be ordered: start < cake < dinner ≤ end",
        )
    await db.event_config.update_one(
        {"_id": "schedule"},
        {"$set": {**data, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return data


# ---------------- Director Event State (admin-controlled phases) ----------------
# Phases:
#   "auto"          → director follows time-based schedule (default)
#   "cake_prep"     → admin pressed Start Cake Cutting → buildup
#   "cake_celebrate"→ celebration fireworks (auto-advanced from cake_prep after ~90s)
#   "dancing"       → dance floor (auto-advanced from cake_celebrate after ~60s)
#   "dinner"        → admin pressed Start Dinner → Anagha's messages loop
#   "farewell"      → forced final cinematic
VALID_PHASES = {"auto", "show_running", "cake_prep", "cake_celebrate", "dancing", "dinner", "farewell", "memories_show"}


@api.get("/event/state")
async def get_event_state():
    doc = await db.event_state.find_one({"_id": "current"})
    if not doc:
        return {"phase": "auto", "phase_started_at": None}
    return {"phase": doc.get("phase", "auto"), "phase_started_at": doc.get("phase_started_at")}


class EventStatePayload(BaseModel):
    phase: str


@api.post("/admin/event/state", dependencies=[Depends(require_admin)])
async def set_event_state(payload: EventStatePayload):
    if payload.phase not in VALID_PHASES:
        raise HTTPException(status_code=400, detail=f"Invalid phase. Allowed: {sorted(VALID_PHASES)}")
    now_iso = datetime.now(timezone.utc).isoformat()
    await db.event_state.update_one(
        {"_id": "current"},
        {"$set": {"phase": payload.phase, "phase_started_at": now_iso}},
        upsert=True,
    )
    return {"phase": payload.phase, "phase_started_at": now_iso}


@api.post("/admin/offline/sync", dependencies=[Depends(require_admin)])
async def offline_media_sync():
    """Download every referenced media object into backend/media so the app
    can later run fully offline at the venue (OFFLINE_MODE=1)."""
    paths = {PRINCESS_IMAGE_PATH}
    async for g in db.guests.find({}, {"selfie_path": 1, "character_path": 1}):
        for f in ("selfie_path", "character_path"):
            if g.get(f):
                paths.add(g[f])
    async for d in db.music.find({}, {"path": 1}):
        if d.get("path"):
            paths.add(d["path"])
    async for d in db.memory_photos.find({}, {"path": 1}):
        if d.get("path"):
            paths.add(d["path"])

    def _pull() -> dict:
        downloaded, already_local, failed = 0, 0, []
        for p in sorted(paths):
            if (MEDIA_DIR / p).is_file():
                already_local += 1
                continue
            try:
                get_object(p)  # caches to MEDIA_DIR
                downloaded += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning("Offline sync failed for %s: %s", p, str(exc)[:100])
                failed.append(p)
        return {
            "total": len(paths),
            "downloaded": downloaded,
            "already_local": already_local,
            "failed": failed,
        }

    return await asyncio.to_thread(_pull)


app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Self-host / offline: serve the built frontend with SPA fallback ---
BUILD_DIR = ROOT_DIR.parent / "frontend" / "build"
if (BUILD_DIR / "index.html").is_file():
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_serve(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = BUILD_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(BUILD_DIR / "index.html")

    logger.info("Serving frontend build from %s (SPA fallback enabled)", BUILD_DIR)
