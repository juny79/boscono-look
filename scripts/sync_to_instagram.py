#!/usr/bin/env python3
"""
BOSCONO LOOK Website → Meta Dual Auto-Publisher (@boscono_look Instagram + BOSCONO LOOK Facebook Page)
──────────────────────────────────────────────────────────────────────────────────────────────────────
동작 원리:
  1. boscono-look 웹사이트의 `data/looks.json`을 읽는다.
  2. 각 항목의 `ig_sync`와 `fb_sync`를 독립적으로 검사한다:
     - Instagram: `ig_sync.auto_post == True` & `ig_sync.synced == False` → `@boscono_look` 자동 게시
     - Facebook:  `fb_sync.auto_post == True` & `fb_sync.synced == False` → `BOSCONO LOOK` 페이지 자동 게시
       (이미 인스타에 발행된 #7724 같은 항목은 인스타 중복을 건너뛰고 페이스북만 안전하게 소급 발행!)
  3. Facebook Page 발행 시 User Token(`META_ACCESS_TOKEN`)으로 `GET /{page_id}?fields=access_token`을
     자동 교환해 Page Access Token을 획득하므로 별도 페이지 토큰 설정이 필요 없다.
  4. 발행 완료된 채널만 `synced: true` + `ig_media_id` / `fb_post_id`를 `data/looks.json`에 기록한다.
"""
import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse, parse_qsl, urlunparse
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKS_JSON_PATH = REPO_ROOT / "data" / "looks.json"
PUBLIC_SITE_BASE = os.environ.get("BOSCONO_LOOK_BASE_URL", "https://juny79.github.io/boscono-look").rstrip("/")
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


def _with_utm(raw_url: str, source: str, medium: str, content: str) -> str:
    parsed = urlparse(raw_url)
    qs = dict(parse_qsl(parsed.query, keep_blank_values=True))
    qs["utm_source"] = source
    qs["utm_medium"] = medium
    qs["utm_content"] = content
    return urlunparse(parsed._replace(query=urlencode(qs)))


def build_avantgarde_caption(item: dict, platform: str = "instagram") -> str:
    """플랫폼(instagram / facebook) 특성에 맞춘 아방가르드 에디토리얼 캡션을 조립한다."""
    headline = item.get("headline", "").strip()
    thesis = item.get("avantgarde_thesis", "").strip()
    note = item.get("note", "").strip()
    grammar_code = item.get("grammar_code") or f"G{item.get('cut_no', '01')}"
    room_piece_no = int(item.get("room_piece_no") or 1)
    cut_label = item.get("cut_label", "CUT")
    ko_label = item.get("ko_label", "")
    product_name = item.get("product_name", "BOSCONO ARCHIVE")
    search_keyword = re.sub(r"^\s*\[[^\]]+\]\s*", "", product_name).strip() or product_name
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
        f"▪ Piece: {product_name}",
        f'▪ 보스코노 몰(boscono.co.kr) 검색: "{search_keyword}"',
    ]
    if spec:
        lines.append(f"▪ Spec: {spec}")

    if platform == "facebook":
        # 페이스북은 본문 하이퍼링크가 직접 클릭되므로 보스코노 룩 챕터 + 공식몰 직결 링크를 모두 제공
        look_fb_url = (
            f"{PUBLIC_SITE_BASE}/?utm_source=fb_boscono_look&utm_medium=fb_page_post"
            f"&utm_content={item_id}#{item_id}"
        )
        mall_raw = item.get("mall_url", "https://boscono.co.kr/")
        mall_fb_url = _with_utm(mall_raw, "fb_boscono_look", "fb_page_post", f"fb-{item_id}")
        lines.extend(
            [
                "",
                f"▶ 디지털 아카이브 도면 보기: {look_fb_url}",
                f"▶ 보스코노 공식몰 피스 상세: {mall_fb_url}",
                "",
                hashtags,
            ]
        )
    else:
        lines.extend(
            [
                f"▪ 디지털 아카이브(#{item_id}) & 공식몰 연결: @boscono_look 프로필 링크",
                "",
                hashtags,
            ]
        )

    return "\n".join(line for line in lines if line is not None)


