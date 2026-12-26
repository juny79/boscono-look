/**
 * BOSCONO LOOK — 4-Layer Architectural Grammar Rooms Engine (G01 ~ G08)
 * ──────────────────────────────────────────────────────────────────────
 * 무작위 일련번호 나열을 방지하고 8대 조형 문법 전시실(G01~G08) 단위로 의류를 구조화한다:
 *   - Layer 1: Latest Drop Spotlight (신규 재해석 1~3개 피스 집중 조명)
 *   - Layer 2: 8 Grammar Rooms Matrix (2x4 고정 전시실 타일 & 수납 피스 수 표시)
 *   - Layer 3: Clustered Room Gallery (무작위 혼재 없이 G01~G08 섹션별 그룹핑 또는 선택 전시실 집중 그리드)
 *   - Layer 4: 8 Flagship Chapters (스크롤 폭발 방지를 위해 대표작 8편만 고정 + 동일 방 소속 피스 썸네일 바)
 */
(function () {
  const cur = document.getElementById('cur');
  const clock = document.getElementById('clock');
  const flash = document.getElementById('flash');
  const stamp = document.getElementById('heroStamp');
  const frameMeta = document.getElementById('frameMeta');
  const fill = document.getElementById('barFill');
  const xrayBtn = document.getElementById('xrayBtn');

  const spotlightContainer = document.getElementById('spotlightContainer');
  const roomsMatrix = document.getElementById('roomsMatrix');
  const resetRoomsBtn = document.getElementById('resetRoomsBtn');
  const chipBar = document.getElementById('chipBar');
  const clusteredGallery = document.getElementById('clusteredGallery');
  const looksContainer = document.getElementById('looks');
  const lookCountLabel = document.getElementById('lookCountLabel');

  const modal = document.getElementById('lookModal');
  const modalImg = document.getElementById('modalImg');
  const modalBody = document.getElementById('modalBody');
  const modalClose = document.getElementById('modalClose');

  let grammars = [];
  let allLooks = [];
  let activeGrammar = 'ALL'; // 'ALL', 'RECUT', or 'G01'..'G08'

  function isRecutItem(item) {
    if (!item) return false;
    return Boolean(
      item.is_flagship ||
      item.is_reinterpretation ||
      item.edition_type === 'FLAGSHIP_RECUT' ||
      (item.status_badge && item.status_badge.includes('RE-CUT')) ||
      (item.label_line && item.label_line.includes('MUTATION'))
    );
  }

  function cutFlash() {
    if (!flash) return;
    flash.classList.remove('on');
    void flash.offsetWidth;
    flash.classList.add('on');
  }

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

  if (xrayBtn) {
    xrayBtn.addEventListener('click', () => {
      document.body.classList.toggle('xray');
      xrayBtn.classList.toggle('active');
      cutFlash();
    });
  }

  // 히어로 스틸 로테이션
  const heroImgs = [...document.querySelectorAll('#heroStill img')];
  const heroLabels = [
    'G08 · DRAWING — B-LABEL',
    'G01 · COLUMN — 기둥',
    'G02 · DELAY — 지연',
    'G04 · AFTERIMAGE — 잔향',
  ];
  const heroCodes = ['G08', 'G01', 'G02', 'G04'];
  let hi = 0;

  function setHero(i) {
    if (!heroImgs.length) return;
    heroImgs.forEach((img, k) => img.classList.toggle('on', k === i));
    if (stamp) stamp.textContent = heroLabels[i] || 'BOSCONO LOOK';
    if (frameMeta) frameMeta.textContent = `${heroCodes[i]} · ${allLooks.length || 9} ARCHIVED PIECES`;
    if (cur) cur.querySelector('b').textContent = heroCodes[i] || 'G00';
    cutFlash();
  }
  setInterval(() => {
    hi = (hi + 1) % heroImgs.length;
    setHero(hi);
  }, 4400);

  // 모달 열기/닫기
  function openModal(item, startSlideIdx) {
    if (!modal || !item) return;
    const slides = item.carousel_images && item.carousel_images.length ? item.carousel_images : [item.image];
    const initIdx = Math.min(Math.max(0, Number(startSlideIdx) || 0), slides.length - 1);
    modalImg.src = slides[initIdx];
    modalImg.alt = item.product_name;
    const trackedMallUrl = decorateMallUrl(item.mall_url);
    const roomNo = String(item.room_piece_no || 1).padStart(2, '0');
    const gCode = item.grammar_code || 'G08';

    const slideBtns = slides.length > 1
      ? `<div class="cta-row" style="margin-top:14px">${slides
          .map((s, idx) => `<button class="pill${idx === initIdx ? ' active' : ''}" type="button" data-slide-src="${s}">FRAME 0${idx + 1}</button>`)
          .join('')}</div>`
      : '';

    const recutModalBanner = isRecutItem(item)
      ? `<div class="recut-banner"><em>✦ FLAGSHIP RE-CUT</em> <span>아방가르드 파격 재해석 디자인</span></div>`
      : `<div class="orig-banner"><em>▪ ORIGINAL ARCHIVE</em> <span>보스코노 공식몰 판매 원작 실루엣</span></div>`;
    const recutModalNotice = isRecutItem(item)
      ? `<div class="recut-notice">※ [FLAGSHIP RE-CUT] 본 비주얼은 보스코노 공식몰 판매 원작(<strong>${item.product_name}</strong>)의 핵심 구조를 바탕으로 아방가르드 정신을 극대화해 해체·변이시킨 파격 컨셉 아트워크입니다. 실제 판매 의류의 원작 디테일은 공식몰에서 확인하세요.</div>`
      : '';

    modalBody.innerHTML = `
      ${recutModalBanner}
      <p class="k">ROOM ${gCode} [${item.cut_label} : ${item.ko_label}] — PIECE #${roomNo}</p>
      <h2 style="white-space:pre-line">${item.headline}</h2>
      <p class="thesis-quote">${item.avantgarde_thesis}</p>
      <p class="note">${item.note}</p>
      ${recutModalNotice}
      <div class="spec-box">
        <strong>ARCHIVE SPEC · SKU #${item.product_no} (${item.label_line || 'BOSCONO'})</strong><br/>
        ${item.product_name}<br/>${item.spec}
      </div>
      ${slideBtns}
      <div class="cta-row">
        <a class="pill active" href="${trackedMallUrl}" target="_blank" rel="noopener">${item.cta_word} · 공식몰 피스 보기 ↗</a>
        <button class="pill" type="button" data-jump-room="${gCode}">${gCode} 전시실 전체 보기</button>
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

    const jumpBtn = modalBody.querySelector('[data-jump-room]');
    if (jumpBtn) {
      jumpBtn.addEventListener('click', () => {
        closeModal();
        selectGrammarRoom(jumpBtn.dataset.jumpRoom, true);
      });
    }

    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    modal.scrollTop = 0;
    document.body.classList.add('modal-open');
    cutFlash();
  }

  function closeModal() {
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('modal-open');
  }
  if (modalClose) modalClose.addEventListener('click', closeModal);
  if (modal) {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });
  }
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
  });

  function observeAnimations() {
    const io = new IntersectionObserver(
      (es) => es.forEach((e) => { if (e.isIntersecting) e.target.classList.add('show'); }),
      { threshold: 0.1 }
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
      { threshold: 0.35 }
    );
    document.querySelectorAll('[data-n]').forEach((el) => spy.observe(el));
  }

  // 전시실 선택 핸들러
  function selectGrammarRoom(code, scrollToGallery) {
    activeGrammar = code || 'ALL';
    cutFlash();
    renderRoomsMatrix();
    renderChipBar();
    renderClusteredGallery();
    if (resetRoomsBtn) {
      resetRoomsBtn.classList.toggle('active', activeGrammar === 'ALL');
    }
    if (scrollToGallery) {
      const gEl = document.getElementById('gallery');
      if (gEl) gEl.scrollIntoView({ behavior: 'smooth' });
    }
  }

  if (resetRoomsBtn) {
    resetRoomsBtn.addEventListener('click', () => selectGrammarRoom('ALL', false));
  }

  // [Layer 1] Latest Drop Spotlight 렌더링 (기존 좌측 2컷 + 우측 설명 가로형 구성 복원 & 최신 3개 상품 상시 노출)
  function renderSpotlight() {
    if (!spotlightContainer) return;
    const nonSeedLooks = allLooks.filter((x) => !x.is_flagship);
    const pool = nonSeedLooks.length ? nonSeedLooks : allLooks;
    let targets = pool.filter((x) => x.is_latest_drop).slice(-3).reverse();
    if (targets.length < 3) {
      const seenIds = new Set(targets.map((x) => x.id));
      const seenSkus = new Set(targets.map((x) => x.product_no));
      for (let i = pool.length - 1; i >= 0 && targets.length < 3; i--) {
        if (!seenIds.has(pool[i].id) && !seenSkus.has(pool[i].product_no)) {
          targets.push(pool[i]);
          seenIds.add(pool[i].id);
          seenSkus.add(pool[i].product_no);
        }
      }
      for (let i = pool.length - 1; i >= 0 && targets.length < 3; i--) {
        if (!seenIds.has(pool[i].id)) {
          targets.push(pool[i]);
          seenIds.add(pool[i].id);
        }
      }
    }

    spotlightContainer.innerHTML = targets
      .map((item) => {
        const slides = item.carousel_images && item.carousel_images.length ? item.carousel_images : [item.image];
        const extraCount = Math.max(0, slides.length - 2);
        const framesHtml = slides
          .slice(0, 2)
          .map(
            (src, idx) => `
            <div class="sp-img" data-open="${item.id}" data-frame-idx="${idx}">
              <img src="${src}" alt="${item.product_name}" loading="lazy"/>
              <span class="sp-label">FRAME 0${idx + 1}</span>
              ${idx === 1 && extraCount > 0 ? `<span class="sp-more-badge">+${extraCount} CUTS</span>` : ''}
            </div>`
          )
          .join('');
        const singleCls = slides.length === 1 ? ' single' : '';
        const roomNo = String(item.room_piece_no || 1).padStart(2, '0');
        const mallHref = decorateMallUrl(item.mall_url);
        const recutSpBanner = isRecutItem(item)
          ? `<div class="recut-banner"><em>✦ FLAGSHIP RE-CUT</em> <span>아방가르드 파격 재해석 디자인</span></div>`
          : `<div class="orig-banner"><em>▪ ORIGINAL ARCHIVE</em> <span>보스코노 공식몰 판매 원작 실루엣</span></div>`;

        return `
        <article class="spotlight-box in" data-n="${item.grammar_code}">
          <div class="spotlight-frames${singleCls}">${framesHtml}</div>
          <div class="spotlight-info">
            ${recutSpBanner}
            <div class="room-assign-pill">ASSIGNED ROOM → ${item.grammar_code} · ${item.cut_label} (${item.ko_label}) / PIECE #${roomNo}</div>
            <h3>${item.headline}</h3>
            <p class="thesis-quote">${item.avantgarde_thesis}</p>
            <p class="note">${item.note}</p>
            <div class="spec-box">
              <strong>${item.product_name} · SKU #${item.product_no}</strong><br/>${item.spec}
            </div>
            <div class="cta-row">
              <button class="pill active" type="button" data-open="${item.id}" data-frame-idx="0">도면 상세 해부</button>
              <button class="pill" type="button" data-room-jump="${item.grammar_code}">${item.grammar_code} 전시실 보기 ↓</button>
              <a class="pill" href="${mallHref}" target="_blank" rel="noopener">공식몰 바로가기 ↗</a>
            </div>
          </div>
        </article>`;
      })
      .join('');

    spotlightContainer.querySelectorAll('[data-open]').forEach((el) => {
      el.addEventListener('click', () =>
        openModal(
          allLooks.find((x) => x.id === el.dataset.open),
          Number(el.dataset.frameIdx || 0)
        )
      );
    });
    spotlightContainer.querySelectorAll('[data-room-jump]').forEach((el) => {
      el.addEventListener('click', () => selectGrammarRoom(el.dataset.roomJump, true));
    });
    observeAnimations();
  }

  // [Layer 2] 8 Grammar Rooms 2x4 Matrix 렌더링
  function renderRoomsMatrix() {
    if (!roomsMatrix) return;
    roomsMatrix.innerHTML = grammars
      .map((g) => {
        const roomPieces = allLooks.filter((x) => x.grammar_code === g.code);
        const count = roomPieces.length;
        const isActive = activeGrammar === g.code;
        const multiCls = count > 1 ? ' multi' : '';
        return `
        <button class="room-tile${isActive ? ' active' : ''}" type="button" data-room="${g.code}" data-n="${g.code}">
          <div class="rt-visual">
            <img src="${g.cover_image}" alt="${g.ko_label}" loading="lazy"/>
            <span class="rt-code">${g.code}</span>
            <span class="rt-count${multiCls}">${count} ${count === 1 ? 'PIECE' : 'PIECES'}</span>
          </div>
          <div class="rt-body">
            <div class="rt-title">${g.ko_label} <span class="en">${g.cut_label}</span></div>
            <p class="rt-desc">${g.definition}</p>
            <div class="rt-targets">${g.target_garments}</div>
          </div>
        </button>`;
      })
      .join('');

    roomsMatrix.querySelectorAll('[data-room]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextCode = activeGrammar === btn.dataset.room ? 'ALL' : btn.dataset.room;
        selectGrammarRoom(nextCode, true);
      });
    });
  }

  // Sticky Filter Chips 렌더링
  function renderChipBar() {
    if (!chipBar) return;
    const recutCnt = allLooks.filter(isRecutItem).length;
    const origCnt = allLooks.length - recutCnt;
    const allBtn = `<button class="chip${activeGrammar === 'ALL' ? ' on' : ''}" type="button" data-chip="ALL">ALL 8 ROOMS (${allLooks.length})</button>`;
    const recutBtn = `<button class="chip recut-chip${activeGrammar === 'RECUT' ? ' on' : ''}" type="button" data-chip="RECUT">✦ FLAGSHIP RE-CUT · 파격 재해석 (${recutCnt})</button>`;
    const origBtn = `<button class="chip orig-chip${activeGrammar === 'ORIG' ? ' on' : ''}" type="button" data-chip="ORIG">▪ ORIGINAL ARCHIVE · 원작 실루엣 (${origCnt})</button>`;
    const roomBtns = grammars
      .map((g) => {
        const cnt = allLooks.filter((x) => x.grammar_code === g.code).length;
        return `<button class="chip${activeGrammar === g.code ? ' on' : ''}" type="button" data-chip="${g.code}">${g.code} · ${g.ko_label} (${cnt})</button>`;
      })
      .join('');
    chipBar.innerHTML = allBtn + recutBtn + origBtn + roomBtns;

    chipBar.querySelectorAll('[data-chip]').forEach((btn) => {
      btn.addEventListener('click', () => selectGrammarRoom(btn.dataset.chip, false));
    });
  }

  // [Layer 3] Clustered Room Gallery 렌더링 (무작위 나열 금지 — G01~G08 클러스터 정돈)
  function renderClusteredGallery() {
    if (!clusteredGallery) return;
    const targetGrammars = (activeGrammar === 'ALL' || activeGrammar === 'RECUT' || activeGrammar === 'ORIG')
      ? grammars
      : grammars.filter((g) => g.code === activeGrammar);

    let totalShown = 0;
    clusteredGallery.innerHTML = targetGrammars
      .map((g) => {
        const pieces = allLooks
          .filter((x) => {
            if (x.grammar_code !== g.code) return false;
            if (activeGrammar === 'RECUT') return isRecutItem(x);
            if (activeGrammar === 'ORIG') return !isRecutItem(x);
            return true;
          })
          .sort((a, b) => Number(b.room_piece_no || 1) - Number(a.room_piece_no || 1)); // 방 내부에서는 최신 피스가 좌측 1번에 배치
        if (!pieces.length) return '';
        totalShown += pieces.length;

        const cardsHtml = pieces
          .map((item) => {
            const roomNo = String(item.room_piece_no || 1).padStart(2, '0');
            const frameCnt = item.carousel_images ? item.carousel_images.length : 1;
            const recut = isRecutItem(item);
            const statusText = recut
              ? 'FLAGSHIP RE-CUT'
              : (item.is_latest_drop ? 'ORIGINAL · NEW' : 'ORIGINAL ARCHIVE');
            const statusCls = recut ? ' recut' : (item.is_latest_drop ? ' new' : '');
            const recutRibbon = recut
              ? `<span class="recut-ribbon"><i>✦</i> 아방가르드 파격 재해석</span>`
              : '';
            return `
            <article class="wall-card in" id="card-${item.id}" data-n="${g.code}">
              <div class="frame" data-open="${item.id}">
                <img src="${item.image}" alt="${item.product_name}" loading="lazy"/>
                <span class="cut-tag"><em>${g.code}</em> · ${g.cut_label} #${roomNo}</span>
                <span class="status-tag${statusCls}">${statusText}</span>
                ${recutRibbon}
                ${frameCnt > 1 ? `<span class="frames-pill">${frameCnt} FRAMES</span>` : ''}
              </div>
              <div class="meta-box">
                <h4>${item.headline}</h4>
                <p class="thesis">${item.avantgarde_thesis}</p>
                <p class="spec-mini">${item.spec}</p>
                <div class="card-foot">
                  <span>${item.product_name} · #${item.product_no}</span>
                  <button class="pill" type="button" data-open="${item.id}">Inspect ↗</button>
                </div>
              </div>
            </article>`;
          })
          .join('');

        return `
        <div class="grammar-cluster" id="room-${g.code}">
          <div class="cluster-head">
            <div class="ch-left">
              <span class="ch-kicker">GRAMMAR ROOM ${g.code} / ${g.cut_label}</span>
              <h3>${g.ko_label} — ${g.cut_label}</h3>
              <p class="ch-def">${g.definition} (${g.target_garments})</p>
            </div>
            <div class="ch-meta">${pieces.length} ARCHIVED ${pieces.length === 1 ? 'PIECE' : 'PIECES'} · <a href="#${g.chapter_anchor}" style="text-decoration:underline">Flagship Chapter ↓</a></div>
          </div>
          <div class="wall-grid">${cardsHtml}</div>
        </div>`;
      })
      .join('');

    if (lookCountLabel) {
      lookCountLabel.textContent =
        activeGrammar === 'ALL'
          ? `8 GRAMMAR ROOMS · ${totalShown} TOTAL PIECES`
          : activeGrammar === 'RECUT'
            ? `✦ FLAGSHIP RE-CUT · ${totalShown} REINTERPRETED PIECES`
            : activeGrammar === 'ORIG'
              ? `▪ ORIGINAL ARCHIVE · ${totalShown} MALL SILHOUETTE PIECES`
              : `ROOM ${activeGrammar} · ${totalShown} ${totalShown === 1 ? 'PIECE' : 'PIECES'}`;
    }

    clusteredGallery.querySelectorAll('[data-open]').forEach((el) => {
      el.addEventListener('click', () => openModal(allLooks.find((x) => x.id === el.dataset.open)));
    });

    observeAnimations();
  }

  // [Layer 4] 8 Flagship Chapters 렌더링 (무한 증식 방지: 대표 8컷만 + 동일 방 서브 피스 바)
  function renderFlagshipChapters() {
    if (!looksContainer) return;
    const flagships = allLooks.filter((x) => x.is_flagship);

    looksContainer.innerHTML = flagships
      .map((item) => {
        const mallHref = decorateMallUrl(item.mall_url);
        const revClass = item.reverse_layout ? ' reverse' : '';
        const slashClass = item.slash_accent ? ' slash' : '';
        const gCode = item.grammar_code || 'G01';
        const siblings = allLooks.filter((x) => x.grammar_code === gCode);

        const siblingsHtml =
          siblings.length > 1
            ? `
          <div class="room-siblings">
            <p class="rs-label">ALL PIECES IN ROOM ${gCode} · ${item.cut_label} (${siblings.length})</p>
            <div class="rs-list">
              ${siblings
                .map(
                  (sib) => `
                <button class="rs-item" type="button" data-modal="${sib.id}">
                  <img src="${sib.image}" alt="${sib.product_name}" loading="lazy"/>
                  <div>
                    <small>${gCode} #0${sib.room_piece_no || 1} · ${isRecutItem(sib) ? '✦ RE-CUT' : 'ORIGINAL'}</small>
                    ${sib.product_name}
                  </div>
                </button>`
                )
                .join('')}
            </div>
          </div>`
            : '';

        const stillHtml = `<div class="still" data-modal="${item.id}"><img src="${item.image}" alt="${item.product_name}" loading="lazy"/></div>`;
        const textHtml = `
          <div class="text">
            <p class="num">✦ FLAGSHIP RE-CUT · 아방가르드 파격 재해석 — ${gCode} / ${item.cut_label} (${item.ko_label})</p>
            <h2 class="in${slashClass}" style="white-space:pre-line">${item.headline}</h2>
            <p class="thesis-quote">${item.avantgarde_thesis}</p>
            <p class="note">${item.note}</p>
            <div class="spec-box">${item.spec}</div>
            <p class="sku">${item.product_name} · SKU #${item.product_no}</p>
            <div class="cta-row">
              <a class="pill cta" href="${mallHref}" target="_blank" rel="noopener">${item.cta_word} · 공식몰 상세 ↗</a>
              <button class="pill cta" type="button" data-modal="${item.id}">도면 확대</button>
            </div>
            ${siblingsHtml}
          </div>`;

        return `<section class="chapter${revClass}" id="${item.id}" data-n="${gCode}">
          ${item.reverse_layout ? textHtml + stillHtml : stillHtml + textHtml}
        </section>`;
      })
      .join('');

    looksContainer.querySelectorAll('[data-modal]').forEach((el) => {
      el.addEventListener('click', () => openModal(allLooks.find((x) => x.id === el.dataset.modal)));
    });
  }

  // URL 해시 처리 (#l01~#l08, #room-G08, #g08-7724 및 레거시 #l09 완벽 호환)
  function handleInitialHash() {
    const rawHash = (window.location.hash || '').replace('#', '').trim();
    if (!rawHash) return;

    const matchedItem = allLooks.find((x) => x.id === rawHash || x.legacy_anchor === rawHash);
    if (matchedItem && !matchedItem.is_flagship) {
      selectGrammarRoom(matchedItem.grammar_code, true);
      setTimeout(() => openModal(matchedItem), 250);
      return;
    }

    if (rawHash.toUpperCase().startsWith('G0')) {
      selectGrammarRoom(rawHash.toUpperCase(), true);
      return;
    }

    const targetEl = document.getElementById(rawHash);
    if (targetEl) {
      setTimeout(() => targetEl.scrollIntoView({ behavior: 'smooth' }), 150);
    }
  }

  fetch('data/looks.json', { cache: 'no-store' })
    .then((r) => r.json())
    .then((data) => {
      grammars = data.grammars || [];
      allLooks = data.looks || [];
      renderSpotlight();
      renderRoomsMatrix();
      renderChipBar();
      renderClusteredGallery();
      renderFlagshipChapters();
      observeAnimations();
      handleInitialHash();
    })
    .catch((err) => {
      console.error('Failed to load looks.json:', err);
      if (lookCountLabel) lookCountLabel.textContent = 'ARCHIVE OFFLINE';
    });

  // ── BOSCONO AVANT-GARDE CURSOR ENGINE (0ms Pinpoint + DELAY Blade + Slash Click) ──
  const curCore = document.getElementById('curCore');
  const curLabel = cur ? cur.querySelector('i') : null;
  let mx = -100, my = -100, bx = -100, by = -100;
  let cursorReady = false;

  function animateBlade() {
    if (cur && cursorReady) {
      bx += (mx - bx) * 0.22;
      by += (my - by) * 0.22;
      cur.style.left = bx + 'px';
      cur.style.top = by + 'px';
    }
    requestAnimationFrame(animateBlade);
  }
  requestAnimationFrame(animateBlade);

  window.addEventListener('mousemove', (e) => {
    mx = e.clientX;
    my = e.clientY;
    if (!cursorReady) {
      bx = mx;
      by = my;
      cursorReady = true;
    }
    if (curCore) {
      curCore.style.left = mx + 'px';
      curCore.style.top = my + 'px';
      curCore.classList.add('visible');
    }
    if (cur) cur.classList.add('visible');

    // 호버 요소별 아방가르드 상태 전환
    const target = e.target;
    const isAction = !!(target && target.closest && target.closest('a, button, .pill, .chip, .room-tile, .rs-item, .modal-close'));
    const isInspect = !isAction && !!(target && target.closest && target.closest('.frame, .still, .sp-img'));

    if (curCore) curCore.classList.toggle('is-action', isAction);
    if (cur) {
      cur.classList.toggle('is-action', isAction);
      cur.classList.toggle('is-inspect', isInspect);
    }
    if (curLabel) {
      curLabel.textContent = isAction ? 'CUT ↗' : isInspect ? 'INSPECT +' : 'ROOM';
    }

    const on = document.querySelector('#heroStill img.on');
    if (on) {
      const x = (mx / innerWidth - 0.5) * 14;
      const y = (my / innerHeight - 0.5) * 9;
      on.style.transform = 'scale(1.12) translate(' + x + 'px,' + y + 'px)';
    }
  });

  window.addEventListener('mousedown', (e) => {
    if (curCore) curCore.classList.add('is-down');
    if (cur) cur.classList.add('is-down');
    // 클릭 순간 크림슨 칼날 절개 슬래시 이펙트
    const fx = document.createElement('span');
    fx.className = 'cut-slash-fx';
    fx.style.left = e.clientX + 'px';
    fx.style.top = e.clientY + 'px';
    document.body.appendChild(fx);
    setTimeout(() => fx.remove(), 360);
  });

  window.addEventListener('mouseup', () => {
    if (curCore) curCore.classList.remove('is-down');
    if (cur) cur.classList.remove('is-down');
  });

  document.addEventListener('mouseleave', () => {
    if (curCore) curCore.classList.remove('visible');
    if (cur) cur.classList.remove('visible');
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
