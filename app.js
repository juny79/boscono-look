/**
 * BOSCONO LOOK — Dynamic Avant-Garde Style Archive & @boscono_look Attribution Engine
 * data/looks.json 에 새 아방가르드 룩과 이미지를 추가하면:
 *   1) Archive Wall 카드 그리드, Index, 풀스크린 Chapters 가 자동으로 렌더링된다.
 *   2) X-RAY 투시 모드, 조형 라벨 필터링, 풀스크린 도면 해부 라이트박스가 작동한다.
 *   3) @boscono_look 인스타그램에서 유입된 트래픽을 감지해 공식몰(boscono.co.kr) 결제 링크에 경유 UTM을 자동 보존한다.
 */
(function () {
  const cur = document.getElementById('cur');
  const clock = document.getElementById('clock');
  const flash = document.getElementById('flash');
  const stamp = document.getElementById('heroStamp');
  const frameMeta = document.getElementById('frameMeta');
  const fill = document.getElementById('barFill');
  const xrayBtn = document.getElementById('xrayBtn');
  const wallGrid = document.getElementById('wallGrid');
  const indexList = document.getElementById('indexList');
  const looksContainer = document.getElementById('looks');
  const lookCountLabel = document.getElementById('lookCountLabel');
  const modal = document.getElementById('lookModal');
  const modalImg = document.getElementById('modalImg');
  const modalBody = document.getElementById('modalBody');
  const modalClose = document.getElementById('modalClose');

  let allLooks = [];
  let activeFilter = 'ALL';

  function cutFlash() {
    if (!flash) return;
    flash.classList.remove('on');
    void flash.offsetWidth;
    flash.classList.add('on');
  }

  // @boscono_look 인스타그램 유입 감지 → 몰 결제 URL에 경유 귀속 보존
  function decorateMallUrl(rawUrl) {
    const params = new URLSearchParams(window.location.search);
    const incomingSrc = params.get('utm_source') || params.get('ref') || '';
    if (!incomingSrc.includes('boscono_look') && !incomingSrc.includes('instagram')) {
      return rawUrl;
    }
    try {
      const subMedium = params.get('utm_medium') || 'ig_editorial';
      const u = new URL(rawUrl);
      const origContent = u.searchParams.get('utm_content') || 'look';
      u.searchParams.set('utm_source', 'ig_boscono_look');
      u.searchParams.set('utm_medium', 'look_web_bridge');
      u.searchParams.set('utm_content', origContent + '__via_' + subMedium);
      return u.toString();
    } catch (_) {
      return rawUrl;
    }
  }

  // X-RAY 파격 투시 반전 토글
  if (xrayBtn) {
    xrayBtn.addEventListener('click', () => {
      document.body.classList.toggle('xray');
      xrayBtn.classList.toggle('active');
      cutFlash();
    });
  }

  // 히어로 스틸 자동 전환
  const heroImgs = [...document.querySelectorAll('#heroStill img')];
  const labels = ['LOOK 01 — COLUMN', 'LOOK 02 — DELAY', 'LOOK 04 — AFTERIMAGE', 'LOOK 07 — NOIR'];
  const codes = ['01', '02', '04', '07'];
  let hi = 0;

  function setHero(i) {
    if (!heroImgs.length) return;
    heroImgs.forEach((img, k) => img.classList.toggle('on', k === i));
    if (stamp) stamp.textContent = labels[i] || 'BOSCONO LOOK';
    if (frameMeta) frameMeta.textContent = 'Cut ' + (codes[i] || '00') + ' / ' + String(allLooks.length || 8).padStart(2, '0');
    if (cur) cur.querySelector('b').textContent = codes[i] || '00';
    cutFlash();
  }
  setInterval(() => {
    hi = (hi + 1) % heroImgs.length;
    setHero(hi);
  }, 4200);

  // 모달 열기/닫기 (다중 캐러셀 슬라이드 지원)
  function openModal(item) {
    if (!modal) return;
    const slides = (item.carousel_images && item.carousel_images.length) ? item.carousel_images : [item.image];
    modalImg.src = slides[0];
    modalImg.alt = item.product_name;
    const trackedMallUrl = decorateMallUrl(item.mall_url);
    const slideBtns = slides.length > 1
      ? `<div class="cta-row" style="margin-top:14px">${slides.map((s, idx) => `<button class="pill${idx === 0 ? ' active' : ''}" type="button" data-slide-src="${s}">FRAME 0${idx + 1}</button>`).join('')}</div>`
      : '';

    modalBody.innerHTML = `
      <p class="k">${item.issue} · CUT ${item.cut_no} / ${item.cut_label}</p>
      <h2 style="white-space:pre-line">${item.headline}</h2>
      <p class="thesis-quote">${item.avantgarde_thesis}</p>
      <p class="note">${item.note}</p>
      <div class="spec-box"><strong>ARCHIVE SPEC · #${item.product_no}</strong><br/>${item.product_name}<br/>${item.spec}</div>
      ${slideBtns}
      <div class="cta-row">
        <a class="pill" href="${trackedMallUrl}" target="_blank" rel="noopener">${item.cta_word} · 공식몰 피스 보기 ↗</a>
        <a class="pill" href="https://www.instagram.com/boscono_look/" target="_blank" rel="noopener">@boscono_look ↗</a>
      </div>
    `;
    modalBody.querySelectorAll('[data-slide-src]').forEach((btn) => {
      btn.addEventListener('click', () => {
        modalImg.src = btn.dataset.slideSrc;
        modalBody.querySelectorAll('[data-slide-src]').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        cutFlash();
      });
    });
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    cutFlash();
  }

  function closeModal() {
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }
  if (modalClose) modalClose.addEventListener('click', closeModal);
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
  });

  // IntersectionObserver 등록
  function observeAnimations() {
    const io = new IntersectionObserver(
      (es) => es.forEach((e) => { if (e.isIntersecting) e.target.classList.add('show'); }),
      { threshold: 0.14 }
    );
    document.querySelectorAll('.in').forEach((el) => io.observe(el));

    const spy = new IntersectionObserver(
      (es) => {
        es.forEach((e) => {
          if (!e.isIntersecting) return;
          const id = e.target.dataset.n;
          if (id && cur) cur.querySelector('b').textContent = id;
        });
      },
      { threshold: 0.4 }
    );
    document.querySelectorAll('[data-n]').forEach((el) => spy.observe(el));
  }

  // 동적 렌더링
  function renderArchive() {
    const filtered = activeFilter === 'ALL'
      ? allLooks
      : allLooks.filter((l) => l.cut_label === activeFilter);

    if (lookCountLabel) {
      lookCountLabel.textContent = `${filtered.length} AVANT-GARDE CUTS · @BOSCONO_LOOK SYNC`;
    }

    // 1. Archive Wall 카드 렌더링 (최신 업로드 컷이 인스타그램 피드처럼 최상단 좌측에 먼저 노출)
    if (wallGrid) {
      const wallItems = [...filtered].sort((a, b) => Number(b.cut_no) - Number(a.cut_no));
      wallGrid.innerHTML = wallItems
        .map((item) => {
          const syncLabel = item.ig_sync && item.ig_sync.synced ? 'IG SYNCED ✓' : '@boscono_look READY';
          return `
          <article class="wall-card in" data-id="${item.id}" data-n="${item.cut_no}">
            <div class="frame" data-open="${item.id}">
              <img src="${item.image}" alt="${item.product_name}" loading="lazy"/>
              <span class="cut-tag">${item.cut_no} · ${item.cut_label}</span>
              <span class="ig-badge">${syncLabel}</span>
            </div>
            <div class="meta-box">
              <h3>${item.headline}</h3>
              <p class="thesis">${item.avantgarde_thesis}</p>
              <div class="card-foot">
                <span>${item.product_name} · #${item.product_no}</span>
                <a class="pill" href="#${item.id}">Cut ↓</a>
              </div>
            </div>
          </article>`;
        })
        .join('');

      wallGrid.querySelectorAll('[data-open]').forEach((el) => {
        el.addEventListener('click', () => {
          const found = allLooks.find((x) => x.id === el.dataset.open);
          if (found) openModal(found);
        });
      });
    }

    // 2. Index 리스트 렌더링
    if (indexList) {
      indexList.innerHTML = allLooks
        .map(
          (item) => `
        <a class="row" href="#${item.id}" data-n="${item.cut_no}">
          <span class="no">${item.cut_no}</span>
          <span class="nm">${item.ko_label} <small class="en" style="font-size:11px;opacity:.65;margin-left:6px">${item.cut_label}</small></span>
          <span class="why">${item.product_name} — ${item.avantgarde_thesis}</span>
          <span class="go">${item.issue}</span>
          <span class="thumb"><img src="${item.image}" alt="" loading="lazy"/></span>
        </a>`
        )
        .join('');
    }

    // 3. 풀스크린 챕터 스트림 렌더링
    if (looksContainer) {
      looksContainer.innerHTML = filtered
        .map((item) => {
          const mallHref = decorateMallUrl(item.mall_url);
          const revClass = item.reverse_layout ? ' reverse' : '';
          const slashClass = item.slash_accent ? ' slash' : '';
          const stillHtml = `<div class="still" data-modal="${item.id}"><img src="${item.image}" alt="${item.product_name}" loading="lazy"/></div>`;
          const textHtml = `
            <div class="text">
              <p class="num">${item.issue} · LOOK ${item.cut_no} / ${item.cut_label}</p>
              <h2 class="in${slashClass}" style="white-space:pre-line">${item.headline}</h2>
              <p class="thesis-quote">${item.avantgarde_thesis}</p>
              <p class="note">${item.note}</p>
              <div class="spec-box">${item.spec}</div>
              <p class="sku">${item.product_name} · SKU #${item.product_no}</p>
              <div class="cta-row">
                <a class="pill cta" href="${mallHref}" target="_blank" rel="noopener">${item.cta_word} · 공식몰 상세 ↗</a>
                <button class="pill cta" type="button" data-modal="${item.id}">도면 확대</button>
              </div>
            </div>`;
          return `<section class="chapter${revClass}" id="${item.id}" data-n="${item.cut_no}">
            ${item.reverse_layout ? textHtml + stillHtml : stillHtml + textHtml}
          </section>`;
        })
        .join('');

      looksContainer.querySelectorAll('[data-modal]').forEach((el) => {
        el.addEventListener('click', () => {
          const found = allLooks.find((x) => x.id === el.dataset.modal);
          if (found) openModal(found);
        });
      });
    }

    observeAnimations();

    // URL 해시(#l02 등)로 직접 진입한 경우 해당 섹션으로 즉시 이동
    if (window.location.hash) {
      const targetEl = document.querySelector(window.location.hash);
      if (targetEl) {
        setTimeout(() => targetEl.scrollIntoView({ behavior: 'smooth' }), 120);
      }
    }
  }

  // 필터 버튼 이벤트
  document.querySelectorAll('#filterBar .chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#filterBar .chip').forEach((b) => b.classList.remove('on'));
      btn.classList.add('on');
      activeFilter = btn.dataset.filter || 'ALL';
      cutFlash();
      renderArchive();
    });
  });

  // data/looks.json 로드
  fetch('data/looks.json', { cache: 'no-store' })
    .then((r) => r.json())
    .then((data) => {
      allLooks = data.looks || [];
      renderArchive();
    })
    .catch((err) => {
      console.error('Failed to load looks.json:', err);
      if (lookCountLabel) lookCountLabel.textContent = 'ARCHIVE OFFLINE';
    });

  // 커서 & 패럴랙스 & 시계
  window.addEventListener('mousemove', (e) => {
    if (cur) {
      cur.style.left = e.clientX + 'px';
      cur.style.top = e.clientY + 'px';
    }
    const on = document.querySelector('#heroStill img.on');
    if (on) {
      const x = (e.clientX / innerWidth - 0.5) * 14;
      const y = (e.clientY / innerHeight - 0.5) * 9;
      on.style.transform = 'scale(1.12) translate(' + x + 'px,' + y + 'px)';
    }
  });

  function tick() {
    const d = new Date();
    const p = (v) => String(v).padStart(2, '0');
    if (clock) clock.textContent = p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
    const max = document.documentElement.scrollHeight - innerHeight;
    if (fill) fill.style.height = (max > 0 ? (scrollY / max) * 100 : 0) + '%';
  }
  tick();
  setInterval(tick, 250);
})();
