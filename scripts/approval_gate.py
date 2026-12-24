#!/usr/bin/env python3
"""
BOSCONO LOOK — 발행 승인 게이트

새 룩은 사용자 승인 기록(publish_approval)이 있어야 사이트 배포와 SNS 발행이 된다.
승인은 그 시점의 이미지와 문구에 묶이므로, 승인 뒤 내용이 바뀌면 다시 승인받아야 한다.

    python scripts/approval_gate.py check             # 미승인 룩이 있으면 종료 코드 1
    python scripts/approval_gate.py approve <look_id> # 사용자가 승인한 뒤에만 실행
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKS_JSON_PATH = REPO_ROOT / "data" / "looks.json"

# 게이트 도입(2026-12-24) 전에 이미 공개된 룩
LEGACY_IDS = {
    "l01", "l02", "l03", "l04", "l05", "l06", "l07", "l08",
    "g08-7724", "g04-7708", "g05-7720", "g02-7673", "g03-7672", "g06-7712", "g01-7706", "g07-7546", "g01-7378",
    "g01-7378-x", "g07-7546-x", "g02-7673-x", "g04-7708-x", "g03-7672-x", "g03-7672-w",
}
# 발행 과정에서 봇이 바꾸는 값이라 승인 대상 내용이 아니다. 영상은 video_sync.approved 로 따로 승인한다.
STATE_KEYS = {"publish_approval", "ig_sync", "fb_sync", "threads_sync", "video_sync", "is_latest_drop"}


def content_digest(item: dict, root: Path = REPO_ROOT) -> str:
    content = {k: v for k, v in item.items() if k not in STATE_KEYS}
    digest = hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    for rel in [item.get("image"), *(item.get("carousel_images") or [])]:
        if rel:
            path = root / rel
            digest.update(path.read_bytes() if path.exists() else b"missing")
    return digest.hexdigest()


def is_approved(item: dict, root: Path = REPO_ROOT) -> bool:
    if item.get("id") in LEGACY_IDS:
        return True
    approval = item.get("publish_approval") or {}
    return approval.get("approved") is True and approval.get("digest") == content_digest(item, root)


def main(argv: list) -> int:
    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    looks = payload["looks"]
    if argv == ["check"]:
        blocked = [it.get("id") for it in looks if not is_approved(it)]
        for look_id in blocked:
            print(f"::error title=approval-gate::{look_id} 미승인 또는 승인 후 변경됨")
        print(f"승인 확인: 전체 {len(looks)}개, 차단 {len(blocked)}개")
        return 1 if blocked else 0
    if len(argv) == 2 and argv[0] == "approve":
        item = next((it for it in looks if it.get("id") == argv[1]), None)
        if item is None:
            print(f"룩을 찾을 수 없음: {argv[1]}")
            return 1
        item["publish_approval"] = {"approved": True, "digest": content_digest(item),
                                    "approved_at": datetime.now(timezone.utc).isoformat()}
        LOOKS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"승인 기록: {argv[1]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