def wait_for_public_asset(asset_url: str, retries: int = 6, delay_sec: int = 5) -> bool:
    for attempt in range(1, retries + 1):
        try:
            req = Request(asset_url, method="HEAD", headers={"User-Agent": "BosconoLookSync/2.0"})
            with urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 400:
                    return True
        except Exception:
            pass
        if attempt < retries:
            time.sleep(delay_sec)
    return False


def graph_get(endpoint: str, params: dict) -> dict:
    url = f"{endpoint}?{urlencode(params)}"
    req = Request(url, method="GET")
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graph_post(endpoint: str, params: dict) -> dict:
    data = urlencode(params).encode("utf-8")
    req = Request(endpoint, data=data, method="POST")
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_public_urls(item: dict) -> list[str]:
    rel_images = item.get("carousel_images") or [item["image"]]
    return [
        img if img.startswith("http") else f"{PUBLIC_SITE_BASE}/{img.lstrip('/')}"
        for img in rel_images
    ]


def publish_to_instagram(item: dict, ig_account_id: str, access_token: str, dry_run: bool = False) -> dict:
    public_urls = resolve_public_urls(item)
    caption = build_avantgarde_caption(item, platform="instagram")

    if dry_run or not (ig_account_id and access_token):
        return {
            "platform": "instagram",
            "mode": "DRY_RUN",
            "look_id": item["id"],
            "public_image_urls": public_urls,
            "caption": caption,
        }

    for u in public_urls:
        if not wait_for_public_asset(u):
            raise RuntimeError(f"공개 이미지 URL 접근 불가: {u}")

    if len(public_urls) == 1:
        container = graph_post(
            f"{GRAPH_API_BASE}/{ig_account_id}/media",
            {"image_url": public_urls[0], "caption": caption, "access_token": access_token},
        )
        creation_id = container["id"]
    else:
        child_ids = []
        for u in public_urls[:10]:
            child = graph_post(
                f"{GRAPH_API_BASE}/{ig_account_id}/media",
                {"image_url": u, "is_carousel_item": "true", "access_token": access_token},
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

    time.sleep(3)
    published = graph_post(
        f"{GRAPH_API_BASE}/{ig_account_id}/media_publish",
        {"creation_id": creation_id, "access_token": access_token},
    )
    return {
        "platform": "instagram",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "ig_media_id": published.get("id"),
        "public_image_urls": public_urls,
    }


def get_facebook_page_token(page_id: str, user_access_token: str) -> str:
    """User Access Token으로 해당 Facebook Page의 전용 Page Access Token을 자동 조회한다."""
    resp = graph_get(
        f"{GRAPH_API_BASE}/{page_id}",
        {"fields": "access_token", "access_token": user_access_token},
    )
    token = resp.get("access_token")
    if not token:
        raise RuntimeError(
            "Facebook Page Access Token 조회 실패 — 토큰에 pages_manage_posts 및 pages_show_list 권한이 있는지 확인하세요."
        )
    return token


def publish_to_facebook_page(item: dict, fb_page_id: str, user_access_token: str, dry_run: bool = False) -> dict:
    public_urls = resolve_public_urls(item)
    message = build_avantgarde_caption(item, platform="facebook")

    if dry_run or not (fb_page_id and user_access_token):
        return {
            "platform": "facebook",
            "mode": "DRY_RUN",
            "look_id": item["id"],
            "public_image_urls": public_urls,
            "message": message,
            "note": "GitHub Secrets에 FACEBOOK_PAGE_ID 및 pages_manage_posts 포함 META_ACCESS_TOKEN 등록 시 자동 실발행됩니다.",
        }

    for u in public_urls:
        if not wait_for_public_asset(u):
            raise RuntimeError(f"공개 이미지 URL 접근 불가: {u}")

    page_token = get_facebook_page_token(fb_page_id, user_access_token)

    if len(public_urls) == 1:
        published = graph_post(
            f"{GRAPH_API_BASE}/{fb_page_id}/photos",
            {
                "url": public_urls[0],
                "caption": message,
                "published": "true",
                "access_token": page_token,
            },
        )
        fb_post_id = published.get("post_id") or published.get("id")
    else:
        # 멀티 이미지(2장 이상) 페이스북 피드 포스트: 미발행 사진 업로드 후 attached_media로 결합
        media_fbids = []
        for u in public_urls[:10]:
            up = graph_post(
                f"{GRAPH_API_BASE}/{fb_page_id}/photos",
                {
                    "url": u,
                    "published": "false",
                    "access_token": page_token,
                },
            )
            media_fbids.append(up["id"])

        feed_params = {"message": message, "access_token": page_token}
        for idx, fid in enumerate(media_fbids):
            feed_params[f"attached_media[{idx}]"] = json.dumps({"media_fbid": fid})

        published = graph_post(f"{GRAPH_API_BASE}/{fb_page_id}/feed", feed_params)
        fb_post_id = published.get("id")

    return {
        "platform": "facebook",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "fb_post_id": fb_post_id,
        "public_image_urls": public_urls,
    }


def main():
    parser = argparse.ArgumentParser(description="Sync boscono-look looks.json to Instagram (@boscono_look) & Facebook Page")
    parser.add_argument("--max-posts", type=int, default=1, help="채널별 최대 발행 건수 (기본 1)")
    parser.add_argument("--look-id", type=str, default="", help="특정 look id(예: g08-7724)만 지정 발행")
    parser.add_argument("--platform", choices=["both", "instagram", "facebook"], default="both", help="발행 대상 채널")
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출 없이 캡션/URL만 검증 출력")
    args = parser.parse_args()

    ig_account_id = os.environ.get("INSTAGRAM_ACCOUNT_ID", "").strip()
    fb_page_id = os.environ.get("FACEBOOK_PAGE_ID", "").strip()
    access_token = os.environ.get("META_ACCESS_TOKEN", "").strip()

    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    looks = payload.get("looks", [])

    results = []
    updated = False

    # 1. Instagram 미동기화 대상 처리
    if args.platform in ("both", "instagram"):
        ig_candidates = [
            it for it in looks
            if (args.look_id and it.get("id") == args.look_id)
            or (not args.look_id and it.get("ig_sync", {}).get("auto_post", False) and not it.get("ig_sync", {}).get("synced", False))
        ]
        for item in (ig_candidates if args.look_id else ig_candidates[-args.max_posts :]):
            try:
                res = publish_to_instagram(item, ig_account_id, access_token, dry_run=args.dry_run)
                results.append(res)
                if res["mode"] == "PUBLISHED":
                    item.setdefault("ig_sync", {})
                    item["ig_sync"]["synced"] = True
                    item["ig_sync"]["ig_media_id"] = res["ig_media_id"]
                    item["ig_sync"]["synced_at"] = datetime.now(timezone.utc).isoformat()
                    updated = True
            except (HTTPError, URLError, RuntimeError, KeyError) as exc:
                results.append({"platform": "instagram", "mode": "ERROR", "look_id": item.get("id"), "error": str(exc)})

    # 2. Facebook Page 미동기화 대상 처리
    if args.platform in ("both", "facebook"):
        fb_candidates = [
            it for it in looks
            if (args.look_id and it.get("id") == args.look_id)
            or (not args.look_id and it.get("fb_sync", {}).get("auto_post", False) and not it.get("fb_sync", {}).get("synced", False))
        ]
        for item in (fb_candidates if args.look_id else fb_candidates[-args.max_posts :]):
            try:
                res = publish_to_facebook_page(item, fb_page_id, access_token, dry_run=args.dry_run)
                results.append(res)
                if res["mode"] == "PUBLISHED":
                    item.setdefault("fb_sync", {})
                    item["fb_sync"]["synced"] = True
                    item["fb_sync"]["fb_post_id"] = res["fb_post_id"]
                    item["fb_sync"]["synced_at"] = datetime.now(timezone.utc).isoformat()
                    updated = True
            except (HTTPError, URLError, RuntimeError, KeyError) as exc:
                results.append({"platform": "facebook", "mode": "ERROR", "look_id": item.get("id"), "error": str(exc)})

    if updated:
        LOOKS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"status": "COMPLETED", "updated_json": updated, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
