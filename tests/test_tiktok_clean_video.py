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


def test_build_tiktok_caption_matches_muse_short_format():
    item = {
        "id": "g05-7720",
        "product_name": "[B라벨] 솔로점퍼자켓",
        "headline": "허리를 베어내면\n상체가 건축이 된다.",
        "grammar_code": "G05",
        "ko_label": "절단",
        "cut_label": "CROP",
        "edition_type": "ORIGINAL_ARCHIVE",
        "ai_generated": True,
    }
    next_item = {"grammar_code": "G07", "ko_label": "종결"}
    caption = mod.build_tiktok_caption(item, next_item=next_item)
    lines = caption.splitlines()
    assert len(lines) == 5
    assert lines[0] == "허리를 베어내면 상체가 건축이 된다."
    assert lines[1] == "G05 CROP · 보스코노 룩의 여덟 문법 중 다섯 번째, 절단."
    assert lines[2] == "[B라벨] 솔로점퍼자켓 · 다음 문법은 G07 종결입니다."
    assert lines[3] == "AI로 제작한 룩 영상입니다."
    assert "#보스코노룩" in lines[4] and "#다크미니멀" in lines[4]

