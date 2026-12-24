#!/usr/bin/env python3
"""
BOSCONO LOOK Website → Meta Triple Auto-Publisher
(@boscono_look Instagram + BOSCONO LOOK Facebook Page + @boscono_look Threads)
──────────────────────────────────────────────────────────────────────────────
동작 원리:
  1. boscono-look 웹사이트의 `data/looks.json`을 읽는다.
  2. 각 항목의 `ig_sync`, `fb_sync`, `threads_sync`를 독립적으로 검사한다:
     - Instagram: `ig_sync.auto_post == True` & `ig_sync.synced == False` → `@boscono_look` 자동 게시
     - Facebook:  `fb_sync.auto_post == True` & `fb_sync.synced == False` → `BOSCONO LOOK` 페이지 자동 게시
     - Threads:   `threads_sync.auto_post == True` & `threads_sync.synced == False` → `@boscono_look` 스레드 자동 게시
       (이미 IG/FB에 발행된 항목도 중복 없이 Threads에만 안전하게 소급·독립 발행!)
  3. Facebook Page 발행 시 User Token(`META_ACCESS_TOKEN`)으로 Page Access Token을 자동 교환한다.
  4. Threads 발행 시 `THREADS_USER_ID`가 비어 있어도 `THREADS_ACCESS_TOKEN`으로 `/me` 엔드포인트를 호출해
     자동으로 Threads User ID를 해석하며, 본문 500자 제한 및 공식몰 직결 클릭 링크를 자동 최적화한다.
  5. 발행 완료된 채널만 `synced: true` + 미디어/포스트 ID를 `data/looks.json`에 기록한다.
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

from approval_gate import is_approved

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKS_JSON_PATH = REPO_ROOT / "data" / "looks.json"
PUBLIC_SITE_BASE = os.environ.get("BOSCONO_LOOK_BASE_URL", "https://www.boscono-look.art").rstrip("/")
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
THREADS_API_BASE = "https://graph.threads.net/v1.0"
THREADS_MAX_CHARS = 500


def _with_utm(raw_url: str, source: str, medium: str, content: str) -> str:
    parsed = urlparse(raw_url)
    qs = dict(parse_qsl(parsed.query, keep_blank_values=True))
    qs["utm_source"] = source
    qs["utm_medium"] = medium
    qs["utm_content"] = content
    return urlunparse(parsed._replace(query=urlencode(qs)))


def _is_reinterpretation_item(item: dict) -> bool:
    return bool(
        item.get("is_flagship")
        or item.get("is_reinterpretation")
        or item.get("edition_type") == "FLAGSHIP_RECUT"
        or "RE-CUT" in str(item.get("status_badge", ""))
        or "MUTATION" in str(item.get("label_line", ""))
    )


def _build_threads_caption(
    headline: str,
    thesis: str,
    note: str,
    room_header: str,
    product_name: str,
    search_keyword: str,
    item_id: str,
    mall_raw: str,
    reinterpretation_tag: str = "",
) -> str:
    """
    Threads API 500자 제한을 엄격히 준수하면서도 클릭 가능한 공식몰 직결 링크와
    아방가르드 에디토리얼 톤을 극대화한 스레드 전용 캡션을 조립한다.
    """
    mall_th_url = _with_utm(mall_raw, "threads_boscono_look", "threads_post", f"th-{item_id}")
    look_th_url = f"{PUBLIC_SITE_BASE}/#{item_id}"
    short_tags = "#bosconolook #보스코노룩 #보스코노 #아방가르드패션"
    header_block = f"{reinterpretation_tag}\n{room_header}" if reinterpretation_tag else room_header

    core_body = thesis or note
    candidates = [
        # 1순위: 헤드라인 + 테제 + 룸 헤더(+재해석 라벨) + 검색 안내 + 공식몰 직결 링크 + 아카이브 링크 + 해시태그
        "\n".join(
            [
                headline,
                "",
                core_body,
                "",
                header_block,
                f'▪ Piece: {product_name} (몰 검색: "{search_keyword}")',
                f"▶ 공식몰 직결: {mall_th_url}",
                f"▶ 아카이브: {look_th_url}",
                "",
                short_tags,
            ]
        ),
        # 2순위: 아카이브 보조 링크 생략 (공식몰 직결 링크 집중)
        "\n".join(
            [
                headline,
                "",
                core_body,
                "",
                header_block,
                f'▪ {product_name} (검색: "{search_keyword}")',
                f"▶ {mall_th_url}",
                short_tags,
            ]
        ),
        # 3순위: 초압축 안전 폴백 (긴 URL 대비)
        "\n".join(
            [
                headline,
                header_block,
                f'▪ {product_name} (몰 검색: "{search_keyword}")',
                mall_th_url,
                short_tags,
            ]
        ),
    ]

    for text in candidates:
        cleaned = text.strip()
        if len(cleaned) <= THREADS_MAX_CHARS:
            return cleaned

    return candidates[-1][: THREADS_MAX_CHARS - 1] + "…"


def build_avantgarde_caption(item: dict, platform: str = "instagram") -> str:
    """플랫폼(instagram / facebook / threads) 특성에 맞춘 아방가르드 에디토리얼 캡션을 조립한다."""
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
    mall_raw = item.get("mall_url", "https://boscono.co.kr/")

    room_header = f"BOSCONO LOOK — ROOM {grammar_code} / {cut_label}"
    if ko_label:
        room_header += f" ({ko_label})"
    room_header += f" · NO.{room_piece_no:02d}"

    is_recut = _is_reinterpretation_item(item)
    edition_tag = (
        ("✦ [FLAGSHIP RE-CUT | 아방가르드 파격 재해석" + (" · AI 이미지]" if item.get("ai_generated") else "]"))
        if is_recut
        else "▪ [ORIGINAL ARCHIVE | 보스코노 공식몰 원작 실루엣" + (" · AI 이미지]" if item.get("ai_generated") else "]")
    )

    if platform == "threads":
        return _build_threads_caption(
            headline=headline,
            thesis=thesis,
            note=note,
            room_header=room_header,
            product_name=product_name,
            search_keyword=search_keyword,
            item_id=item_id,
            mall_raw=mall_raw,
            reinterpretation_tag=edition_tag,
        )

    hashtags = (
        "#bosconolook #보스코노룩 #boscono #보스코노 "
        "#avantgarde #아방가르드 #아방가르드패션 #avantgardefashion "
        "#해체주의패션 #독립디자이너 #다크미니멀 #여성의류"
    )

    clarity_line = (
        f"※ 안내: 본 비주얼은 보스코노 공식몰 판매 원작({product_name})을 아방가르드 조형 정신으로 해체·재창조한 파격 컨셉 아트워크(FLAGSHIP RE-CUT)입니다. 실제 판매 의류의 원작 디테일은 공식몰에서 확인하세요."
        if is_recut
        else f"※ 안내: 본 비주얼은 보스코노 공식몰 실제 판매 상품({product_name})을 AI 가상 모델 착용 이미지로 재현한 룩북(ORIGINAL ARCHIVE)입니다. 실제 색감과 디테일은 공식몰에서 확인하세요."
        if item.get("ai_generated")
        else f"※ 안내: 본 비주얼은 보스코노 공식몰 실제 판매 상품({product_name})의 원작 실루엣을 담은 아카이브 룩북(ORIGINAL ARCHIVE)입니다."
    )

    lines = [
        edition_tag,
        "",
        headline,
        "",
        thesis,
        note,
        "",
        room_header,
        f"▪ Edition: {'FLAGSHIP RE-CUT (아방가르드 파격 재해석 디자인)' if is_recut else 'ORIGINAL ARCHIVE (공식몰 판매 원작 실루엣)'}",
        f"▪ {'Original Base Piece' if is_recut else 'Piece'}: {product_name}",
        f'▪ 보스코노 몰(boscono.co.kr) 검색: "{search_keyword}"',
    ]
    if spec:
        lines.append(f"▪ Spec: {spec}")
    lines.append(clarity_line)

    if platform == "facebook":
        look_fb_url = (
            f"{PUBLIC_SITE_BASE}/?utm_source=fb_boscono_look&utm_medium=fb_page_post"
            f"&utm_content={item_id}#{item_id}"
        )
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
            req = Request(asset_url, method="HEAD", headers={"User-Agent": "BosconoLookSync/3.0"})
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
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"GET {endpoint} HTTP {exc.code}: {body}") from exc


def graph_post(endpoint: str, params: dict) -> dict:
    data = urlencode(params).encode("utf-8")
    req = Request(endpoint, data=data, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"POST {endpoint} HTTP {exc.code}: {body}") from exc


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


def resolve_threads_user_id(threads_user_id: str, threads_access_token: str) -> str:
    """THREADS_USER_ID가 비어 있을 경우 THREADS_ACCESS_TOKEN으로 /me 엔드포인트에서 자동 조회한다."""
    if threads_user_id:
        return threads_user_id
    me = graph_get(
        f"{THREADS_API_BASE}/me",
        {"fields": "id,username", "access_token": threads_access_token},
    )
    resolved = str(me.get("id", "")).strip()
    if not resolved:
        raise RuntimeError("Threads User ID 자동 조회 실패 — THREADS_ACCESS_TOKEN 권한(threads_basic)을 확인하세요.")
    return resolved


def wait_for_threads_container(container_id: str, threads_access_token: str, retries: int = 10, delay_sec: int = 3) -> None:
    """Threads 미디어 컨테이너가 FINISHED 상태가 될 때까지 대기한다."""
    for attempt in range(1, retries + 1):
        try:
            status_resp = graph_get(
                f"{THREADS_API_BASE}/{container_id}",
                {"fields": "id,status,error_message", "access_token": threads_access_token},
            )
            status = status_resp.get("status")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Threads 컨테이너 처리 실패 ({status}): {status_resp.get('error_message')}")
        except RuntimeError as exc:
            if "Threads 컨테이너 처리 실패" in str(exc):
                raise
        if attempt < retries:
            time.sleep(delay_sec)


def publish_to_threads(
    item: dict,
    threads_user_id: str,
    threads_access_token: str,
    dry_run: bool = False,
) -> dict:
    """Threads API v1.0을 통해 단일 이미지 또는 최대 20장(기본 4컷) 캐러셀 스레드를 자동 발행한다."""
    public_urls = resolve_public_urls(item)
    text = build_avantgarde_caption(item, platform="threads")

    if dry_run or not threads_access_token:
        return {
            "platform": "threads",
            "mode": "DRY_RUN",
            "look_id": item["id"],
            "char_count": len(text),
            "public_image_urls": public_urls,
            "text": text,
            "note": "GitHub Secrets에 THREADS_ACCESS_TOKEN 등록 시(THREADS_USER_ID는 선택, 미입력 시 자동 조회) 즉시 실발행됩니다.",
        }

    for u in public_urls:
        if not wait_for_public_asset(u):
            raise RuntimeError(f"공개 이미지 URL 접근 불가: {u}")

    resolved_uid = resolve_threads_user_id(threads_user_id, threads_access_token)

    if len(public_urls) == 1:
        container = graph_post(
            f"{THREADS_API_BASE}/{resolved_uid}/threads",
            {
                "media_type": "IMAGE",
                "image_url": public_urls[0],
                "text": text,
                "access_token": threads_access_token,
            },
        )
        creation_id = container["id"]
    else:
        child_ids = []
        for u in public_urls[:20]:
            child = graph_post(
                f"{THREADS_API_BASE}/{resolved_uid}/threads",
                {
                    "media_type": "IMAGE",
                    "image_url": u,
                    "is_carousel_item": "true",
                    "access_token": threads_access_token,
                },
            )
            child_ids.append(child["id"])

        for cid in child_ids:
            wait_for_threads_container(cid, threads_access_token, retries=12, delay_sec=3)

        carousel = None
        for attempt in range(1, 4):
            try:
                carousel = graph_post(
                    f"{THREADS_API_BASE}/{resolved_uid}/threads",
                    {
                        "media_type": "CAROUSEL",
                        "children": ",".join(child_ids),
                        "text": text,
                        "access_token": threads_access_token,
                    },
                )
                break
            except RuntimeError:
                if attempt == 3:
                    raise
                time.sleep(5)
        creation_id = carousel["id"]

    wait_for_threads_container(creation_id, threads_access_token, retries=12, delay_sec=3)
    published = None
    for attempt in range(1, 4):
        try:
            published = graph_post(
                f"{THREADS_API_BASE}/{resolved_uid}/threads_publish",
                {"creation_id": creation_id, "access_token": threads_access_token},
            )
            break
        except RuntimeError:
            if attempt == 3:
                raise
            time.sleep(5)
    return {
        "platform": "threads",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "threads_user_id": resolved_uid,
        "threads_media_id": published.get("id"),
        "char_count": len(text),
        "public_image_urls": public_urls,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Sync boscono-look looks.json to Instagram (@boscono_look), Facebook Page & Threads"
    )
    parser.add_argument("--max-posts", type=int, default=1, help="채널별 최대 발행 건수 (기본 1)")
    parser.add_argument("--look-id", type=str, default="", help="특정 look id(예: g01-7378)만 지정 발행")
    parser.add_argument(
        "--platform",
        choices=["all", "both", "instagram", "facebook", "threads"],
        default="all",
        help="발행 대상 채널 ('all'=IG+FB+Threads, 'both'=IG+FB 하위호환)",
    )
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출 없이 캡션/URL만 검증 출력")
    args = parser.parse_args()

    ig_account_id = os.environ.get("INSTAGRAM_ACCOUNT_ID", "").strip()
    fb_page_id = os.environ.get("FACEBOOK_PAGE_ID", "").strip()
    access_token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    threads_user_id = os.environ.get("THREADS_USER_ID", "").strip()
    threads_access_token = os.environ.get("THREADS_ACCESS_TOKEN", "").strip()

    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    looks = [it for it in payload.get("looks", []) if is_approved(it)]  # 미승인 룩은 지정 발행도 차단

    results = []
    updated = False

    # 1. Instagram 미동기화 대상 처리
    if args.platform in ("all", "both", "instagram"):
        ig_candidates = [
            it for it in looks
            if (args.look_id and it.get("id") == args.look_id)
            or (not args.look_id and it.get("ig_sync", {}).get("auto_post", False) and not it.get("ig_sync", {}).get("synced", False))
        ]
        for item in (ig_candidates if args.look_id else ig_candidates[: args.max_posts]):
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
    if args.platform in ("all", "both", "facebook"):
        fb_candidates = [
            it for it in looks
            if (args.look_id and it.get("id") == args.look_id)
            or (not args.look_id and it.get("fb_sync", {}).get("auto_post", False) and not it.get("fb_sync", {}).get("synced", False))
        ]
        for item in (fb_candidates if args.look_id else fb_candidates[: args.max_posts]):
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

    # 3. Threads 미동기화 대상 처리
    if args.platform in ("all", "threads"):
        th_candidates = [
            it for it in looks
            if (args.look_id and it.get("id") == args.look_id)
            or (
                not args.look_id
                and it.get("threads_sync", {}).get("auto_post", False)
                and not it.get("threads_sync", {}).get("synced", False)
            )
        ]
        for item in (th_candidates if args.look_id else th_candidates[: args.max_posts]):
            try:
                res = publish_to_threads(item, threads_user_id, threads_access_token, dry_run=args.dry_run)
                results.append(res)
                if res["mode"] == "PUBLISHED":
                    item.setdefault("threads_sync", {})
                    item["threads_sync"]["synced"] = True
                    item["threads_sync"]["threads_media_id"] = res["threads_media_id"]
                    item["threads_sync"]["synced_at"] = datetime.now(timezone.utc).isoformat()
                    updated = True
            except (HTTPError, URLError, RuntimeError, KeyError) as exc:
                results.append({"platform": "threads", "mode": "ERROR", "look_id": item.get("id"), "error": str(exc)})

    if updated:
        LOOKS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"status": "COMPLETED", "updated_json": updated, "results": results}, ensure_ascii=False, indent=2))
    errors = [r for r in results if r.get("mode") == "ERROR"]
    for err in errors:
        safe_msg = str(err.get("error", "")).replace("\r", " ").replace("\n", " ")[:400]
        print(f"::error title={err.get('platform')}-sync::{err.get('look_id')} -> {safe_msg}")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
