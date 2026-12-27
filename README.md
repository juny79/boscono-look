# BOSCONO LOOK — RADICAL AVANT-GARDE ARCHIVE & `@boscono_look` AUTO-SYNC

공식몰 썸네일의 복제가 아니라, 보스코노([boscono.co.kr](https://boscono.co.kr/))의 아방가르드 의류를 **비대칭·부피·사각형·중력·봉제선**의 조형 언어로 파격 재해석하는 디지털 편집실입니다.  
이 사이트에 새로운 이미지와 룩 데이터를 업로드하면 **GitHub Pages 배포와 동시에 공식 에디토리얼 인스타그램 [`@boscono_look`](https://www.instagram.com/boscono_look/)으로 자동 게시**됩니다.

- **Live Website:** https://juny79.github.io/boscono-look/
- **Instagram:** [@boscono_look](https://www.instagram.com/boscono_look/)
- **Official Mall:** https://boscono.co.kr/

---

## 1. 파격 아방가르드 페이지 주요 기능
- **`data/looks.json` 동적 아카이브 엔진:** HTML을 직접 수정하지 않아도 `assets/`에 이미지를 넣고 `data/looks.json`에 항목만 추가하면 **Archive Wall 카드 그리드 + Look Index + 풀스크린 챕터**가 자동 생성됩니다.
- **X-RAY 투시 반전 모드:** 상단 `X-RAY` 버튼 클릭 시 전체 화면과 의류 스틸이 고대비 네거티브 패턴 도면처럼 반전되어 실루엣과 봉제 구조를 극적으로 노출합니다.
- **8대 조형 문법 필터:** `COLUMN(기둥)`, `DELAY(지연)`, `DROP(낙하)`, `AFTERIMAGE(잔향)`, `CROP(절단)`, `ALLEY(골목)`, `NOIR(종결)`, `DRAWING(도면)` 실시간 필터링 및 풀스크린 도면 해부 모달 지원.
- **인스타그램 경유 매출 추적 브릿지:** `@boscono_look`에서 유입된 고객이 사이트 내 쇼핑몰 링크를 클릭하면 `utm_source=ig_boscono_look&utm_medium=look_web_bridge` 파라미터가 자동 보존됩니다.

---

## 2. 웹사이트 이미지 업로드 → `@boscono_look` 인스타 자동 업로드 세팅 (1회 설정)

GitHub 리포지토리(`juny79/boscono-look`)의 **Settings → Secrets and variables → Actions → New repository secret**에 아래 2개의 시크릿만 등록하면 완전 자동화가 활성화됩니다:

| Secret 이름 | 설명 |
|-------------|------|
| `INSTAGRAM_ACCOUNT_ID` | `@boscono_look` 비즈니스/크리에이터 계정의 Instagram Graph User ID (숫자, 예: `178414...`) |
| `META_ACCESS_TOKEN` | `instagram_basic`, `instagram_content_publish` 권한이 포함된 Meta 장기(Long-Lived) 액세스 토큰 |

### 지속 업데이트 방법 (2가지)
1. **에이전트 CLI 원클릭 추가 (`boscono_agent` 사용 시):**
   ```bash
   python main.py --add-look "새이미지경로.jpg" 7657 DELAY --push
   ```
2. **GitHub 웹 또는 Git 직접 업로드:**
   - `assets/` 폴더에 새 이미지 업로드 → `data/looks.json`의 `"looks"` 배열 끝에 새 항목 추가(`"synced": false`) → `main` 브랜치 커밋/푸시.
   - `.github/workflows/pages.yml`이 자동으로 ① GitHub Pages 배포 → ② `scripts/sync_to_instagram.py` 실행하여 `@boscono_look` 피드 업로드 → ③ 중복 방지를 위해 `"synced": true` 자동 기록.


---

## TikTok 전용 클린 영상 규칙

TikTok은 상단 검색창과 하단 계정명·캡션·AI 라벨, 우측 액션 버튼이 영상 위에 겹칩니다. 영상 안 텍스트를 다른 위치로 옮기면 상품을 가리므로, TikTok에는 **영상 내 텍스트가 없는 클린 버전**만 배포합니다.

- 생성: `python scripts/generate_reel_video.py --look-id <look_id> --channel tiktok --output assets/videos/tiktok/<look_id>.mp4`
- 클린 버전은 원본 이미지를 자르지 않고 전체 실루엣을 보여주며, 위아래는 흐린 배경으로 채워 TikTok UI가 상품이 아닌 배경 위에 겹치게 합니다.
- 훅·상품명·해시태그는 영상 자막이 아니라 TikTok 캡션으로 전달하고, AI 생성 콘텐츠 표시를 켭니다.
- `scripts/sync_video_channels.py`는 `video_sync.tiktok_video_path` 또는 `assets/videos/tiktok/<look_id>.mp4`가 있을 때만 TikTok으로 보내며, 없으면 일반 텍스트 영상으로 대체하지 않고 건너뜁니다.
