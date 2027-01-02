#!/usr/bin/env python3
"""
BOSCONO LOOK — Approval-Gated 5-Channel Short-Form Video Auto-Publisher
(Instagram Reels · Facebook Reels · Threads Video · YouTube Shorts · TikTok)
──────────────────────────────────────────────────────────────────────────────
동작 원칙:
  1. `data/looks.json`에서 `video_sync.approved == True` 인 항목만 발행 대상으로 취급한다.
     (미승인 영상 `approved: false` 는 어떤 채널에도 절대 자동 업로드되지 않음!)
  2. 채널별 독립 상태(`ig_reels`, `fb_reels`, `threads_video`, `youtube_shorts`, `tiktok`)를 추적해
     이미 발행된 채널은 건너뛰고 미발행 채널만 안전하게 게시한다.
  3. 시크릿이 아직 등록되지 않은 채널(예: YouTube / TikTok 초기 설정 전)은 오류 없이
     `SKIPPED_NO_SECRET` 처리하여, 준비된 채널(IG Reels / FB Reels / Threads Video)부터 즉시 발행한다.
"""
import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from approval_gate import is_approved
from sync_to_instagram import (
    GRAPH_API_BASE,
    LOOKS_JSON_PATH,
    PUBLIC_SITE_BASE,
    REPO_ROOT,
    THREADS_API_BASE,
    _is_reinterpretation_item,
    build_avantgarde_caption,
    get_facebook_page_token,
    graph_get,
    graph_post,
    resolve_threads_user_id,
    wait_for_public_asset,
    wait_for_threads_container,
)


def _http_json(req: Request, timeout: int = 60) -> dict:
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "ignore")
            return json.loads(raw) if raw.strip() else {}
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"{req.get_method()} {req.full_url} HTTP {exc.code}: {body}") from exc


def _wait_ig_video_container(creation_id: str, access_token: str, retries: int = 24, delay_sec: int = 5) -> None:
    for attempt in range(1, retries + 1):
        resp = graph_get(
            f"{GRAPH_API_BASE}/{creation_id}",
            {"fields": "status_code,status", "access_token": access_token},
        )
        code = resp.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"IG Reels 컨테이너 처리 실패 ({code}): {resp}")
        if attempt < retries:
            time.sleep(delay_sec)
    raise RuntimeError(f"IG Reels 컨테이너 처리 타임아웃: {creation_id}")


def publish_ig_reels(item: dict, video_url: str, ig_account_id: str, access_token: str, dry_run: bool = False) -> dict:
    if not (ig_account_id and access_token):
        return {"channel": "ig_reels", "mode": "SKIPPED_NO_SECRET", "look_id": item["id"]}
    caption = build_avantgarde_caption(item, platform="instagram")
    if dry_run:
        return {"channel": "ig_reels", "mode": "DRY_RUN", "look_id": item["id"], "video_url": video_url}

    if not wait_for_public_asset(video_url, retries=8, delay_sec=5):
        raise RuntimeError(f"공개 영상 URL 접근 불가: {video_url}")

    cover_rel = (item.get("image") or "").lstrip("/")
    cover_url = f"{PUBLIC_SITE_BASE}/{cover_rel}" if cover_rel else ""

    media_params = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": access_token,
    }
    if cover_url:
        media_params["cover_url"] = cover_url

    container = graph_post(
        f"{GRAPH_API_BASE}/{ig_account_id}/media",
        media_params,
    )
    creation_id = container["id"]
    _wait_ig_video_container(creation_id, access_token)
    published = graph_post(
        f"{GRAPH_API_BASE}/{ig_account_id}/media_publish",
        {"creation_id": creation_id, "access_token": access_token},
    )
    return {
        "channel": "ig_reels",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "media_id": published.get("id"),
    }


