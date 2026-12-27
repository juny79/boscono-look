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


def test_build_tiktok_caption_includes_product_and_ai_disclosure():
    item = {
        "id": "g05-7737",
        "product_name": "[B라벨] 미니볼디자켓",
        "headline": "주머니를 지운 자리에 남은 기모 울의 단단한 호흡.",
        "grammar_code": "G05",
        "ko_label": "절단",
        "cut_label": "CROP",
        "edition_type": "ORIGINAL_ARCHIVE",
        "ai_generated": True,
    }
    caption = mod.build_tiktok_caption(item)
    assert '보스코노 몰(boscono.co.kr) 검색: "미니볼디자켓"' in caption
    assert "AI 가상 모델 착용 영상" in caption
    assert "#bosconolook" in caption

