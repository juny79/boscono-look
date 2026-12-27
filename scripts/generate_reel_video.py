#!/usr/bin/env python3
"""
BOSCONO LOOK — Avant-Garde 9:16 Lookbook Film Generator (1080x1920, 30fps, MP4)
───────────────────────────────────────────────────────────────────────────────
4컷 에디토리얼 JPEG(1080x1350)를 유튜브 Shorts · 틱톡 · 인스타/페북 릴스 · 스레드 영상용
16초 시네마틱 룩북 필름(MP4 + 저작권 프리 다크 앰비언트 사운드)으로 자동 렌더링한다.
"""
import argparse
import json
import math
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKS_JSON_PATH = REPO_ROOT / "data" / "looks.json"

W, H = 1080, 1920
FPS = 30
SCENE_SEC = 3.8
FADE_SEC = 0.45
OUTRO_SEC = 2.4


def _find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        # Windows Korean + clean sans
        r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\Pretendard-Bold.ttf" if bold else r"C:\Windows\Fonts\Pretendard-Regular.ttf",
        # Linux (GitHub Actions ubuntu-latest)
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _prep_image_cover(img_path: Path, scale: float = 1.16, channel: str = "default") -> Image.Image:
    """채널별 9:16 캔버스 준비.

    TikTok은 상단 검색창과 하단 계정명·캡션·AI 라벨, 우측 액션 버튼이
    영상 위에 겹친다. 텍스트를 옮기면 상품을 가리므로 TikTok 전용 클린
    버전은 원본 전체를 자르지 않고 보여주고 위아래를 흐린 배경으로 채운다.
    """
    im = Image.open(img_path).convert("RGB")
    tw, th = int(W * scale), int(H * scale)
    if channel == "tiktok":
        ratio = max(tw / im.width, th / im.height)
        bg = im.resize((int(im.width * ratio), int(im.height * ratio)), Image.Resampling.LANCZOS)
        left, top = (bg.width - tw) // 2, (bg.height - th) // 2
        bg = bg.crop((left, top, left + tw, top + th)).filter(ImageFilter.GaussianBlur(45))
        max_h = int(th * 0.72)
        r = min(tw / im.width, max_h / im.height)
        fg = im.resize((int(im.width * r), int(im.height * r)), Image.Resampling.LANCZOS)
        bg.paste(fg, ((tw - fg.width) // 2, int(th * 0.13)))
        return bg
    ratio = max(tw / im.width, th / im.height)
    nw, nh = int(im.width * ratio), int(im.height * ratio)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return im.crop((left, top, left + tw, top + th))


def _crop_ken_burns(base: Image.Image, progress: float, mode: str) -> np.ndarray:
    """부드러운 ease-in-out 켄 번스(줌인/줌아웃/패닝) 프레임을 추출한다."""
    # Smoothstep easing
    t = progress * progress * (3.0 - 2.0 * progress)
    bw, bh = base.size

    if mode == "zoom_in":
        z = 1.00 + 0.11 * t
        cx, cy = bw / 2.0, bh / 2.0 - bh * 0.015 * t
    elif mode == "pan_right":
        z = 1.06 + 0.04 * t
        cx = bw * (0.47 + 0.06 * t)
        cy = bh / 2.0
    elif mode == "zoom_out":
        z = 1.12 - 0.10 * t
        cx, cy = bw / 2.0, bh / 2.0
    else:  # macro_in
        z = 1.02 + 0.12 * t
        cx, cy = bw / 2.0, bh * (0.52 - 0.03 * t)

    cw = bw / z
    ch = bh / z
    # Ensure 9:16 crop window
    if cw / ch > W / H:
        cw = ch * (W / H)
    else:
        ch = cw * (H / W)

    x1 = max(0.0, min(bw - cw, cx - cw / 2.0))
    y1 = max(0.0, min(bh - ch, cy - ch / 2.0))
    cropped = base.crop((x1, y1, x1 + cw, y1 + ch)).resize((W, H), Image.Resampling.BILINEAR)
    return np.asarray(cropped, dtype=np.float32)


def _make_scrim_and_overlay(
    badge: str,
    subtitle: str,
    caption_line: str,
    frame_label: str,
) -> Image.Image:
    """상·하단 시네마틱 다크 그라데이션 스크림 + 미니멀 아방가르드 타이포그래피 RGBA 오버레이."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Top dark gradient (height 320)
    for y in range(320):
        alpha = int(175 * ((1.0 - y / 320.0) ** 1.6))
        draw.line([(0, y), (W, y)], fill=(6, 6, 8, alpha))

    # Bottom dark gradient (height 520)
    for i in range(520):
        y = H - 520 + i
        alpha = int(225 * ((i / 520.0) ** 1.4))
        draw.line([(0, y), (W, y)], fill=(6, 6, 8, alpha))

    # Minimalist architectural hairlines
    draw.line([(68, 128), (W - 68, 128)], fill=(255, 255, 255, 95), width=2)
    draw.line([(68, H - 150), (W - 68, H - 150)], fill=(255, 255, 255, 80), width=2)

    f_micro = _find_font(26, bold=False)
    f_badge = _find_font(30, bold=True)
    f_head = _find_font(54, bold=True)
    f_sub = _find_font(32, bold=False)

    # Top header
    draw.text((68, 82), "BOSCONO LOOK  //  ARCHIVE FILM", font=f_micro, fill=(235, 235, 238, 220))
    draw.text((W - 230, 82), frame_label, font=f_micro, fill=(190, 190, 198, 210))
    draw.text((68, 146), badge, font=f_badge, fill=(255, 255, 255, 235))

    # Bottom editorial typography (safe above Reels/Shorts/TikTok UI bar)
    y_text = H - 360
    for line in subtitle.split("\n")[:2]:
        draw.text((68, y_text), line.strip(), font=f_head, fill=(250, 250, 252, 245))
        y_text += 68

    draw.text((68, H - 208), caption_line, font=f_sub, fill=(215, 215, 222, 225))
    draw.text((68, H - 128), "boscono.co.kr   ·   @boscono_look", font=f_micro, fill=(180, 180, 188, 200))
    return ov


def _make_outro_frame(badge: str, product_name: str, search_keyword: str, is_recut: bool = False) -> np.ndarray:
    """칠흑 브루탈리스트 엔드카드(2.4초) — 에디션 구분(파격 재해석 vs 원작 실루엣) 및 공식몰 검색 유도."""
    im = Image.new("RGB", (W, H), (8, 8, 10))
    draw = ImageDraw.Draw(im)

    f_brand = _find_font(66, bold=True)
    f_badge = _find_font(30, bold=True)
    f_prod = _find_font(46, bold=True)
    f_cta = _find_font(34, bold=False)
    f_notice = _find_font(25, bold=False)
    f_small = _find_font(25, bold=False)

    border_col = (225, 47, 32) if is_recut else (120, 120, 128)
    draw.rectangle([(96, 600), (W - 96, 1310)], outline=border_col, width=2)
    draw.line([(160, 835), (W - 160, 835)], fill=(75, 75, 82), width=2)

    def draw_centered(y: int, text: str, font, fill):
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) // 2, y), text, font=font, fill=fill)

    draw_centered(678, "BOSCONO LOOK", f_brand, (248, 248, 250))
    draw_centered(
        766,
        badge,
        f_badge,
        (255, 102, 88) if is_recut else (195, 195, 204),
    )
    draw_centered(885, product_name, f_prod, (242, 242, 245))
    draw_centered(978, f'boscono.co.kr 검색: "{search_keyword}"', f_cta, (220, 220, 228))
    notice_txt = (
        "※ FLAGSHIP RE-CUT : 보스코노 원작 기반 아방가르드 파격 재해석 아트워크"
        if is_recut
        else "▪ ORIGINAL ARCHIVE : 보스코노 공식몰 실제 판매 원작 실루엣"
    )
    draw_centered(1082, notice_txt, f_notice, (235, 185, 178) if is_recut else (175, 175, 184))
    draw_centered(1195, "www.boscono-look.art  ·  @boscono_look", f_small, (140, 140, 150))

    return np.asarray(im, dtype=np.float32)


def _generate_dark_ambient_wav(wav_path: Path, duration_sec: float, sr: int = 44100) -> None:
    """저작권 프리 다크 미니멀 아방가르드 런웨이 앰비언트 드론 + 서브베이스 펄스 생성."""
    n = int(duration_sec * sr)
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float64)

    # Deep minor-fifth minimalist drone (C2=65.41Hz, G2=98.00Hz, Eb3=155.56Hz)
    drone = (
        0.38 * np.sin(2.0 * np.pi * 65.41 * t)
        + 0.22 * np.sin(2.0 * np.pi * 98.00 * t + 0.4)
        + 0.12 * np.sin(2.0 * np.pi * 130.81 * t + 0.3 * np.sin(2.0 * np.pi * 0.18 * t))
        + 0.08 * np.sin(2.0 * np.pi * 155.56 * t) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.12 * t))
    )

    # Slow hypnotic runway sub-pulse (every 0.95s)
    beat_phase = (t % 0.95) / 0.95
    pulse_env = np.exp(-beat_phase * 8.5)
    pulse = 0.24 * pulse_env * np.sin(2.0 * np.pi * 52.0 * t)

    # Soft stereo width via slight phase drift
    left = drone + pulse + 0.04 * np.sin(2.0 * np.pi * 196.0 * t) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.22 * t))
    right = drone + pulse + 0.04 * np.sin(2.0 * np.pi * 196.4 * t) * (0.5 + 0.5 * np.cos(2.0 * np.pi * 0.22 * t))

    # Fade in (1.2s) and fade out (1.8s)
    env = np.ones(n, dtype=np.float64)
    fi = min(n, int(1.2 * sr))
    fo = min(n, int(1.8 * sr))
    env[:fi] = np.linspace(0.0, 1.0, fi)
    env[-fo:] = np.linspace(1.0, 0.0, fo)

    stereo = np.stack([left * env, right * env], axis=1)
    stereo = np.clip(stereo * 0.55, -0.95, 0.95)
    pcm = (stereo * 32767.0).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def render_look_video(look_id: str, output_path: Path, channel: str = "default") -> dict:
    payload = json.loads(LOOKS_JSON_PATH.read_text(encoding="utf-8"))
    item = next((x for x in payload.get("looks", []) if x.get("id") == look_id), None)
    if not item:
        raise RuntimeError(f"look_id를 찾을 수 없습니다: {look_id}")

    rel_images = item.get("carousel_images") or [item["image"]]
    img_paths = [REPO_ROOT / p for p in rel_images[:4]]
    while len(img_paths) < 4:
        img_paths.append(img_paths[-1])

    is_recut = bool(
        item.get("is_flagship")
        or item.get("is_reinterpretation")
        or item.get("edition_type") == "FLAGSHIP_RECUT"
        or "RE-CUT" in str(item.get("status_badge", ""))
        or "MUTATION" in str(item.get("label_line", ""))
    )
    base_badge = item.get("display_badge") or f"{item.get('grammar_code', 'G01')} · {item.get('cut_label', 'LOOK')}"
    badge = (
        f"{base_badge}  ·  ✦ FLAGSHIP RE-CUT (파격 재해석)"
        if is_recut
        else f"{base_badge}  ·  ORIGINAL ARCHIVE (원작 실루엣)"
    )
    headline = item.get("headline", "").strip()
    product_name = item.get("product_name", "BOSCONO ARCHIVE")
    search_keyword = re.sub(r"^\s*\[[^\]]+\]\s*", "", product_name).strip() or product_name
    spec = item.get("spec", "").split("·")[0].strip()

    prepared = [_prep_image_cover(p, scale=1.18, channel=channel) for p in img_paths]
    modes = ["zoom_in", "pan_right", "zoom_out", "macro_in"]
    frame_labels = ["CUT 01 / 04", "CUT 02 / 04", "CUT 03 / 04", "CUT 04 / 04"]
    subtitles = [
        headline,
        f"{item.get('cut_label', 'COLUMN')} ({item.get('ko_label', '')})\nARCHITECTURAL FORM",
        f"{product_name}\nSILHOUETTE STUDY",
        f"DETAIL & TEXTURE\n{spec[:22]}",
    ]
    caption_lines = [
        f"Piece: {product_name}",
        f'boscono.co.kr 검색: "{search_keyword}"',
        f"ROOM {item.get('grammar_code', 'G01')} · NO.{int(item.get('room_piece_no') or 1):02d}",
        f'boscono.co.kr 검색: "{search_keyword}"',
    ]

    is_tiktok_clean = channel == "tiktok"
    overlays = []
    for idx in range(4):
        ov_im = (Image.new("RGBA", (W, H), (0, 0, 0, 0)) if is_tiktok_clean
                 else _make_scrim_and_overlay(badge, subtitles[idx], caption_lines[idx], frame_labels[idx]))
        ov_arr = np.asarray(ov_im, dtype=np.float32)
        overlays.append((ov_arr[:, :, :3], ov_arr[:, :, 3:4] / 255.0))

    scene_frames = int(SCENE_SEC * FPS)
    fade_frames = int(FADE_SEC * FPS)
    if is_tiktok_clean:
        # TikTok Clean Video Rule: 텍스트 엔드카드(Outro)도 완전 제거하여 처음부터 끝까지 100% 무자막 클린 영상 유지
        outro_rgb = None
        num_segments = 4
        lengths = [scene_frames, scene_frames, scene_frames, scene_frames]
    else:
        outro_rgb = _make_outro_frame(badge, product_name, search_keyword, is_recut=is_recut)
        outro_frames = int(OUTRO_SEC * FPS)
        num_segments = 5
        lengths = [scene_frames, scene_frames, scene_frames, scene_frames, outro_frames]

    starts = [0]
    for i in range(1, num_segments):
        starts.append(starts[i - 1] + lengths[i - 1] - fade_frames)
    total_frames = starts[-1] + lengths[-1]
    total_sec = total_frames / FPS

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "ambient.wav"
        _generate_dark_ambient_wav(wav_path, total_sec)

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{W}x{H}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-i", str(wav_path),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "24",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            "-shortest",
            str(output_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        rng = np.random.default_rng(42)

        def render_scene_frame(scene_idx: int, local_f: int) -> np.ndarray:
            if scene_idx < 4:
                prog = local_f / max(1, scene_frames - 1)
                rgb = _crop_ken_burns(prepared[scene_idx], prog, modes[scene_idx])
                ov_rgb, ov_a = overlays[scene_idx]
                rgb = rgb * (1.0 - ov_a) + ov_rgb * ov_a
            else:
                rgb = outro_rgb.copy()
            # Subtle 35mm monochrome film grain
            grain = rng.normal(0.0, 3.2, (H // 2, W // 2, 1)).astype(np.float32)
            grain = np.repeat(np.repeat(grain, 2, axis=0), 2, axis=1)
            return np.clip(rgb + grain, 0.0, 255.0)

        # Timeline segments: 4 scenes (+ 1 outro on default channel), overlapped by fade_frames
        for f_idx in range(total_frames):
            active = []
            for s_idx in range(num_segments):
                s_start = starts[s_idx]
                s_end = s_start + lengths[s_idx]
                if s_start <= f_idx < s_end:
                    active.append((s_idx, f_idx - s_start))

            if len(active) == 1:
                s_idx, loc = active[0]
                frame = render_scene_frame(s_idx, loc)
            else:
                (s1, loc1), (s2, loc2) = active[0], active[1]
                alpha = loc2 / max(1, fade_frames - 1)
                f1 = render_scene_frame(s1, loc1)
                f2 = render_scene_frame(s2, loc2)
                # Slight dark dip crossfade for editorial gravitas
                frame = f1 * (1.0 - alpha) + f2 * alpha

            # Frame 0 starts at 100% brightness so Reels/Shorts/TikTok auto-thumbnails are crisp (no black frame)
            proc.stdin.write(frame.astype(np.uint8).tobytes())

        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", "ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg 인코딩 실패 (exit {rc}): {stderr[-400:]}")

    return {
        "look_id": look_id,
        "product_name": product_name,
        "output_path": str(output_path),
        "resolution": f"{W}x{H}",
        "fps": FPS,
        "duration_sec": round(total_sec, 2),
        "file_size_mb": round(output_path.stat().st_size / (1024 * 1024), 2),
    }


def main():
    parser = argparse.ArgumentParser(description="Generate 9:16 avant-garde lookbook MP4 from boscono-look 4-frame carousel")
    parser.add_argument("--look-id", required=True, help="대상 look id (예: g01-7378)")
    parser.add_argument("--output", required=True, help="출력 MP4 파일 경로")
    parser.add_argument("--channel", choices=["default", "tiktok"], default="default",
                        help="tiktok이면 영상 내 텍스트 없는 클린 버전으로 렌더링")
    args = parser.parse_args()
    info = render_look_video(args.look_id, Path(args.output), channel=args.channel)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