def publish_fb_reels(item: dict, video_url: str, fb_page_id: str, user_access_token: str, dry_run: bool = False) -> dict:
    if not (fb_page_id and user_access_token):
        return {"channel": "fb_reels", "mode": "SKIPPED_NO_SECRET", "look_id": item["id"]}
    description = build_avantgarde_caption(item, platform="facebook")
    if dry_run:
        return {"channel": "fb_reels", "mode": "DRY_RUN", "look_id": item["id"], "video_url": video_url}

    if not wait_for_public_asset(video_url, retries=8, delay_sec=5):
        raise RuntimeError(f"공개 영상 URL 접근 불가: {video_url}")

    page_token = get_facebook_page_token(fb_page_id, user_access_token)

    # Phase 1: Start
    start_resp = graph_post(
        f"{GRAPH_API_BASE}/{fb_page_id}/video_reels",
        {"upload_phase": "start", "access_token": page_token},
    )
    video_id = start_resp["video_id"]
    upload_url = start_resp["upload_url"]

    # Phase 2: Hosted URL transfer to rupload.facebook.com
    up_req = Request(
        upload_url,
        data=b"",
        method="POST",
        headers={
            "Authorization": f"OAuth {page_token}",
            "file_url": video_url,
        },
    )
    _http_json(up_req, timeout=120)

    # Phase 3: Finish & Publish
    time.sleep(5)
    finish_resp = graph_post(
        f"{GRAPH_API_BASE}/{fb_page_id}/video_reels",
        {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": page_token,
        },
    )
    return {
        "channel": "fb_reels",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "media_id": finish_resp.get("post_id") or video_id,
    }


def publish_threads_video(item: dict, video_url: str, threads_user_id: str, threads_access_token: str, dry_run: bool = False) -> dict:
    if not threads_access_token:
        return {"channel": "threads_video", "mode": "SKIPPED_NO_SECRET", "look_id": item["id"]}
    text = build_avantgarde_caption(item, platform="threads")
    if dry_run:
        return {"channel": "threads_video", "mode": "DRY_RUN", "look_id": item["id"], "video_url": video_url}

    if not wait_for_public_asset(video_url, retries=8, delay_sec=5):
        raise RuntimeError(f"공개 영상 URL 접근 불가: {video_url}")

    resolved_uid = resolve_threads_user_id(threads_user_id, threads_access_token)
    container = graph_post(
        f"{THREADS_API_BASE}/{resolved_uid}/threads",
        {
            "media_type": "VIDEO",
            "video_url": video_url,
            "text": text,
            "access_token": threads_access_token,
        },
    )
    creation_id = container["id"]
    wait_for_threads_container(creation_id, threads_access_token, retries=24, delay_sec=5)
    published = graph_post(
        f"{THREADS_API_BASE}/{resolved_uid}/threads_publish",
        {"creation_id": creation_id, "access_token": threads_access_token},
    )
    return {
        "channel": "threads_video",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "media_id": published.get("id"),
    }


def publish_youtube_shorts(
    item: dict,
    local_mp4: Path,
    client_id: str,
    client_secret: str,
    refresh_token: str,
    dry_run: bool = False,
) -> dict:
    if not (client_id and client_secret and refresh_token):
        return {"channel": "youtube_shorts", "mode": "SKIPPED_NO_SECRET", "look_id": item["id"]}

    product_name = item.get("product_name", "BOSCONO ARCHIVE")
    search_keyword = re.sub(r"^\s*\[[^\]]+\]\s*", "", product_name).strip() or product_name
    badge = item.get("display_badge") or item.get("grammar_code", "LOOK")
    is_recut = _is_reinterpretation_item(item)
    edition_prefix = "[FLAGSHIP RE-CUT · 파격 재해석]" if is_recut else "[ORIGINAL · 원작 룩북]"
    title = f"BOSCONO LOOK {edition_prefix} {product_name} ({badge}) #Shorts"[:100]
    description = build_avantgarde_caption(item, platform="facebook") + "\n\n#Shorts #bosconolook #아방가르드패션"

    if dry_run:
        return {"channel": "youtube_shorts", "mode": "DRY_RUN", "look_id": item["id"], "title": title}

    # 1. Exchange Refresh Token for Access Token
    tok_req = Request(
        "https://oauth2.googleapis.com/token",
        data=urlencode(
            {
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            }
        ).encode("utf-8"),
        method="POST",
    )
    access_token = _http_json(tok_req)["access_token"]

    # 2. Initiate Resumable Upload
    video_bytes = local_mp4.read_bytes()
    meta = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": ["Shorts", "bosconolook", "보스코노룩", "보스코노", search_keyword, "아방가르드패션"],
            "categoryId": "26",  # Howto & Style
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    init_req = Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(len(video_bytes)),
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    try:
        with urlopen(init_req, timeout=30) as resp:
            upload_url = resp.headers.get("Location")
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"YouTube upload init HTTP {exc.code}: {body}") from exc

    # 3. Upload MP4 Binary
    put_req = Request(
        upload_url,
        data=video_bytes,
        method="PUT",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(video_bytes)),
        },
    )
    uploaded = _http_json(put_req, timeout=180)
    return {
        "channel": "youtube_shorts",
        "mode": "PUBLISHED",
        "look_id": item["id"],
        "media_id": uploaded.get("id"),
    }


