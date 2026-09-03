#!/usr/bin/env bash
# Run Anagha's Kingdom fully offline on a venue laptop (Linux / Mac).
# Windows users: see OFFLINE_SETUP.md for the equivalent commands.
set -e
cd "$(dirname "$0")"

if [ ! -f frontend/build/index.html ]; then
  echo "==> Building frontend once (this step needs internet)…"
  cd frontend
  REACT_APP_BACKEND_URL= yarn build
  cd ..
fi

echo "==> Starting offline server on port 8001…"
echo "    On this laptop:   http://localhost:8001"
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -n "$IP" ] && echo "    On guest phones:  http://$IP:8001  (same WiFi/hotspot)"

cd backend
OFFLINE_MODE=1 python3 -m uvicorn server:app --host 0.0.0.0 --port 8001
