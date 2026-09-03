"""Local media store used ONLY when OFFLINE_MODE=1 (venue laptop without internet).
Deployed/online instances always use Emergent Object Storage instead."""
from pathlib import Path


def save(media_dir: Path, path: str, data: bytes) -> dict:
    lp = media_dir / path
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_bytes(data)
    return {"path": path, "local": True}