_GRAMMAR_ORDINALS_KO = {
    "G01": ("첫 번째", "COLUMN", "기둥"),
    "G02": ("두 번째", "DELAY", "지연"),
    "G03": ("세 번째", "DROP", "낙하"),
    "G04": ("네 번째", "AFTERIMAGE", "잔향"),
    "G05": ("다섯 번째", "CROP", "절단"),
    "G06": ("여섯 번째", "ALLEY", "골목"),
    "G07": ("일곱 번째", "NOIR", "종결"),
    "G08": ("여덟 번째", "DRAWING", "도면"),
}


def _infer_tiktok_item_tags(product_name: str, is_recut: bool) -> list[str]:
    clean = re.sub(r"^\s*\[[^\]]+\]\s*", "", product_name).strip()
    if "패딩" in clean:
        cat_tags = ["#롱패딩" if "롱" in clean else "#패딩자켓", "#겨울아우터"]
    elif "누빔" in clean and "코트" in clean:
        cat_tags = ["#누빔코트", "#겨울코트"]
    elif "코트" in clean:
        cat_tags = ["#롱코트" if "롱" in clean else "#울코트", "#겨울코트"]
    elif "점퍼" in clean:
        cat_tags = ["#크롭자켓", "#패딩점퍼"]
    elif "셔켓" in clean:
        cat_tags = ["#크롭자켓", "#셔켓"]
    elif "후드집업" in clean:
        cat_tags = ["#후드집업", "#벌룬자켓"]
    elif "자켓" in clean:
        cat_tags = ["#롱자켓", "#아우터"] if "롱" in clean else ["#크롭자켓", "#울자켓"]
    elif "원피스" in clean:
        cat_tags = ["#롱원피스", "#블랙원피스"]
    elif "스커트" in clean:
        cat_tags = ["#롱스커트", "#스트링스커트"]
    elif "팬츠" in clean or "배기" in clean:
        cat_tags = ["#벌룬팬츠", "#와이드팬츠"]
    elif "니트" in clean:
        cat_tags = ["#터틀넥니트", "#겨울니트"]
    elif "조끼" in clean:
        cat_tags = ["#레이어드조끼", "#부클조끼"]
    elif "셔츠" in clean or "티" in clean:
        cat_tags = ["#가오리셔츠", "#플리츠셔츠"]
    else:
        cat_tags = ["#여성의류", "#디자이너브랜드"]
    tail = "#해체주의패션" if is_recut else cat_tags[1]
    return ["#보스코노룩", "#아방가르드패션", cat_tags[0], tail, "#다크미니멀"]


