import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import approval_gate as gate  # noqa: E402


@pytest.fixture
def look(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"one")
    item = {"id": "new-1", "headline": "h", "image": "a.jpg", "carousel_images": ["a.jpg"]}
    item["publish_approval"] = {"approved": True, "digest": gate.content_digest(item, tmp_path)}
    return item, tmp_path


def test_unapproved_new_look_is_blocked():
    assert not gate.is_approved({"id": "new-1"})
    assert not gate.is_approved({"id": "new-1", "publish_approval": {"approved": True}})


def test_approval_survives_sync_state_but_not_content_changes(look):
    item, root = look
    item["ig_sync"] = {"synced": True}
    assert gate.is_approved(item, root)
    item["headline"] = "changed"
    assert not gate.is_approved(item, root)


def test_replacing_image_revokes_approval(look):
    item, root = look
    (root / "a.jpg").write_bytes(b"two")
    assert not gate.is_approved(item, root)


def test_every_look_published_before_the_gate_passes():
    looks = json.loads((ROOT / "data" / "looks.json").read_text(encoding="utf-8"))["looks"]
    assert [l["id"] for l in looks if l["id"] in gate.LEGACY_IDS and not gate.is_approved(l)] == []


@pytest.mark.parametrize("script", ["sync_to_instagram.py", "sync_video_channels.py"])
@pytest.mark.parametrize("look_id, published", [("new-1", False), ("g05-7720", True)])
def test_publishers_skip_only_unapproved_look(script, look_id, published, tmp_path):
    """실제 발행 스크립트를 임시 사본에서 --dry-run 으로 실행한다."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "data").mkdir()
    for name in ("sync_to_instagram.py", "sync_video_channels.py", "approval_gate.py"):
        (tmp_path / "scripts" / name).write_bytes((ROOT / "scripts" / name).read_bytes())
    pending = {"auto_post": True, "synced": False}
    look = {"id": look_id, "image": "assets/a.jpg", "carousel_images": ["assets/a.jpg"], "mall_url": "https://boscono.co.kr/",
            "ig_sync": pending, "fb_sync": pending, "threads_sync": pending,
            "video_sync": {"approved": True, "video_path": "assets/a.mp4", "channels": {}}}
    (tmp_path / "data" / "looks.json").write_text(json.dumps({"looks": [look]}), encoding="utf-8")
    for extra in ([], ["--look-id", look_id]):
        run = subprocess.run([sys.executable, str(tmp_path / "scripts" / script), "--dry-run", *extra],
                             capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert run.returncode == 0, run.stderr
        reached = "DRY_RUN" in run.stdout or "SKIPPED_NO_SECRET" in run.stdout
        assert reached is published, run.stdout
