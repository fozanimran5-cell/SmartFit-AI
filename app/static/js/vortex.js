import * as THREE from 'three';

const root = document.getElementById('vx-root');
if (root) {
  const items = JSON.parse(document.getElementById('vx-data').textContent);
  const N = items.length;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isTouchOnly = window.matchMedia('(hover: none) and (pointer: coarse)').matches;

  const pin = root.querySelector('.vx-pin');
  const stage = root.querySelector('.vx-stage');
  const rollStrip = root.querySelector('.vx-roll-strip');
  const metaEls = Array.from(root.querySelectorAll('.vx-meta-item'));
  const titleEls = Array.from(root.querySelectorAll('.vx-title-item'));
  const hintEl = root.querySelector('.vx-hint');
  const tickEls = Array.from(root.querySelectorAll('.vx-tick'));
  const barFill = root.querySelector('.vx-bar-fill');
  const pill = document.getElementById('vx-pill');
  const pillDot = pill.querySelector('.vx-pill-dot');
  const pillName = pill.querySelector('.vx-pill-name');

  const caseEl = document.getElementById('vx-case');
  const slotEl = caseEl.querySelector('.vx-slot');
  const panelEl = caseEl.querySelector('.vx-panel');
  const caseDot = caseEl.querySelector('.vx-case-dot');
  const caseKickerTxt = caseEl.querySelector('.vx-case-kicker-text');
  const caseBrand = caseEl.querySelector('.vx-case-brand');
  const caseTitle = caseEl.querySelector('.vx-case-title');
  const caseDesc = caseEl.querySelector('.vx-case-desc');
  const statVal1 = caseEl.querySelector('[data-stat="0"] .vx-stat-val');
  const statLbl1 = caseEl.querySelector('[data-stat="0"] .vx-stat-lbl');
  const statVal2 = caseEl.querySelector('[data-stat="1"] .vx-stat-val');
  const statLbl2 = caseEl.querySelector('[data-stat="1"] .vx-stat-lbl');
  const rowVal1 = caseEl.querySelector('[data-row="0"] span:last-child');
  const rowVal2 = caseEl.querySelector('[data-row="1"] span:last-child');
  const caseCta = caseEl.querySelector('.vx-cta-pill');
  const prevBtn = caseEl.querySelector('[data-case-prev]');
  const nextBtn = caseEl.querySelector('[data-case-next]');
  const closeBtn = caseEl.querySelector('.vx-close-btn');

  const indexEl = document.getElementById('vx-index');
  const idxBtn = document.getElementById('vx-idx-btn');
  const idxRows = Array.from(indexEl.querySelectorAll('.vx-idx-row'));
  const contactBtn = document.getElementById('vx-contact-btn');
  const popEl = document.getElementById('vx-pop');
  const copyBtn = document.getElementById('vx-copy-btn');
  const liveEl = document.getElementById('vx-live');
  const themeBtn = document.getElementById('vx-theme-btn');

  // Theme Sync
  const isLight = () => root.getAttribute('data-theme') === 'light';
  const stageHex = () => (isLight() ? 0xf5f3f2 : 0x0d0809);
  const stageVec = () => (isLight() ? new THREE.Color(0xf5f3f2) : new THREE.Color(0x0d0809));
  const litVec = () => (isLight() ? new THREE.Color(1, 1, 1) : new THREE.Color(1, 0.96, 0.95));

  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      window.SmartFitTheme?.toggle();
    });
  }

  // Index & Contact Pop-up Toggles
  let indexOpen = false;
  let contactOpen = false;
  let openIdx = -1;

  function setIndexOpen(next) {
    indexOpen = next;
    if (next && contactOpen) setContactOpen(false);
    indexEl.classList.toggle('is-open', next);
    indexEl.inert = !next;
    root.classList.toggle('has-index', next);
    idxBtn?.setAttribute('aria-expanded', String(next));
    if (next) {
      idxRows.forEach((r, i) => {
        r.style.transitionDelay = `${i * 18 + 60}ms`;
      });
    } else {
      idxRows.forEach((r) => { r.style.transitionDelay = '0ms'; });
    }
  }

  function setContactOpen(next) {
    contactOpen = next;
    if (next && indexOpen) setIndexOpen(false);
    popEl.classList.toggle('is-open', next);
    popEl.inert = !next;
    contactBtn?.setAttribute('aria-expanded', String(next));
  }

  idxBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    setIndexOpen(!indexOpen);
  });
  contactBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    setContactOpen(!contactOpen);
  });

  document.addEventListener('click', (e) => {
    if (contactOpen && !popEl.contains(e.target) && e.target !== contactBtn) setContactOpen(false);
    if (indexOpen && !indexEl.contains(e.target) && e.target !== idxBtn) setIndexOpen(false);
  });

  copyBtn?.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText('hello@smartfit.pk');
      copyBtn.classList.add('is-copied');
      if (liveEl) liveEl.textContent = 'Email copied';
      setTimeout(() => copyBtn.classList.remove('is-copied'), 1800);
    } catch {
      if (liveEl) liveEl.textContent = 'hello@smartfit.pk';
    }
  });

  // Scroll helpers
  function getRunwayRange() {
    const rect = root.getBoundingClientRect();
    const maxScroll = Math.max(1, root.offsetHeight - pin.offsetHeight);
    return { rect, maxScroll };
  }

  function getScrollProgress() {
    const { rect, maxScroll } = getRunwayRange();
    const t = Math.max(0, Math.min(1, -rect.top / maxScroll));
    return t * (N - 1);
  }

  function scrollToIndex(idx, instant = false) {
    const clamped = Math.max(0, Math.min(N - 1, idx));
    const { maxScroll } = getRunwayRange();
    const rootTopDoc = root.getBoundingClientRect().top + window.scrollY;
    const targetY = rootTopDoc + (clamped / Math.max(1, N - 1)) * maxScroll;
    window.scrollTo({ top: targetY, behavior: instant || reducedMotion ? 'instant' : 'smooth' });
  }

  // Case Study / Product Panel Open & Close
  function animateStatValue(el, targetNum, prefix, suffix, decimals, durationMs) {
    const start = performance.now();
    const delay = reducedMotion ? 0 : 420;
    const dur = reducedMotion ? 1 : durationMs;
    function tick(now) {
      const elapsed = now - start - delay;
      if (elapsed < 0) {
        requestAnimationFrame(tick);
        return;
      }
      const u = Math.min(1, elapsed / dur);
      const eased = 1 - Math.pow(1 - u, 3);
      const val = targetNum * eased;
      const formatted = decimals > 0
        ? val.toFixed(decimals)
        : Math.round(val).toLocaleString('en-US');
      el.textContent = `${prefix}${formatted}${suffix}`;
      if (u < 1) requestAnimationFrame(tick);
    }
    el.textContent = `${prefix}${decimals > 0 ? (0).toFixed(decimals) : '0'}${suffix}`;
    requestAnimationFrame(tick);
  }

  function populateCase(idx) {
    const item = items[idx];
    caseDot.style.background = item.color;
    const numStr = String(idx + 1).padStart(2, '0');
    caseKickerTxt.textContent = `Gear ${numStr} / ${N} · ${item.category}`;
    caseBrand.textContent = item.brand;
    caseTitle.textContent = item.title;
    caseDesc.textContent = item.desc;
    statLbl1.textContent = 'Store Price (PKR)';
    statLbl2.textContent = `Rating (${item.stock} in stock)`;
    animateStatValue(statVal1, item.price_pkr, 'PKR ', '', 0, 900);
    animateStatValue(statVal2, item.rating, '★ ', '', 1, 900);
    rowVal1.textContent = item.goal;
    rowVal2.textContent = item.level;
    caseCta.href = item.detail_url;
    panelEl.scrollTop = 0;
  }

  const cardState = items.map(() => ({
    openProgress: 0,
    openTarget: 0,
    openStart: 0,
    openTime: 0,
    openDur: 950,
    rollSign: 1,
    hover: 0,
    glint: -0.5,
  }));

  function startFlight(idx, target) {
    const st = cardState[idx];
    st.openStart = st.openProgress;
    st.openTarget = target;
    st.openTime = performance.now();
    st.openDur = reducedMotion ? 320 : target > 0.5 ? 950 : 850;
    if (target > 0.5) st.rollSign = Math.random() < 0.5 ? -1 : 1;
  }

  function openCase(idx) {
    const clamped = ((idx % N) + N) % N;
    setIndexOpen(false);
    setContactOpen(false);
    if (openIdx !== -1 && openIdx !== clamped) {
      startFlight(openIdx, 0);
    }
    openIdx = clamped;
    scrollToIndex(clamped, true);
    disp = clamped;
    targetPos = clamped;
    populateCase(clamped);
    startFlight(clamped, 1);
    caseEl.classList.add('is-open');
    caseEl.inert = false;
    root.classList.add('has-case');
    pill.classList.remove('is-on');
  }

  function closeCase() {
    if (openIdx === -1) return;
    startFlight(openIdx, 0);
    openIdx = -1;
    caseEl.classList.remove('is-open');
    caseEl.inert = true;
    root.classList.remove('has-case');
  }

  caseEl.addEventListener('click', (e) => {
    if (e.target === caseEl) closeCase();
  });
  closeBtn.addEventListener('click', closeCase);
  prevBtn.addEventListener('click', () => openCase(openIdx - 1));
  nextBtn.addEventListener('click', () => openCase(openIdx + 1));

  // Block wheel/touch scroll while case or index is open (except inside panel / index list)
  window.addEventListener('wheel', (e) => {
    if (!indexOpen && openIdx === -1) return;
    if (indexOpen && indexEl.contains(e.target)) return;
    if (openIdx !== -1 && panelEl.contains(e.target)) return;
    e.preventDefault();
  }, { passive: false });

  window.addEventListener('touchmove', (e) => {
    if (!indexOpen && openIdx === -1) return;
    if (indexOpen && indexEl.contains(e.target)) return;
    if (openIdx !== -1 && panelEl.contains(e.target)) return;
    e.preventDefault();
  }, { passive: false });

  // Index list rows
  idxRows.forEach((row, i) => {
    row.addEventListener('mouseenter', () => {
      if (openIdx === -1) scrollToIndex(i);
    });
    row.addEventListener('focus', () => {
      if (openIdx === -1) scrollToIndex(i);
    });
    row.addEventListener('click', () => openCase(i));
  });

  // Meter ticks
  tickEls.forEach((tick, i) => {
    tick.addEventListener('click', () => scrollToIndex(i));
  });

  // Keyboard navigation
  stage.addEventListener('keydown', (e) => {
    const curr = Math.round(Math.max(0, Math.min(N - 1, disp)));
    if (['ArrowDown', 'ArrowRight', 'PageDown'].includes(e.key)) {
      e.preventDefault();
      scrollToIndex(curr + 1);
    } else if (['ArrowUp', 'ArrowLeft', 'PageUp'].includes(e.key)) {
      e.preventDefault();
      scrollToIndex(curr - 1);
    } else if (e.key === 'Home') {
      e.preventDefault();
      scrollToIndex(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      scrollToIndex(N - 1);
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      openCase(curr);
    }
  });

  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (contactOpen) setContactOpen(false);
      if (indexOpen) setIndexOpen(false);
      if (openIdx !== -1) closeCase();
    } else if (openIdx !== -1) {
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
        e.preventDefault();
        openCase(openIdx + 1);
      } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
        e.preventDefault();
        openCase(openIdx - 1);
      }
    }
  });

  // Canvas Card Art Drawing (1024x640 per card)
  function fitLines(ctx, text, maxW, startPx, weight, stretch, lh) {
    const rawLines = text.split('/').map((s) => s.trim()).filter(Boolean);
    let px = startPx;
    while (px > 26) {
      ctx.fontStretch = stretch;
      ctx.font = `${weight} ${px}px "Anybody Variable", system-ui, sans-serif`;
      const widest = Math.max(...rawLines.map((l) => ctx.measureText(l).width));
      if (widest <= maxW) break;
      px -= 2;
    }
    return { lines: rawLines, px, lineHeight: px * lh };
  }

  function drawBrandPill(ctx, name, rightX, centerY, size, inkColor, dotInnerColor) {
    ctx.save();
    ctx.fontStretch = 'condensed';
    ctx.font = `800 ${size}px "Anybody Variable", system-ui, sans-serif`;
    if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.02 * size).toFixed(2)}px`;
    const textW = ctx.measureText(name).width;
    const r = size * 0.36;
    const gap = size * 0.28;
    const dotX = rightX - textW - gap - r;
    ctx.fillStyle = inkColor;
    ctx.beginPath();
    ctx.arc(dotX, centerY, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = dotInnerColor;
    ctx.beginPath();
    ctx.arc(dotX, centerY, r * 0.42, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = inkColor;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(name, rightX, centerY + size * 0.03);
    ctx.restore();
  }

  function roundRectClip(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.clip();
  }

  function drawCoverPhoto(ctx, img, x, y, w, h, fy = 0.5) {
    const ir = img.naturalWidth / Math.max(1, img.naturalHeight);
    const br = w / Math.max(1, h);
    let sw, sh, sx, sy;
    if (ir > br) {
      sh = img.naturalHeight;
      sw = sh * br;
      sx = (img.naturalWidth - sw) * 0.5;
      sy = 0;
    } else {
      sw = img.naturalWidth;
      sh = sw / br;
      sx = 0;
      sy = (img.naturalHeight - sh) * fy;
    }
    ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h);
  }

  function drawCardArt(canvas, item, img) {
    const W = 1024, H = 640, m = 30;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = item.color;
    ctx.fillRect(0, 0, W, H);

    if (item.layout === 'band') {
      if (img) {
        ctx.save();
        roundRectClip(ctx, m, 168, W - 2 * m, H - 168 - m, 20);
        drawCoverPhoto(ctx, img, m, 168, W - 2 * m, H - 168 - m, item.fy);
        ctx.restore();
      }
      ctx.save();
      const fit = fitLines(ctx, item.headline, 640, 70, 800, 'condensed', 0.94);
      if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.025 * fit.px).toFixed(2)}px`;
      ctx.fillStyle = item.ink;
      ctx.textBaseline = 'alphabetic';
      const totalH = fit.lines.length * fit.lineHeight;
      let y = (168 - totalH) * 0.5 + fit.px * 0.82;
      for (const line of fit.lines) {
        ctx.fillText(line, 42, y);
        y += fit.lineHeight;
      }
      ctx.restore();
      drawBrandPill(ctx, item.brand, W - 40, 64, 38, item.ink, item.color);
    } else if (item.layout === 'side') {
      if (img) {
        ctx.save();
        roundRectClip(ctx, 250, m, W - 250 - m, H - 2 * m, 20);
        drawCoverPhoto(ctx, img, 250, m, W - 250 - m, H - 2 * m, item.fy);
        ctx.restore();
      }
      ctx.save();
      ctx.translate(38, 606);
      ctx.rotate(-Math.PI / 2);
      const upper = item.headline.toUpperCase();
      const fit = fitLines(ctx, upper, 560, 116, 900, 'extra-condensed', 0.88);
      if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.025 * fit.px).toFixed(2)}px`;
      ctx.fillStyle = item.ink;
      ctx.textBaseline = 'alphabetic';
      let y = fit.px * 0.78;
      for (const line of fit.lines) {
        ctx.fillText(line, 0, y);
        y += fit.lineHeight;
      }
      ctx.restore();
      drawBrandPill(ctx, item.brand, W - 56, 74, 32, '#FFFFFF', item.color);
    } else {
      // full
      if (img) {
        ctx.save();
        roundRectClip(ctx, 18, 18, W - 36, H - 36, 22);
        drawCoverPhoto(ctx, img, 18, 18, W - 36, H - 36, item.fy);
        const grad = ctx.createLinearGradient(0, H * 0.38, 0, H - 18);
        grad.addColorStop(0, 'rgba(0,0,0,0)');
        grad.addColorStop(1, 'rgba(0,0,0,0.62)');
        ctx.fillStyle = grad;
        ctx.fillRect(18, 18, W - 36, H - 36);
        ctx.restore();
      }
      ctx.save();
      const fit = fitLines(ctx, item.headline, W - 120, 76, 800, 'condensed', 0.92);
      if ('letterSpacing' in ctx) ctx.letterSpacing = `${(-0.03 * fit.px).toFixed(2)}px`;
      ctx.fillStyle = '#FFFFFF';
      ctx.textBaseline = 'alphabetic';
      const lastBaseline = H - 62;
      let y = lastBaseline - (fit.lines.length - 1) * fit.lineHeight;
      for (const line of fit.lines) {
        ctx.fillText(line, 58, y);
        y += fit.lineHeight;
      }
      ctx.restore();
      // Top-right solid pill
      ctx.save();
      ctx.fontStretch = 'condensed';
      ctx.font = `800 30px "Anybody Variable", system-ui, sans-serif`;
      const nameW = ctx.measureText(item.brand).width;
      const pillW = nameW + 70;
      const pillH = 54;
      const pillX = W - 40 - pillW;
      const pillY = 40;
      ctx.fillStyle = item.color;
      ctx.beginPath();
      ctx.roundRect(pillX, pillY, pillW, pillH, 27);
      ctx.fill();
      ctx.restore();
      drawBrandPill(ctx, item.brand, W - 40 - 22, 40 + 27, 30, item.ink, item.color);
    }
  }

  // Update HUD state
  let lastShownIdx = -1;
  let hintGone = false;

  function syncHUD(pos, pRaw) {
    const idx = Math.round(Math.max(0, Math.min(N - 1, pos)));
    const frac = Math.max(0, Math.min(1, pos / Math.max(1, N - 1)));
    const isSmall = window.innerWidth <= 760;
    barFill.style.transform = isSmall ? `scaleX(${frac})` : `scaleY(${frac})`;

    if (!hintGone && pRaw > 0.05) {
      hintGone = true;
      hintEl?.classList.add('is-gone');
    }

    if (idx !== lastShownIdx) {
      lastShownIdx = idx;
      rollStrip.style.transform = `translateY(${-idx * 1.3}em)`;
      metaEls.forEach((el, i) => {
        el.classList.toggle('is-curr', i === idx);
        el.classList.toggle('is-prev', i < idx);
      });
      titleEls.forEach((el, i) => {
        el.classList.toggle('is-curr', i === idx);
        el.classList.toggle('is-prev', i < idx);
      });
      tickEls.forEach((el, i) => {
        el.classList.toggle('is-curr', i === idx);
      });
      idxRows.forEach((el, i) => {
        el.classList.toggle('is-curr', i === idx);
      });
    }
  }

  // WebGL Setup (Three.js r170)
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
  } catch {
    renderer = null;
  }

  let disp = reducedMotion ? 0 : -5.5;
  let targetPos = getScrollProgress();

  if (!renderer) {
    // Graceful no-WebGL horizontal fallback
    const fb = document.createElement('div');
    fb.className = 'vx-fallback';
    items.forEach((item, i) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'vx-fallback-card';
      const img = document.createElement('img');
      img.src = item.image_url;
      img.alt = item.title;
      btn.appendChild(img);
      btn.addEventListener('click', () => openCase(i));
      fb.appendChild(btn);
    });
    stage.appendChild(fb);
    syncHUD(targetPos, targetPos);
    window.addEventListener('scroll', () => {
      targetPos = getScrollProgress();
      syncHUD(targetPos, targetPos);
    }, { passive: true });
  } else {
    renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    renderer.setClearColor(stageHex(), 1);
    stage.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 120);
    camera.position.set(0, 0, 0);

    // Background Full-Screen Triangle Shader
    const bgGeo = new THREE.BufferGeometry();
    bgGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([
      -1, -1, 0,
       3, -1, 0,
      -1,  3, 0,
    ]), 3));

    const bgUniforms = {
      uRes: { value: new THREE.Vector2(1, 1) },
      uCore: { value: new THREE.Vector2(0.5, 0.5) },
      uAccent: { value: new THREE.Color(items[0].color) },
      uStage: { value: stageVec() },
      uLight: { value: isLight() ? 1 : 0 },
      uSpin: { value: 0 },
      uDisp: { value: 0 },
      uTravel: { value: 0 },
      uOpen: { value: 0 },
      uTime: { value: 0 },
    };

    const bgMat = new THREE.ShaderMaterial({
      uniforms: bgUniforms,
      depthTest: false,
      depthWrite: false,
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = position.xy * 0.5 + 0.5;
          gl_Position = vec4(position.xy, 0.9999, 1.0);
        }
      `,
      fragmentShader: `
        precision highp float;
        varying vec2 vUv;
        uniform vec2 uRes;
        uniform vec2 uCore;
        uniform vec3 uAccent;
        uniform vec3 uStage;
        uniform float uLight;
        uniform float uSpin;
        uniform float uDisp;
        uniform float uTravel;
        uniform float uOpen;
        uniform float uTime;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
        }

        void main() {
          vec2 pixel = vUv * uRes;
          vec2 p = (pixel - uCore) / max(1.0, uRes.y);
          float r = length(p);
          float a = atan(p.y, p.x);
          float aspect = uRes.x / max(1.0, uRes.y);

          float vignette = smoothstep(1.3, 0.15, length((vUv - 0.5) * vec2(aspect, 1.0)));
          float S = uSpin * 2.0 + uDisp * 0.15;
          float rayRaw = (0.5 + 0.5 * sin(9.0 * a + 2.0 * S)) * (0.5 + 0.5 * sin(23.0 * a - 3.0 * S + 1.7));
          float rays = pow(rayRaw, 3.0) * exp(-2.4 * r) * smoothstep(0.0, 0.14, r);

          float ringWave = 1.0 - abs(fract(log(r + 0.001) * 2.4 - uTravel) - 0.5) * 2.0;
          float rings = pow(max(0.0, ringWave), 22.0) * smoothstep(0.06, 0.35, r) * exp(-1.1 * r);

          float halo = exp(-5.2 * r);
          float core = exp(-260.0 * r * r);
          vec3 tint = mix(vec3(1.0, 0.96, 0.95), uAccent, 0.5);

          vec3 col;
          if (uLight < 0.5) {
            col = uStage * mix(0.5, 1.0, vignette)
                + tint * (halo * 0.26 + rays * 0.15)
                + vec3(1.0) * rings * 0.04
                + vec3(1.0, 0.97, 0.96) * core * 0.72;
            col *= (1.0 - uOpen * 0.6);
          } else {
            col = uStage * mix(0.9, 1.0, vignette);
            col = mix(col, mix(vec3(1.0), uAccent, 0.2), halo * 0.3);
            col += vec3(1.0) * (rays * 0.09 + core * 0.3) - vec3(0.025) * rings;
            col = mix(col, vec3(0.955, 0.95, 0.94), uOpen * 0.55);
          }

          float grainAmp = uLight < 0.5 ? 0.04 : 0.028;
          float n = (hash(pixel + fract(uTime * 17.3) * 100.0) - 0.5) * grainAmp;
          col += n;

          gl_FragColor = vec4(max(col, 0.0), 1.0);
        }
      `,
    });
    const bgMesh = new THREE.Mesh(bgGeo, bgMat);
    bgMesh.frustumCulled = false;
    bgMesh.renderOrder = -100;
    scene.add(bgMesh);

    // Card Shader & Curved Plane Meshes
    const CARD_W = 2.5;
    const CARD_H = 1.5625;
    const SEGS = 40;

    function bendGeometry(geo, k) {
      const posAttr = geo.attributes.position;
      const normAttr = geo.attributes.normal;
      for (let i = 0; i < posAttr.count; i++) {
        const ix = i % (SEGS + 1);
        const u = ix / SEGS - 0.5;
        const x = u * CARD_W;
        if (Math.abs(k) < 1e-4) {
          posAttr.setX(i, x);
          posAttr.setZ(i, 0);
          normAttr.setXYZ(i, 0, 0, 1);
        } else {
          const ang = x * k;
          posAttr.setX(i, Math.sin(ang) / k);
          posAttr.setZ(i, (1 - Math.cos(ang)) / k);
          normAttr.setXYZ(i, -Math.sin(ang), 0, Math.cos(ang));
        }
      }
      posAttr.needsUpdate = true;
      normAttr.needsUpdate = true;
    }

    const cardVert = `
      varying vec2 vUv;
      varying vec3 vNormalW;
      varying vec3 vWorldPos;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vNormalW = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `;

    const cardFrag = `
      precision highp float;
      varying vec2 vUv;
      varying vec3 vNormalW;
      varying vec3 vWorldPos;

      uniform sampler2D uMap;
      uniform vec3 uCardColor;
      uniform vec3 uStage;
      uniform vec3 uLitColor;
      uniform vec3 uCorePos;
      uniform float uAlpha;
      uniform float uFog;
      uniform float uHover;
      uniform float uGlint;

      float sdRoundedBox(vec2 p, vec2 b, float r) {
        vec2 q = abs(p) - b + r;
        return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
      }

      void main() {
        vec2 cardPos = (vUv - 0.5) * vec2(2.5, 1.5625);
        float d = sdRoundedBox(cardPos, vec2(1.25, 0.78125), 0.085);
        float aa = fwidth(d) * 1.2;
        float cov = 1.0 - smoothstep(-aa, aa, d);
        if (cov < 0.002) discard;

        vec3 frontCol = texture2D(uMap, vUv).rgb;
        vec3 backCol = uCardColor * 0.58;
        vec3 col = gl_FrontFacing ? frontCol : backCol;

        vec3 N = normalize(vNormalW) * (gl_FrontFacing ? 1.0 : -1.0);
        vec3 V = normalize(cameraPosition - vWorldPos);
        vec3 L = normalize(uCorePos - vWorldPos);
        float facing = clamp(dot(N, V), 0.0, 1.0);
        float lambert = clamp(dot(N, L), 0.0, 1.0);

        col *= (0.84 + 0.16 * facing);
        float edgeGlow = smoothstep(-0.05, 0.0, d);
        float fresnel = pow(1.0 - facing, 3.0);
        col += uLitColor * (edgeGlow * 0.3 + fresnel * 0.22) * (0.35 + lambert);

        if (uGlint > -0.4 && uGlint < 1.6) {
          float g = vUv.x * 0.85 + vUv.y * 0.4 - uGlint;
          col += uLitColor * 0.2 * exp(-60.0 * g * g);
        }

        col += uHover * 0.035;
        col = mix(col, uStage, clamp(uFog, 0.0, 1.0));
        gl_FragColor = vec4(col, cov * uAlpha);
      }
    `;

    const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    const cardMeshes = [];
    const cardUniforms = [];
    const cardGeos = [];
    const cardCurvature = items.map(() => -1);

    const images = new Array(N).fill(null);
    const canvases = items.map((item) => {
      const c = document.createElement('canvas');
      c.width = 1024;
      c.height = 640;
      drawCardArt(c, item, null);
      return c;
    });

    items.forEach((item, j) => {
      const geo = new THREE.PlaneGeometry(CARD_W, CARD_H, SEGS, 1);
      const tex = new THREE.CanvasTexture(canvases[j]);
      tex.colorSpace = THREE.NoColorSpace;
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;

      const uniforms = {
        uMap: { value: tex },
        uCardColor: { value: new THREE.Color(item.color) },
        uStage: { value: stageVec() },
        uLitColor: { value: litVec() },
        uCorePos: { value: new THREE.Vector3() },
        uAlpha: { value: 1 },
        uFog: { value: 0 },
        uHover: { value: 0 },
        uGlint: { value: -0.5 },
      };

      const mat = new THREE.ShaderMaterial({
        uniforms,
        side: THREE.DoubleSide,
        transparent: true,
        vertexShader: cardVert,
        fragmentShader: cardFrag,
      });

      const mesh = new THREE.Mesh(geo, mat);
      mesh.userData.idx = j;
      scene.add(mesh);
      cardMeshes.push(mesh);
      cardUniforms.push(uniforms);
      cardGeos.push(geo);

      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => {
        images[j] = img;
        drawCardArt(canvases[j], item, img);
        tex.needsUpdate = true;
      };
      img.src = item.image_url;
    });

    Promise.all([
      document.fonts.load('800 64px "Anybody Variable"'),
      document.fonts.load('900 100px "Anybody Variable"'),
    ]).then(() => {
      items.forEach((item, j) => {
        drawCardArt(canvases[j], item, images[j]);
        cardUniforms[j].uMap.value.needsUpdate = true;
      });
    }).catch(() => {});

    window.addEventListener('sf-theme-change', () => {
      const sv = stageVec();
      const lv = litVec();
      renderer.setClearColor(stageHex(), 1);
      bgUniforms.uStage.value.copy(sv);
      bgUniforms.uLight.value = isLight() ? 1 : 0;
      cardUniforms.forEach((u) => {
        u.uStage.value.copy(sv);
        u.uLitColor.value.copy(lv);
      });
    });

    // ResizeObserver on stage
    let viewW = stage.clientWidth || 1;
    let viewH = stage.clientHeight || 1;
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        viewW = Math.max(1, entry.contentRect.width);
        viewH = Math.max(1, entry.contentRect.height);
        renderer.setSize(viewW, viewH, false);
        bgUniforms.uRes.value.set(viewW, viewH);
        camera.aspect = viewW / viewH;
        camera.fov = viewW / viewH < 0.85 ? 64 : 50;
        camera.updateProjectionMatrix();
      }
    });
    ro.observe(stage);

    // Pointer tracking, hover raycast, drag-to-scroll & follow pill
    const pointerNdc = new THREE.Vector2(99, 99);
    const pointerTarget = { x: 0, y: 0 };
    const look = { x: 0, y: 0 };
    const pillPos = { x: window.innerWidth * 0.5, y: window.innerHeight * 0.5 };
    const ptrClient = { x: window.innerWidth * 0.5, y: window.innerHeight * 0.5, active: false };
    let hoveredIdx = -1;
    let dragging = false;
    let dragMoved = false;
    let dragStart = { x: 0, y: 0 };
    let dragLast = { x: 0, y: 0 };

    stage.addEventListener('pointermove', (e) => {
      const r = pin.getBoundingClientRect();
      const nx = ((e.clientX - r.left) / Math.max(1, r.width)) * 2 - 1;
      const ny = -(((e.clientY - r.top) / Math.max(1, r.height)) * 2 - 1);
      pointerTarget.x = nx;
      pointerTarget.y = ny;
      pointerNdc.set(nx, ny);
      ptrClient.x = e.clientX;
      ptrClient.y = e.clientY;
      ptrClient.active = true;

      if (dragging) {
        const dx = e.clientX - dragLast.x;
        const dy = e.clientY - dragLast.y;
        dragLast.x = e.clientX;
        dragLast.y = e.clientY;
        if (Math.hypot(e.clientX - dragStart.x, e.clientY - dragStart.y) > 5) {
          dragMoved = true;
          stage.classList.add('is-grab');
          window.scrollBy(0, -(dy * 2.2 + dx * 1.4));
        }
      }
    });

    stage.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || openIdx !== -1 || indexOpen) return;
      dragging = true;
      dragMoved = false;
      dragStart = { x: e.clientX, y: e.clientY };
      dragLast = { x: e.clientX, y: e.clientY };
    });

    window.addEventListener('pointerup', (e) => {
      if (!dragging) return;
      dragging = false;
      stage.classList.remove('is-grab');
      if (!dragMoved && openIdx === -1 && !indexOpen && stage.contains(e.target)) {
        if (hoveredIdx !== -1) openCase(hoveredIdx);
      }
    });

    stage.addEventListener('pointerleave', () => {
      pointerTarget.x = 0;
      pointerTarget.y = 0;
      pointerNdc.set(99, 99);
      ptrClient.active = false;
      hoveredIdx = -1;
      stage.classList.remove('is-hover');
      pill.classList.remove('is-on');
    });

    // Scroll snapping (170ms after scroll stops)
    let snapTimer = null;
    window.addEventListener('scroll', () => {
      targetPos = getScrollProgress();
      clearTimeout(snapTimer);
      snapTimer = setTimeout(() => {
        if (openIdx !== -1 || indexOpen) return;
        const rect = root.getBoundingClientRect();
        const pinned = rect.top <= 0 && rect.bottom >= pin.offsetHeight;
        if (!pinned) return;
        const p = getScrollProgress();
        const nearest = Math.round(p);
        if (Math.abs(p - nearest) > 0.01) {
          scrollToIndex(nearest);
        }
      }, 170);
    }, { passive: true });

    // Pause loop when offscreen or tab hidden
    let inView = true;
    let tabVisible = !document.hidden;
    const io = new IntersectionObserver((entries) => {
      inView = entries[0]?.isIntersecting ?? true;
    }, { threshold: 0 });
    io.observe(root);
    document.addEventListener('visibilitychange', () => {
      tabVisible = !document.hidden;
    });

    // Render loop state
    let prevDisp = disp;
    let warp = 0;
    let spin = 0;
    let openAmount = 0;
    const accentColor = new THREE.Color(items[0].color);
    const targetAccent = new THREE.Color(items[0].color);
    const raycaster = new THREE.Raycaster();
    const worldUp = new THREE.Vector3(0, 1, 0);
    const tmpPos = new THREE.Vector3();
    const tmpTarget = new THREE.Vector3();
    const tmpN = new THREE.Vector3();
    const tmpUp = new THREE.Vector3();
    const tmpRight = new THREE.Vector3();
    const tmpMat = new THREE.Matrix4();
    const spiralQuat = new THREE.Quaternion();
    const camQuat = new THREE.Quaternion();
    const tiltEuler = new THREE.Euler();
    const rollQuat = new THREE.Quaternion();
    const zAxis = new THREE.Vector3(0, 0, 1);
    const coreWorld = new THREE.Vector3();
    const coreProj = new THREE.Vector3();

    let lastT = performance.now();

    function frame(now) {
      requestAnimationFrame(frame);
      if (!inView || !tabVisible) {
        lastT = now;
        return;
      }

      const dt = Math.min(0.05, Math.max(0.001, (now - lastT) * 0.001));
      lastT = now;
      const timeSec = now * 0.001;

      targetPos = getScrollProgress();
      const followRate = reducedMotion ? 40 : 6;
      disp += (targetPos - disp) * (1 - Math.exp(-followRate * dt));

      const vel = (disp - prevDisp) / dt;
      prevDisp = disp;

      const targetWarp = reducedMotion ? 0 : Math.min(1.3, Math.abs(vel) * 0.32);
      warp += (targetWarp - warp) * (1 - Math.exp(-5 * dt));

      const targetOpenAmt = openIdx !== -1 ? 1 : 0;
      openAmount += (targetOpenAmt - openAmount) * (1 - Math.exp(-5 * dt));

      if (!reducedMotion) {
        spin += dt * 0.03 * (1 - openAmount * 0.7);
      }

      const travel = reducedMotion ? 0 : disp * 0.5 + timeSec * 0.04;

      // Camera pointer parallax
      if (reducedMotion) {
        camera.rotation.set(0, 0, 0);
      } else {
        const lr = 1 - Math.exp(-3 * dt);
        look.x += (pointerTarget.x - look.x) * lr;
        look.y += (pointerTarget.y - look.y) * lr;
        camera.rotation.set(look.y * 0.035, -look.x * 0.05, 0);
      }
      camera.updateMatrixWorld();

      // Rig selection
      const aspect = viewW / Math.max(1, viewH);
      const tall = aspect < 0.85;
      const rig = tall
        ? { ax: 0.65, ay: -0.75, r: 2.45, step: 0.82, dz: 1.4, z0: -6.4, tilt: 0.95, theta0: 1.95, fov: 64 }
        : { ax: 1.6, ay: -0.45, r: 2.8, step: 0.8, dz: 1.35, z0: -5.4, tilt: 0.86, theta0: 2.75, fov: 50 };

      coreWorld.set(rig.ax, rig.ay, rig.z0 - rig.dz * 12);
      coreProj.copy(coreWorld).project(camera);
      bgUniforms.uCore.value.set(
        (coreProj.x * 0.5 + 0.5) * viewW,
        (coreProj.y * 0.5 + 0.5) * viewH
      );

      // Accent colour
      const activeIdx = openIdx !== -1 ? openIdx : ((Math.round(disp) % N) + N) % N;
      targetAccent.set(items[activeIdx].color);
      accentColor.lerp(targetAccent, 1 - Math.exp(-3 * dt));
      bgUniforms.uAccent.value.copy(accentColor);
      bgUniforms.uSpin.value = spin;
      bgUniforms.uDisp.value = disp;
      bgUniforms.uTravel.value = travel;
      bgUniforms.uOpen.value = openAmount;
      bgUniforms.uTime.value = timeSec;

      // Hover raycast (desktop mouse only)
      let nextHover = -1;
      if (!isTouchOnly && openIdx === -1 && !indexOpen && ptrClient.active) {
        raycaster.setFromCamera(pointerNdc, camera);
        const pickables = cardMeshes.filter((_, j) => cardUniforms[j].uAlpha.value > 0.35);
        const hits = raycaster.intersectObjects(pickables, false);
        if (hits.length > 0) nextHover = hits[0].object.userData.idx;
      }

      if (nextHover !== hoveredIdx) {
        hoveredIdx = nextHover;
        stage.classList.toggle('is-hover', hoveredIdx !== -1);
        if (hoveredIdx !== -1) {
          cardState[hoveredIdx].glint = -0.4;
          pillDot.style.background = items[hoveredIdx].color;
          pillName.textContent = items[hoveredIdx].brand;
        }
      }

      if (!isTouchOnly && hoveredIdx !== -1 && openIdx === -1 && !indexOpen && ptrClient.active) {
        pill.classList.add('is-on');
      } else {
        pill.classList.remove('is-on');
      }
      pillPos.x += (ptrClient.x + 18 - pillPos.x) * 0.22;
      pillPos.y += (ptrClient.y + 18 - pillPos.y) * 0.22;
      pill.style.transform = `translate3d(${pillPos.x.toFixed(1)}px, ${pillPos.y.toFixed(1)}px, 0)`;

      // Target world slot calculation for open card flight
      const slotRect = slotEl.getBoundingClientRect();
      const pinRect = pin.getBoundingClientRect();
      const F = Math.max(40, Math.min(slotRect.width, slotRect.height * 1.6));
      const fovRad = THREE.MathUtils.degToRad(rig.fov);
      const D = (CARD_W * viewH) / (2 * F * Math.tan(fovRad * 0.5));
      const slotCx = slotRect.left + slotRect.width * 0.5 - pinRect.left;
      const slotCy = slotRect.top + slotRect.height * 0.5 - pinRect.top;
      const ndcX = (slotCx / viewW) * 2 - 1;
      const ndcY = -((slotCy / viewH) * 2 - 1);
      const halfH = D * Math.tan(fovRad * 0.5);
      const halfW = halfH * aspect;
      tmpTarget.set(ndcX * halfW, ndcY * halfH, -D).applyMatrix4(camera.matrixWorld);

      // Update each card
      for (let j = 0; j < N; j++) {
        const st = cardState[j];
        const mesh = cardMeshes[j];
        const u = cardUniforms[j];

        // Flight progress animation
        if (Math.abs(st.openProgress - st.openTarget) > 1e-4) {
          const tNorm = Math.min(1, (now - st.openTime) / st.openDur);
          const eased = st.openTarget > 0.5
            ? (tNorm < 0.5 ? 4 * tNorm * tNorm * tNorm : 1 - Math.pow(-2 * tNorm + 2, 3) / 2)
            : 1 - Math.pow(1 - tNorm, 4);
          st.openProgress = st.openStart + (st.openTarget - st.openStart) * eased;
          if (tNorm >= 1) st.openProgress = st.openTarget;
        }

        const isHov = j === hoveredIdx && openIdx === -1 ? 1 : 0;
        st.hover += (isHov - st.hover) * (1 - Math.exp(-9 * dt));
        if (st.hover > 0.05 && st.glint < 1.7 && !reducedMotion) {
          st.glint += dt * 2.2;
        } else if (isHov === 0 && st.hover < 0.02) {
          st.glint = -0.5;
        }

        let X = (((j - disp) % N) + N) % N;
        if (X > 11.5) X -= N;

        const U = rig.theta0 - X * rig.step * (1 - warp * 0.06) + spin;
        const z = rig.z0 - X * rig.dz * (1 + warp * 0.2);

        const cosU = Math.cos(U);
        const sinU = Math.sin(U);
        tmpPos.set(
          rig.ax + rig.r * cosU - cosU * st.hover * 0.32,
          rig.ay + rig.r * sinU - sinU * st.hover * 0.32,
          z + st.hover * 0.3
        );

        tmpN.set(-cosU, -sinU, rig.tilt * (1 + st.hover * 0.35)).normalize();
        tmpUp.copy(worldUp).addScaledVector(tmpN, -tmpN.y).normalize();
        tmpRight.crossVectors(tmpUp, tmpN).normalize();
        tmpMat.makeBasis(tmpRight, tmpUp, tmpN);
        spiralQuat.setFromRotationMatrix(tmpMat);

        const op = st.openProgress;
        if (op > 0.001) {
          if (reducedMotion) {
            mesh.position.copy(tmpTarget);
            tiltEuler.set(0, 0, 0);
            camQuat.copy(camera.quaternion);
            mesh.quaternion.copy(camQuat);
          } else {
            mesh.position.copy(tmpPos).lerp(tmpTarget, op);
            mesh.position.z += Math.sin(Math.PI * op) * 0.7;
            tiltEuler.set(pointerTarget.y * 0.1, -pointerTarget.x * 0.14, 0);
            camQuat.copy(camera.quaternion).multiply(new THREE.Quaternion().setFromEuler(tiltEuler));
            mesh.quaternion.copy(spiralQuat).slerp(camQuat, op);
            rollQuat.setFromAxisAngle(zAxis, Math.sin(Math.PI * op) * 0.22 * st.rollSign);
            mesh.quaternion.multiply(rollQuat);
          }
        } else {
          mesh.position.copy(tmpPos);
          mesh.quaternion.copy(spiralQuat);
        }

        const scale = 1 + st.hover * 0.035;
        mesh.scale.setScalar(scale);

        // Curvature
        const smoothOp = THREE.MathUtils.smoothstep(op, 0.12, 0.85);
        const k = 0.42 * (1 + warp * 0.9) * (1 - st.hover * 0.25) * (1 - smoothOp);
        if (Math.abs(k - cardCurvature[j]) > 0.0015) {
          bendGeometry(cardGeos[j], k);
          cardCurvature[j] = k;
        }

        // Visibility & fog
        const back = THREE.MathUtils.smoothstep(X, 1.5, 11);
        const frontFade =
          THREE.MathUtils.smoothstep(X, -0.95, -0.25) *
          (1 - back * 0.9) *
          (1 - THREE.MathUtils.smoothstep(X, 9.5, 11.3));
        const dim = 1 - openAmount * (1 - op) * 0.6;
        const alpha = (frontFade + (1 - frontFade) * op) * dim;
        const fog = Math.min(1, back * 0.35 * (1 - op) + openAmount * (1 - op) * 0.6);

        mesh.visible = alpha >= 0.002;
        mesh.renderOrder = op > 0.02 ? 20 : 1;
        mesh.material.depthTest = op <= 0.02;

        u.uCorePos.value.copy(coreWorld);
        u.uAlpha.value = reducedMotion && op > 0.001 && openIdx === j ? op : alpha;
        u.uFog.value = fog;
        u.uHover.value = st.hover;
        u.uGlint.value = st.glint;
      }

      syncHUD(disp, targetPos);
      renderer.render(scene, camera);
    }

    requestAnimationFrame(frame);
  }
}