def build_tiktok_caption(item: dict, next_item: dict | None = None) -> str:
    """@bosconolook 기존 게시물(뮤즈 포맷)과 100% 일관된 간결한 5줄 TikTok 전용 캡션 생성."""
    is_recut = _is_reinterpretation_item(item)
    product_name = (item.get("product_name") or "BOSCONO ARCHIVE").strip()
    headline = re.sub(r"\s+", " ", (item.get("headline") or "").strip())
    if headline and headline[-1] not in ".!?":
        headline += "."

    g_code = (item.get("grammar_code") or "G01").upper()
    ord_ko, def_en, def_ko = _GRAMMAR_ORDINALS_KO.get(g_code, ("첫 번째", "COLUMN", "기둥"))
    cut_label = (item.get("cut_label") or def_en).upper()
    ko_label = item.get("ko_label") or def_ko

    piece_label = f"{product_name} (파격 재해석)" if is_recut else product_name
    if next_item:
        ng = (next_item.get("grammar_code") or "G01").upper()
        _, _, n_ko_def = _GRAMMAR_ORDINALS_KO.get(ng, ("첫 번째", "COLUMN", "기둥"))
        n_ko = next_item.get("ko_label") or n_ko_def
        line3 = f"{piece_label} · 다음 문법은 {ng} {n_ko}입니다."
    else:
        line3 = f"{piece_label} · 보스코노 공식몰 아카이브."

    ai_line = "AI로 재해석한 룩 영상입니다." if is_recut else "AI로 제작한 룩 영상입니다."
    hashtags = " ".join(_infer_tiktok_item_tags(product_name, is_recut))

    return "\n".join(x for x in [
        headline,
        f"{g_code} {cut_label} · 보스코노 룩의 여덟 문법 중 {ord_ko}, {ko_label}.",
        line3,
        ai_line,
        hashtags,
    ] if x)


def publish_tiktok_inbox(
    item: dict,
    local_mp4: Path,
    client_key: str,
    client_secret: str,
    refresh_token: str,
    dry_run: bool = False,
    next_item: dict | None = None,
) -> dict:
    caption = build_tiktok_caption(item, next_item=next_item)
    if not (client_key and client_secret and refresh_token):
        return {"channel": "tiktok", "mode": "SKIPPED_NO_SECRET", "look_id": item["id"], "caption": caption}
    if dry_run:
        return {"channel": "tiktok", "mode": "DRY_RUN", "look_id": item["id"], "file": str(local_mp4), "caption": caption}

    # 1. Refresh TikTok Access Token (and capture rotated refresh_token if issued!)
    tok_req = Request(
        "https://open.tiktokapis.com/v2/oauth/token/",
        data=urlencode(
            {
                "client_key": client_key,
                "client_secret": client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            }
        ).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    tok_resp = _http_json(tok_req)
    if "access_token" not in tok_resp:
        raise RuntimeError(f"TikTok 토큰 갱신 실패: {tok_resp}")
    access_token = tok_resp["access_token"]
    new_refresh_token = (tok_resp.get("refresh_token") or "").strip()
    rotated_file = os.environ.get("TIKTOK_ROTATED_TOKEN_FILE", "").strip()
    if new_refresh_token and new_refresh_token != refresh_token and rotated_file:
        Path(rotated_file).write_text(new_refresh_token, encoding="utf-8")

    # 2. Init Inbox Draft Video Upload
    video_bytes = local_mp4.read_bytes()
    size = len(video_bytes)
    init_req = Request(
        "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
        data=json.dumps(
            {
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": size,
                    "total_chunk_count": 1,
                }
            }
        ).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
    )
    init_resp = _http_json(init_req, timeout=30)
    data_obj = init_resp.get("data", {})
    upload_url = data_obj["upload_url"]
    publish_id = data_obj.get("publish_id")

    # 3. PUT MP4 Binary
    put_req = Request(
        upload_url,
        data=video_bytes,
        method="PUT",
        headers={
            "Content-Type": "video/mp4",
            "Content-Range": f"bytes 0-{size - 1}/{size}",
            "Content-Length": str(size),
        },
    )
    try:
        with urlopen(put_req, timeout=180):
            pass
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"TikTok upload PUT HTTP {exc.code}: {body}") from exc

    print(f"\n[TIKTOK CAPTION FOR {item['id']} — 복사하여 TikTok 초안 게시 시 붙여넣고 AI 생성 표시를 켜세요]\n{caption}\n")
    return {
        "channel": "tiktok",
        "mode": "PUBLISHED_INBOX",
        "look_id": item["id"],
        "media_id": publish_id,
        "caption": caption,
        "token_rotated": bool(new_refresh_token and new_refresh_token != refresh_token),
    }



