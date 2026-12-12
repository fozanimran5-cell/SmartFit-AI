/**
 * SmartFit Global Client Helpers & Motion Micro-interactions
 */
(function () {
  'use strict';

  const THEME_KEY = 'sf-theme';
  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function applyTheme(theme) {
    const t = theme === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', t);
    document.documentElement.setAttribute('data-bs-theme', t);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', t === 'light' ? '#f5f3f2' : '#0d0809');
    document.querySelectorAll('.vx').forEach((el) => el.setAttribute('data-theme', t));
    localStorage.setItem(THEME_KEY, t);
    window.dispatchEvent(new CustomEvent('sf-theme-change', { detail: { theme: t } }));
  }

  window.SmartFitTheme = {
    get: () => (localStorage.getItem(THEME_KEY) === 'light' ? 'light' : 'dark'),
    set: applyTheme,
    toggle: () => applyTheme(window.SmartFitTheme.get() === 'light' ? 'dark' : 'light'),
  };

  // Apply persisted theme immediately
  applyTheme(window.SmartFitTheme.get());

  document.addEventListener('DOMContentLoaded', () => {
    // Auto-dismiss transient alerts after 6 seconds
    document.querySelectorAll('.alert-auto-dismiss').forEach((el) => {
      setTimeout(() => {
        el.style.transition = 'opacity 0.35s ease';
        el.style.opacity = '0';
        setTimeout(() => el.remove(), 360);
      }, 6000);
    });

    // Global theme toggle buttons (on navbar or inner pages)
    document.querySelectorAll('[data-sf-theme-toggle]').forEach((btn) => {
      btn.addEventListener('click', () => window.SmartFitTheme.toggle());
    });

    // Motion-style staggered scroll reveals
    const revealEls = document.querySelectorAll('.sf-reveal-item');
    if (revealEls.length && !reducedMotion && 'IntersectionObserver' in window) {
      const io = new IntersectionObserver(
        (entries) => {
          let batchIndex = 0;
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            const delay = Math.min(batchIndex * 48, 280);
            batchIndex += 1;
            entry.target.style.transitionDelay = `${delay}ms`;
            entry.target.classList.add('is-visible');
            io.unobserve(entry.target);
          });
        },
        { threshold: 0.08, rootMargin: '0px 0px -30px 0px' }
      );
      revealEls.forEach((el) => io.observe(el));
    } else {
      revealEls.forEach((el) => el.classList.add('is-visible'));
    }

    // Motion-style pointer tilt & specular highlight on store product cards (desktop mouse)
    const isFinePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    if (isFinePointer && !reducedMotion) {
      document.querySelectorAll('.sf-product-card').forEach((card) => {
        card.addEventListener('pointermove', (e) => {
          const rect = card.getBoundingClientRect();
          const x = (e.clientX - rect.left) / rect.width;
          const y = (e.clientY - rect.top) / rect.height;
          card.style.setProperty('--mx', `${(x * 100).toFixed(1)}%`);
          card.style.setProperty('--my', `${(y * 100).toFixed(1)}%`);
          const rx = (0.5 - y) * 5.5;
          const ry = (x - 0.5) * 6.5;
          card.style.transform = `perspective(900px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateY(-4px)`;
        });
        card.addEventListener('pointerleave', () => {
          card.style.transform = '';
        });
      });
    }
  });
})();
