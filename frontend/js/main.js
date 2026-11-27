/**
 * SmartFit AI - Shared Frontend Utilities & Navigation Controller
 */

(function (window) {
  'use strict';

  const CART_STORAGE_KEY = 'smartfit_ai_cart_v1';

  // If served directly from Flask (port 5000), use relative URLs.
  // If opened via file:// or a separate static server (e.g. Live Server), point to Flask on 127.0.0.1:5000.
  const API_BASE =
    window.location.protocol === 'file:' ||
    (window.location.port && window.location.port !== '5000')
      ? 'http://127.0.0.1:5000'
      : '';

  function formatPKR(amount) {
    const num = Number(amount) || 0;
    return `PKR ${num.toLocaleString('en-PK')}`;
  }

  function escapeHTML(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getCart() {
    try {
      const raw = localStorage.getItem(CART_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function saveCart(cart) {
    localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
    updateCartBadge();
  }

  function updateCartBadge() {
    const cart = getCart();
    const totalQty = cart.reduce((sum, item) => sum + (Number(item.quantity) || 1), 0);
    document.querySelectorAll('.cart-count').forEach((el) => {
      el.textContent = String(totalQty);
    });
  }

  function addToCart(product) {
    if (!product || !product.id) return;
    const cart = getCart();
    const existing = cart.find((item) => item.id === product.id);
    if (existing) {
      existing.quantity += 1;
    } else {
      cart.push({
        id: product.id,
        name: product.name,
        category: product.category,
        price_pkr: Number(product.price_pkr),
        image: product.image,
        quantity: 1,
      });
    }
    saveCart(cart);
    showToast(`Added "${product.name}" to your cart`);
  }

  function showToast(message) {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.innerHTML = `<span class="toast-dot"></span><span>${escapeHTML(message)}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 0.25s ease';
      setTimeout(() => toast.remove(), 260);
    }, 2600);
  }

  async function apiRequest(path, options = {}) {
    const url = `${API_BASE}${path}`;
    const response = await fetch(url, {
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
      ...options,
    });

    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || `Request failed with status ${response.status}`);
    }
    return payload;
  }

  function resolveImagePath(imagePath) {
    if (!imagePath) return 'images/smartwatch-pro.png';
    if (imagePath.startsWith('http') || imagePath.startsWith('/')) return imagePath;
    return imagePath;
  }

  function createProductCard(product) {
    const card = document.createElement('article');
    card.className = 'product-card';

    card.innerHTML = `
      <div class="product-media">
        <img src="${escapeHTML(resolveImagePath(product.image))}" alt="${escapeHTML(product.name)}" loading="lazy" />
        <div class="product-badges">
          <span class="cat-chip">${escapeHTML(product.category)}</span>
          <span class="rating-chip"><span>★</span> ${Number(product.rating || 4.7).toFixed(1)}</span>
        </div>
      </div>
      <div class="product-body">
        <h3 class="product-title">${escapeHTML(product.name)}</h3>
        <p class="product-desc">${escapeHTML(product.short_description)}</p>
        <div class="product-meta-row">
          <span class="meta-tag">${escapeHTML(product.experience_level)}</span>
          <span class="meta-tag">${escapeHTML(String(product.fitness_goal || '').split(',')[0])}</span>
        </div>
        <div class="product-footer">
          <div class="product-price">
            <small>Price</small>
            ${escapeHTML(formatPKR(product.price_pkr))}
          </div>
          <button type="button" class="btn btn-primary btn-sm add-to-cart-btn">
            + Add to Cart
          </button>
        </div>
      </div>
    `;

    card.querySelector('.add-to-cart-btn').addEventListener('click', () => {
      addToCart(product);
    });

    return card;
  }

  function initNavbar() {
    const toggleBtn = document.getElementById('nav-toggle');
    const navLinks = document.getElementById('nav-links');
    if (toggleBtn && navLinks) {
      toggleBtn.addEventListener('click', () => {
        navLinks.classList.toggle('open');
      });
    }
    updateCartBadge();
  }

  document.addEventListener('DOMContentLoaded', initNavbar);

  window.SmartFit = {
    API_BASE,
    CART_STORAGE_KEY,
    formatPKR,
    escapeHTML,
    getCart,
    saveCart,
    updateCartBadge,
    addToCart,
    showToast,
    apiRequest,
    resolveImagePath,
    createProductCard,
  };
})(window);