def tiktok_clean_video_path(item: dict) -> str | None:
    """TikTok 전용 클린 영상 경로. 없으면 일반 텍스트 영상으로 대체하지 않는다."""
    video_sync = item.get("video_sync", {})
    explicit = (video_sync.get("tiktok_video_path") or "").strip()
    if explicit:
        return explicit.lstrip("/")
    look_id = item.get("id")
    if look_id:
        candidate = f"assets/videos/tiktok/{look_id}.mp4"
        if (REPO_ROOT / candidate).exists():
            return candidate
    return None

def _is_past_video_cooldown(item: dict, ch_name: str, ignore_cooldown: bool = False) -> bool:
    """이미지 발행 직후 동일 의상 영상이 연속 중복 노출되지 않도록 최소 시차(기본 6시간) 쿨다운을 적용한다."""
    if ch_name == "tiktok" or ignore_cooldown:
        return True
    now_utc = datetime.now(timezone.utc)
    vs = item.get("video_sync") or {}
    not_before_raw = (vs.get("not_before") or "").strip()
    if not_before_raw:
        try:
            nb_dt = datetime.fromisoformat(not_before_raw)
            if nb_dt.tzinfo is None:
                nb_dt = nb_dt.replace(tzinfo=timezone.utc)
            if now_utc < nb_dt:
                print(f"[COOLDOWN] {item.get('id')} ({ch_name}) -> 시차 예약 대기 중 (not_before={nb_dt.isoformat()})")
                return False
        except ValueError:
            pass
    cooldown_hours = float(vs.get("cooldown_hours", 6.0))
    ig_synced_raw = ((item.get("ig_sync") or {}).get("synced_at") or "").strip()
    if cooldown_hours > 0 and ig_synced_raw:
        try:
            from datetime import timedelta
            ig_dt = datetime.fromisoformat(ig_synced_raw)
            if ig_dt.tzinfo is None:
                ig_dt = ig_dt.replace(tzinfo=timezone.utc)
            unlock_dt = ig_dt + timedelta(hours=cooldown_hours)
            if now_utc < unlock_dt:
                print(f"[COOLDOWN] {item.get('id')} ({ch_name}) -> 이미지 발행 후 {cooldown_hours:g}시간 쿨다운 대기 중 (해제={unlock_dt.isoformat()})")
                return False
        except ValueError:
            pass
    return True


