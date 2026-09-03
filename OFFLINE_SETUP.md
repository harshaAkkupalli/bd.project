# 🏰 Anagha's Kingdom — Offline Venue Setup (No Internet Needed)

The whole Portal — guest registration, Dance Floor, Stars Gallery, Memories,
Director show on the LED screen — can run **without internet** using one laptop
and a WiFi hotspot.

## How it works
```
[Laptop at venue] ──runs──> backend + frontend (one server, port 8001)
        │
   WiFi hotspot (no internet required)
        │
├── Guest phones  → scan QR → http://<laptop-ip>:8001 → register with selfie
└── LED screen PC → same WiFi → http://<laptop-ip>:8001/director → the show
```
(If the LED screen is plugged directly into the laptop via HDMI, just open
`http://localhost:8001/director` on the laptop itself — even simpler.)

## What you need on the laptop (install once, at home, with internet)
1. **Python 3.10+** and **Node.js + Yarn** (Node only needed once, to build).
2. **MongoDB Community Server** (free) — must be running locally.
3. This project folder (download the code from Emergent → "Save to GitHub" or code download).

## One-time preparation (WITH internet, before the event)
1. `cd backend && pip install -r requirements.txt`
2. In `backend/.env` set `MONGO_URL=mongodb://localhost:27017` (local Mongo).
3. Open the **Admin panel → Offline Venue Kit → "Prepare Offline Media"**.
   This downloads every guest selfie, memory photo, music track and Anagha's
   portrait into `backend/media/`. Re-run it any time — it only fetches new files.
4. Build the frontend once: `cd frontend && REACT_APP_BACKEND_URL= yarn build`
   (empty backend URL = the app talks to whatever address it is opened from).

## At the venue (NO internet)
1. Start a **WiFi hotspot** — either the laptop's own hotspot
   (Windows: Settings → Network → Mobile hotspot) or any router (internet not needed).
2. Run: `./run_offline.sh`  — or manually:
   ```
   cd backend
   OFFLINE_MODE=1 python3 -m uvicorn server:app --host 0.0.0.0 --port 8001
   ```
   On Windows (PowerShell):
   ```
   cd backend
   $env:OFFLINE_MODE="1"; python -m uvicorn server:app --host 0.0.0.0 --port 8001
   ```
3. Find the laptop's IP on the hotspot (e.g. `192.168.137.1`) —
   Windows: `ipconfig`, Mac/Linux: `ifconfig` / `hostname -I`.
4. Open `http://<laptop-ip>:8001/admin` → the **Kingdom Invitation QR**
   automatically encodes this local address. Download and print/display it.
5. Guests: join the hotspot WiFi → scan QR → register. ✅
6. LED screen: open `http://<laptop-ip>:8001/director` → Tap to Begin the Show. ✅

## What changes in OFFLINE_MODE
| Feature | Offline behaviour |
|---|---|
| Registration + selfie upload | ✅ Works — photos saved to `backend/media/` on the laptop |
| Dance Floor / Stars / Memories / Director | ✅ Works fully |
| Telugu loving titles & messages | ✅ Uses the beautiful built-in Telugu templates (AI is skipped). Admin Love Letters are still applied |
| Selfie background removal | ⏭ Skipped automatically — the plain cropped selfie is used |
| YouTube background music | ❌ Silent (YouTube needs internet). Upload MP3s instead if you want offline music |
| Fonts / icons / images | ✅ All bundled into the app — no CDN needed |

## Tips
- Test the full flow at home first: hotspot + your phone + the laptop.
- Keep the laptop plugged in and disable sleep/screen-lock.
- Anything uploaded offline stays in `backend/media/` — it is safe and permanent.
