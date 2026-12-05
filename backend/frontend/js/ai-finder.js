/**
 * SmartFit AI - Interactive AI Product Finder Controller
 */

(function () {
  'use strict';

  async function populateCategories() {
    const select = document.getElementById('ai-category');
    if (!select) return;

    try {
      const data = await window.SmartFit.apiRequest('/api/categories');
      (data.categories || []).forEach((cat) => {
        const opt = document.createElement('option');
        opt.value = cat.name;
        opt.textContent = cat.name;
        select.appendChild(opt);
      });
    } catch {
      // Static fallback options already present in HTML if API is unreachable at page load.
    }
  }

  function renderRecommendationCard(item) {
    const card = document.createElement('article');
    card.className = 'product-card ai-card';

    const reasonsHTML = (item.reasons || [])
      .map((reason) => `<li>${window.SmartFit.escapeHTML(reason)}</li>`)
      .join('');

    const budgetBadge = item.within_budget
      ? '<span class="badge badge-neon">Within Budget</span>'
      : '<span class="badge badge-subtle">Pro Upgrade</span>';

    card.innerHTML = `
      <div class="product-media">
        <img
          src="${window.SmartFit.escapeHTML(window.SmartFit.resolveImagePath(item.image))}"
          alt="${window.SmartFit.escapeHTML(item.name)}"
          loading="lazy"
        />
        <div class="product-badges">
          <span class="cat-chip">#${item.rank} AI Pick · ${window.SmartFit.escapeHTML(item.category)}</span>
          <span class="rating-chip"><span>★</span> ${Number(item.rating || 4.7).toFixed(1)}</span>
        </div>
      </div>
      <div class="product-body">
        <div class="match-bar-wrap">
          <div class="match-bar-top">
            <span>AI Compatibility Score</span>
            <span class="score">${item.match_percent}% Match</span>
          </div>
          <div class="match-bar-track">
            <div class="match-bar-fill" style="width: ${item.match_percent}%"></div>
          </div>
        </div>

        <div style="display:flex; gap:0.45rem; flex-wrap:wrap; margin-bottom:0.65rem;">
          ${budgetBadge}
          <span class="badge badge-subtle">${window.SmartFit.escapeHTML(item.experience_level)}</span>
        </div>

        <h3 class="product-title">${window.SmartFit.escapeHTML(item.name)}</h3>
        <p class="product-desc" style="margin-bottom:0.4rem;">${window.SmartFit.escapeHTML(item.short_description)}</p>

        <ul class="reasons-list" aria-label="Why AI recommended this product">
          ${reasonsHTML}
        </ul>

        <div class="product-footer">
          <div class="product-price">
            <small>Price</small>
            ${window.SmartFit.formatPKR(item.price_pkr)}
          </div>
          <button type="button" class="btn btn-primary btn-sm ai-add-cart-btn">+ Add to Cart</button>
        </div>
      </div>
    `;

    card.querySelector('.ai-add-cart-btn').addEventListener('click', () => {
      window.SmartFit.addToCart(item);
    });

    return card;
  }

  async function submitAIQuery(event) {
    if (event) event.preventDefault();

    const goal = document.getElementById('ai-goal')?.value;
    const budget = Number(document.getElementById('ai-budget')?.value);
    const experience = document.getElementById('ai-experience')?.value;
    const category = document.getElementById('ai-category')?.value || 'Any';

    const loader = document.getElementById('ai-loader');
    const errorBox = document.getElementById('ai-error');
    const placeholder = document.getElementById('ai-placeholder');
    const resultsWrap = document.getElementById('ai-results-wrap');
    const summaryBar = document.getElementById('ai-summary-bar');
    const resultsGrid = document.getElementById('ai-results-grid');
    const submitBtn = document.getElementById('ai-submit-btn');

    errorBox.style.display = 'none';

    if (!budget || Number.isNaN(budget) || budget < 500) {
      errorBox.style.display = 'block';
      errorBox.textContent = 'Please enter a valid budget of at least PKR 500.';
      return;
    }

    placeholder.style.display = 'none';
    resultsWrap.style.display = 'none';
    loader.style.display = 'flex';
    submitBtn.disabled = true;
    submitBtn.textContent = 'Analyzing Profile...';

    try {
      const response = await window.SmartFit.apiRequest('/api/recommend', {
        method: 'POST',
        body: JSON.stringify({
          goal,
          budget,
          experience,
          category,
          top_k: 6,
        }),
      });

      const recommendations = response.recommendations || [];
      const algo = response.algorithm || {};

      summaryBar.innerHTML = `
        <div>
          <span class="badge badge-neon">Scikit-learn Engine Active</span>
          <h2 style="font-size:1.2rem; margin-top:0.45rem;">
            Top ${recommendations.length} AI Recommendations for ${window.SmartFit.escapeHTML(goal)}
          </h2>
          <p style="font-size:0.86rem; color:var(--text-secondary);">
            Budget: ${window.SmartFit.formatPKR(budget)} · Level: ${window.SmartFit.escapeHTML(experience)} · Category: ${window.SmartFit.escapeHTML(category)}
          </p>
        </div>
        <div style="text-align:right; font-size:0.82rem; color:var(--text-secondary);">
          <strong style="color:var(--accent-neon); display:block;">${window.SmartFit.escapeHTML(algo.method || 'TF-IDF + Cosine Similarity')}</strong>
          <span>${algo.vocabulary_size || 0} TF-IDF features across ${algo.catalog_size || 24} products</span>
        </div>
      `;

      resultsGrid.innerHTML = '';
      recommendations.forEach((item) => {
        resultsGrid.appendChild(renderRecommendationCard(item));
      });

      loader.style.display = 'none';
      resultsWrap.style.display = 'block';
    } catch (err) {
      loader.style.display = 'none';
      errorBox.style.display = 'block';
      errorBox.textContent = `Could not generate recommendations: ${err.message}`;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Generate AI Recommendations';
    }
  }

  document.addEventListener('DOMContentLoaded', async () => {
    await populateCategories();

    const budgetInput = document.getElementById('ai-budget');
    document.querySelectorAll('.preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const val = btn.getAttribute('data-budget');
        if (budgetInput && val) {
          budgetInput.value = val;
        }
        document.querySelectorAll('.preset-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
      });
    });

    const form = document.getElementById('ai-finder-form');
    if (form) {
      form.addEventListener('submit', submitAIQuery);
    }
  });
})();
