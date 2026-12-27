import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("sync_video_channels", ROOT / "scripts" / "sync_video_channels.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_explicit_tiktok_clean_path():
    item = {"id": "g05-7720", "video_sync": {"tiktok_video_path": "/assets/videos/tiktok/g05-7720.mp4"}}
    assert mod.tiktok_clean_video_path(item) == "assets/videos/tiktok/g05-7720.mp4"


def test_no_fallback_to_text_video():
    item = {"id": "missing-look", "video_sync": {"video_path": "assets/videos/missing-look.mp4"}}
    assert mod.tiktok_clean_video_path(item) is None
