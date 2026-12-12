#!/usr/bin/env python3
"""
BOSCONO LOOK Website → @boscono_look Instagram Auto-Publisher
─────────────────────────────────────────────────────────────
동작 원리:
  1. boscono-look 웹사이트의 `data/looks.json`을 읽는다.
  2. `ig_sync.auto_post == True` 이면서 아직 인스타그램에 올라가지 않은(`ig_sync.synced == False`)
     신규 아방가르드 룩 항목을 감지한다. (1회 실행당 기본 최신 미발행 1건 또는 지정 건수 발행 — 스팸 방지)
  3. GitHub Pages에 라이브 배포된 이미지 URL(`https://juny79.github.io/boscono-look/assets/...`)이
     실제 HTTP 200으로 접근 가능한지 확인한다.
  4. Meta Instagram Graph API v21.0을 호출하여 단일 이미지 또는 다중 슬라이드 캐러셀을
     `@boscono_look` 계정에 자동 게시한다.
  5. 발행 성공 시 `data/looks.json`의 해당 항목에 `synced: true`, `ig_media_id`, `synced_at`을 기록하여
     중복 발행을 영구 방지한다.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKS_JSON_PATH = REPO_ROOT / "data" / "looks.json"
PUBLIC_SITE_BASE = os.environ.get("BOSCONO_LOOK_BASE_URL", "https://juny79.github.io/boscono-look").rstrip("/")
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


def build_avantgarde_caption(item: dict) -> str:
    """웹사이트에 등록된 아방가르드 룩 메타데이터로 @boscono_look 에디토리얼 캡션을 자동 조립한다."""
    headline = item.get("headline", "").strip()
    thesis = item.get("avantgarde_thesis", "").strip()
    note = item.get("note", "").strip()
    grammar_code = item.get("grammar_code") or f"G{item.get('cut_no', '01')}"
    room_piece_no = int(item.get("room_piece_no") or 1)
    cut_label = item.get("cut_label", "CUT")
    ko_label = item.get("ko_label", "")
    product_name = item.get("product_name", "BOSCONO ARCHIVE")
    product_no = item.get("product_no", "")
    spec = item.get("spec", "")
    item_id = item.get("id", "top")

    hashtags = (
        "#bosconolook #보스코노룩 #boscono #보스코노 "
        "#avantgarde #아방가르드 #아방가르드패션 #avantgardefashion "
        "#해체주의패션 #독립디자이너 #다크미니멀 #여성의류"
    )

    room_header = f"BOSCONO LOOK — ROOM {grammar_code} / {cut_label}"
    if ko_label:
        room_header += f" ({ko_label})"
    room_header += f" · NO.{room_piece_no:02d}"

    lines = [
        headline,
        "",
        thesis,
        note,
        "",
        room_header,
        f"▪ Piece: {product_name}" + (f" (#{product_no})" if product_no else ""),
    ]
    if spec:
        lines.append(f"▪ Spec: {spec}")
    lines.extend(
        [
            f"▪ 디지털 아카이브(#{item_id}) & 공식몰 연결: @boscono_look 프로필 링크",
            "",
            hashtags,
        ]
    )
    return "\n".join(line for line in lines if line is not None)


def wait_for_public_asset(asset_url: str, retries: int = 6, delay_sec: int = 5) -> bool:
    """GitHub Pages CDN 반영 직후 이미지 URL이 공개 접근 가능한지 확인한다."""
    for attempt in range(1, retries + 1):
        try:
            req = Request(asset_url, method="HEAD", headers={"User-Agent": "BosconoLookSync/1.0"})
            with urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 400:
                    return True
        except Exception:
            pass
        if attempt < retries:
            time.sleep(delay_sec)
    return False


def graph_post(endpoint: str, params: dict) -> dict:
    data = urlencode(params).encode("utf-8")
    req = Request(endpoint, data=data, method="POST")
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def publish_item_to_instagram(item: dict, ig_account_id: str, access_token: str, dry_run: bool = False) -> dict:
    rel_images = item.get("carousel_images") or [item["image"]]
    public_urls = [
        img if img.startswith("http") else f"{PUBLIC_SITE_BASE}/{img.lstrip('/')}"
        for img in rel_images
    ]
    caption = build_avantgarde_caption(item)

    if dry_run or not (ig_account_id and access_token):
        return {
            "mode": "DRY_RUN",
            "look_id": item["id"],
            "public_image_urls": public_urls,
            "caption": caption,
            "note": "GitHub Secrets에 INSTAGRAM_ACCOUNT_ID 및 META_ACCESS_TOKEN 등록 시 자동 실발행됩니다.",
        }

    # CDN 전파 확인
    for u in public_urls:
        if not wait_for_public_asset(u):
            raise RuntimeError(f"공개 이미지 URL에 아직 접근할 수 없습니다: {u}")

    if len(public_urls) == 1:
        container = graph_post(
            f"{GRAPH_API_BASE}/{ig_account_id}/media",
            {
                "image_url": public_urls[0],
                "caption": caption,
                "access_token": access_token,
            },
        )
        creation_id = container["id"]
    else:
        child_ids = []
        for u in public_urls[:10]:
            child = graph_post(
                f"{GRAPH_API_BASE}/{ig_account_id}/media",
                {
                    "image_url": u,
                    "is_carousel_item": "true",
                    "access_token": access_token,
                },
            )
            child_ids.append(child["id"])

        carousel = graph_post(
            f"{GRAPH_API_BASE}/{ig_account_id}/media",
            {
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": caption,
                "access_token": access_token,
            },
        )
        creation_id = carousel["id"]

    # 컨테이너 프로세싱 대기 후 발행
    time.sleep(3)
    published = graph_post(
        f"{GRAPH_API_BASE}/{ig_account_id}/media_publish",
        {
            "creation_id": creation_id,
            "access_token": access_token,
        },
    )
    return {
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "ig_media_id": published.get("id"),
        "public_image_urls": public_urls,
    }


def main():
    parser = argparse.ArgumentParser(description="Sync boscono-look looks.json to @boscono_look Instagram")
    parser.add_argument("--max-posts", type=int, default=1, help="한 번의 배포에서 최대 발행할 미동기화 게시물 수 (기본 1)")
    parser.add_argument("--look-id", type=str, default="", help="특정 look id(예: l02, l09)만 지정 발행")
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출 없이 생성될 캡션과 이미지 URL만 출력")
    args = parser.parse_args()

    ig_account_id = os.environ.get("INSTAGRAM_ACCOUNT_ID", "").strip()
    access_token = os.environ.get("META_ACCESS_TOKEN", "").strip()

    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    looks = payload.get("looks", [])

    candidates = []
    for item in looks:
        sync_meta = item.get("ig_sync", {})
        if args.look_id:
            if item.get("id") == args.look_id:
                candidates.append(item)
        elif sync_meta.get("auto_post", True) and not sync_meta.get("synced", False):
            candidates.append(item)

    if not candidates:
        print(json.dumps({"status": "NO_NEW_ITEMS", "message": "새로 동기화할 미발행 아방가르드 룩이 없습니다."}, ensure_ascii=False))
        return

    # 가장 최근에 추가된 룩부터 우선 발행 (역순 선택)
    targets = candidates[-args.max_posts :] if not args.look_id else candidates
    results = []
    updated = False

    for item in targets:
        try:
            res = publish_item_to_instagram(
                item=item,
                ig_account_id=ig_account_id,
                access_token=access_token,
                dry_run=args.dry_run,
            )
            results.append(res)
            if res["mode"] == "PUBLISHED":
                item.setdefault("ig_sync", {})
                item["ig_sync"]["synced"] = True
                item["ig_sync"]["ig_media_id"] = res["ig_media_id"]
                item["ig_sync"]["synced_at"] = datetime.now(timezone.utc).isoformat()
                updated = True
        except (HTTPError, URLError, RuntimeError, KeyError) as exc:
            results.append({"mode": "ERROR", "look_id": item.get("id"), "error": str(exc)})

    if updated:
        LOOKS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"status": "COMPLETED", "updated_json": updated, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
