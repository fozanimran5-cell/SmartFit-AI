/**
 * SmartFit AI - Shopping Cart Page Controller (localStorage + PKR totals)
 */

(function () {
  'use strict';

  const FREE_SHIPPING_THRESHOLD = 10000;
  const STANDARD_SHIPPING_PKR = 350;

  function renderCart() {
    const container = document.getElementById('cart-items-container');
    const emptyEl = document.getElementById('cart-empty');
    const layoutEl = document.getElementById('cart-layout');
    const subtotalEl = document.getElementById('summary-subtotal');
    const shippingEl = document.getElementById('summary-shipping');
    const totalEl = document.getElementById('summary-total');
    const countEl = document.getElementById('summary-count');

    if (!container) return;

    const cart = window.SmartFit.getCart();

    if (cart.length === 0) {
      if (layoutEl) layoutEl.style.display = 'none';
      if (emptyEl) emptyEl.style.display = 'block';
      window.SmartFit.updateCartBadge();
      return;
    }

    if (layoutEl) layoutEl.style.display = 'grid';
    if (emptyEl) emptyEl.style.display = 'none';

    container.innerHTML = '';

    let subtotal = 0;
    let totalItems = 0;

    cart.forEach((item) => {
      const qty = Math.max(1, Number(item.quantity) || 1);
      const unitPrice = Number(item.price_pkr) || 0;
      const lineTotal = unitPrice * qty;
      subtotal += lineTotal;
      totalItems += qty;

      const row = document.createElement('div');
      row.className = 'cart-item';
      row.innerHTML = `
        <img
          class="cart-item-img"
          src="${window.SmartFit.escapeHTML(window.SmartFit.resolveImagePath(item.image))}"
          alt="${window.SmartFit.escapeHTML(item.name)}"
        />
        <div class="cart-item-info">
          <h3>${window.SmartFit.escapeHTML(item.name)}</h3>
          <p>${window.SmartFit.escapeHTML(item.category)}</p>
          <p class="cart-item-unit">${window.SmartFit.formatPKR(unitPrice)} each</p>
        </div>
        <div class="cart-controls">
          <div class="qty-stepper" aria-label="Quantity controls">
            <button type="button" class="qty-btn qty-dec" aria-label="Decrease quantity">-</button>
            <span class="qty-val">${qty}</span>
            <button type="button" class="qty-btn qty-inc" aria-label="Increase quantity">+</button>
          </div>
          <div style="font-weight: 800; color: #FFFFFF;">${window.SmartFit.formatPKR(lineTotal)}</div>
          <button type="button" class="remove-btn">Remove</button>
        </div>
      `;

      row.querySelector('.qty-dec').addEventListener('click', () => updateQuantity(item.id, -1));
      row.querySelector('.qty-inc').addEventListener('click', () => updateQuantity(item.id, 1));
      row.querySelector('.remove-btn').addEventListener('click', () => removeItem(item.id));

      container.appendChild(row);
    });

    const shipping = subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : STANDARD_SHIPPING_PKR;
    const grandTotal = subtotal + shipping;

    if (countEl) countEl.textContent = `${totalItems} item${totalItems === 1 ? '' : 's'}`;
    if (subtotalEl) subtotalEl.textContent = window.SmartFit.formatPKR(subtotal);
    if (shippingEl) {
      shippingEl.textContent =
        shipping === 0 ? 'FREE (Orders >= PKR 10,000)' : window.SmartFit.formatPKR(shipping);
    }
    if (totalEl) totalEl.textContent = window.SmartFit.formatPKR(grandTotal);

    window.SmartFit.updateCartBadge();
  }

  function updateQuantity(productId, delta) {
    const cart = window.SmartFit.getCart();
    const target = cart.find((item) => item.id === productId);
    if (!target) return;

    target.quantity = (Number(target.quantity) || 1) + delta;
    if (target.quantity <= 0) {
      const filtered = cart.filter((item) => item.id !== productId);
      window.SmartFit.saveCart(filtered);
      window.SmartFit.showToast(`Removed "${target.name}" from cart`);
    } else {
      window.SmartFit.saveCart(cart);
    }
    renderCart();
  }

  function removeItem(productId) {
    const cart = window.SmartFit.getCart();
    const target = cart.find((item) => item.id === productId);
    const filtered = cart.filter((item) => item.id !== productId);
    window.SmartFit.saveCart(filtered);
    if (target) {
      window.SmartFit.showToast(`Removed "${target.name}" from cart`);
    }
    renderCart();
  }

  function clearCart() {
    window.SmartFit.saveCart([]);
    window.SmartFit.showToast('Shopping cart cleared');
    renderCart();
  }

  function handleCheckout(event) {
    event.preventDefault();
    const cart = window.SmartFit.getCart();
    if (cart.length === 0) return;

    const feedback = document.getElementById('checkout-feedback');
    const customerName = document.getElementById('checkout-name')?.value.trim() || 'Athlete';
    const orderId = 'SF-' + Math.random().toString(36).substring(2, 8).toUpperCase();

    window.SmartFit.saveCart([]);
    renderCart();

    if (feedback) {
      feedback.innerHTML = `
        <div class="alert alert-success">
          <strong>Order Confirmed (${window.SmartFit.escapeHTML(orderId)})!</strong>
          Thank you, ${window.SmartFit.escapeHTML(customerName)}. Your SmartFit AI demo order has been placed successfully.
        </div>
      `;
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    renderCart();

    const clearBtn = document.getElementById('clear-cart-btn');
    if (clearBtn) {
      clearBtn.addEventListener('click', clearCart);
    }

    const checkoutForm = document.getElementById('checkout-form');
    if (checkoutForm) {
      checkoutForm.addEventListener('submit', handleCheckout);
    }
  });
})();