def main():
    parser = argparse.ArgumentParser(description="Approval-gated 5-channel video auto-publisher for boscono-look")
    parser.add_argument("--look-id", type=str, default="", help="특정 look id만 지정 발행")
    parser.add_argument("--channel", type=str, default="all", choices=["all", "non_tiktok", "tiktok"], help="발행 대상 채널 필터")
    parser.add_argument("--max-posts", type=int, default=1, help="채널별 최대 발행 건수 (기본 1)")
    parser.add_argument("--ignore-cooldown", action="store_true", help="6시간 시차 쿨다운을 무시하고 즉시 발행")
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출 없이 검증 출력")
    args = parser.parse_args()

    ig_account_id = os.environ.get("INSTAGRAM_ACCOUNT_ID", "").strip()
    fb_page_id = os.environ.get("FACEBOOK_PAGE_ID", "").strip()
    meta_token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    threads_uid = os.environ.get("THREADS_USER_ID", "").strip()
    threads_token = os.environ.get("THREADS_ACCESS_TOKEN", "").strip()
    yt_cid = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    yt_csec = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    yt_rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    tt_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    tt_sec = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    tt_rtok = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()

    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    looks = [it for it in payload.get("looks", []) if is_approved(it)]  # 미승인 룩은 지정 발행도 차단

    results = []
    updated = False

    skip_tiktok = os.environ.get("SKIP_TIKTOK", "").strip().lower() in ("1", "true", "yes")

    approved_all = [
        it for it in looks
        if it.get("video_sync", {}).get("approved", False)
        and (it.get("video_sync", {}).get("video_path") or tiktok_clean_video_path(it))
        and (not args.look_id or it.get("id") == args.look_id)
    ]

    channel_specs = []
    if args.channel in ("all", "non_tiktok"):
        channel_specs.extend([
            ("ig_reels", lambda it, vurl, lmp4, nxt=None: publish_ig_reels(it, vurl, ig_account_id, meta_token, args.dry_run)),
            ("fb_reels", lambda it, vurl, lmp4, nxt=None: publish_fb_reels(it, vurl, fb_page_id, meta_token, args.dry_run)),
            ("threads_video", lambda it, vurl, lmp4, nxt=None: publish_threads_video(it, vurl, threads_uid, threads_token, args.dry_run)),
            ("youtube_shorts", lambda it, vurl, lmp4, nxt=None: publish_youtube_shorts(it, lmp4, yt_cid, yt_csec, yt_rtok, args.dry_run)),
        ])
    if args.channel in ("all", "tiktok") and not skip_tiktok:
        channel_specs.append(
            ("tiktok", lambda it, vurl, lmp4, nxt=None: publish_tiktok_inbox(it, lmp4, tt_key, tt_sec, tt_rtok, args.dry_run, next_item=nxt))
        )

    for ch_name, fn in channel_specs:
        candidates = [
            it for it in approved_all
            if not it["video_sync"].setdefault("channels", {}).setdefault(
                ch_name, {"synced": False, "media_id": None, "synced_at": None}
            ).get("synced", False)
            and (
                bool(tiktok_clean_video_path(it))
                if ch_name == "tiktok"
                else bool((it["video_sync"].get("video_path") or "").strip())
            )
            and _is_past_video_cooldown(it, ch_name, ignore_cooldown=args.ignore_cooldown)
        ]
        batch = candidates if args.look_id else candidates[: args.max_posts]
        for idx, item in enumerate(batch):
            nxt_item = candidates[idx + 1] if (idx + 1) < len(candidates) else None
            rel_video = (item["video_sync"].get("video_path") or "").lstrip("/")
            if ch_name == "tiktok":
                clean_rel = tiktok_clean_video_path(item)
                if not clean_rel:
                    results.append({"channel": ch_name, "mode": "SKIPPED_NO_CLEAN_VIDEO", "look_id": item["id"]})
                    print(f"::warning title=video-tiktok::{item['id']} -> TikTok 클린 영상이 없어 건너뜀 (텍스트 영상 대체 금지)")
                    continue
                rel_video = clean_rel
            elif not rel_video:
                continue
            local_mp4 = REPO_ROOT / rel_video
            video_url = f"{PUBLIC_SITE_BASE}/{rel_video}"
            ch_state = item["video_sync"]["channels"][ch_name]
            try:
                res = fn(item, video_url, local_mp4, nxt_item)
                results.append(res)
                if res["mode"] in ("PUBLISHED", "PUBLISHED_INBOX"):
                    ch_state["synced"] = True
                    ch_state["media_id"] = res.get("media_id")
                    ch_state["synced_at"] = datetime.now(timezone.utc).isoformat()
                    updated = True
            except (HTTPError, URLError, RuntimeError, KeyError) as exc:
                safe_msg = str(exc).replace("\r", " ").replace("\n", " ")[:400]
                results.append({"channel": ch_name, "mode": "ERROR", "look_id": item["id"], "error": safe_msg})
                print(f"::error title=video-{ch_name}::{item['id']} -> {safe_msg}")

    if updated:
        LOOKS_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"status": "COMPLETED", "updated_json": updated, "results": results}, ensure_ascii=False, indent=2))
    if any(r.get("mode") == "ERROR" for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
