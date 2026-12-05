/**
 * SmartFit AI - Products Catalog Page (Search, Category Filter, Price Sorting)
 */

(function () {
  'use strict';

  let searchDebounce = null;

  function getElements() {
    return {
      grid: document.getElementById('products-grid'),
      loader: document.getElementById('products-loader'),
      empty: document.getElementById('products-empty'),
      error: document.getElementById('products-error'),
      countLabel: document.getElementById('results-count'),
      searchInput: document.getElementById('search-input'),
      categorySelect: document.getElementById('category-select'),
      sortSelect: document.getElementById('sort-select'),
      resetBtn: document.getElementById('reset-filters-btn'),
    };
  }

  async function loadCategories(categorySelect, initialCategory) {
    try {
      const data = await window.SmartFit.apiRequest('/api/categories');
      const categories = data.categories || [];
      categorySelect.innerHTML = '<option value="All">All Categories</option>';
      categories.forEach((cat) => {
        const option = document.createElement('option');
        option.value = cat.name;
        option.textContent = `${cat.name} (${cat.count})`;
        categorySelect.appendChild(option);
      });

      if (initialCategory) {
        const matched = Array.from(categorySelect.options).find(
          (opt) => opt.value.toLowerCase() === initialCategory.toLowerCase()
        );
        if (matched) {
          categorySelect.value = matched.value;
        }
      }
    } catch {
      // Categories fallback if initial fetch fails; fetchProducts will display the full error message.
    }
  }

  async function fetchProducts() {
    const els = getElements();
    if (!els.grid) return;

    const search = els.searchInput?.value.trim() || '';
    const category = els.categorySelect?.value || 'All';
    const sort = els.sortSelect?.value || 'featured';

    els.loader.style.display = 'flex';
    els.empty.style.display = 'none';
    els.error.style.display = 'none';
    els.grid.innerHTML = '';

    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (category && category !== 'All') params.set('category', category);
    if (sort) params.set('sort', sort);

    try {
      const data = await window.SmartFit.apiRequest(`/api/products?${params.toString()}`);
      const products = data.products || [];

      els.loader.style.display = 'none';
      els.countLabel.textContent = `Showing ${products.length} product${products.length === 1 ? '' : 's'}`;

      if (products.length === 0) {
        els.empty.style.display = 'block';
        return;
      }

      products.forEach((product) => {
        els.grid.appendChild(window.SmartFit.createProductCard(product));
      });
    } catch (err) {
      els.loader.style.display = 'none';
      els.countLabel.textContent = 'Unable to load catalog';
      els.error.style.display = 'block';
      els.error.textContent = `Error connecting to SmartFit AI backend: ${err.message}. Make sure the Flask server is running on http://127.0.0.1:5000.`;
    }
  }

  document.addEventListener('DOMContentLoaded', async () => {
    const els = getElements();
    if (!els.grid) return;

    const urlParams = new URLSearchParams(window.location.search);
    const initialCategory = urlParams.get('category') || '';
    const initialSearch = urlParams.get('search') || '';

    if (initialSearch && els.searchInput) {
      els.searchInput.value = initialSearch;
    }

    await loadCategories(els.categorySelect, initialCategory);
    await fetchProducts();

    els.searchInput?.addEventListener('input', () => {
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(fetchProducts, 220);
    });

    els.categorySelect?.addEventListener('change', fetchProducts);
    els.sortSelect?.addEventListener('change', fetchProducts);

    els.resetBtn?.addEventListener('click', () => {
      if (els.searchInput) els.searchInput.value = '';
      if (els.categorySelect) els.categorySelect.value = 'All';
      if (els.sortSelect) els.sortSelect.value = 'featured';
      fetchProducts();
    });

    document.getElementById('empty-reset-btn')?.addEventListener('click', () => {
      els.resetBtn?.click();
    });
  });
})();
