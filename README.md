# SmartFit AI – Your Intelligent Fitness Store

An AI-powered fitness e-commerce web application built for an **Introduction to Artificial Intelligence** university project. SmartFit AI combines a futuristic dark-mode storefront (HTML5, CSS3, JavaScript) with a Python Flask REST API and a real **Scikit-learn content-based recommendation engine** powered by TF-IDF vectorization and Cosine Similarity.

---

## Features

- **Modern Futuristic UI**: Built with Inter typography, `#101820` background, `#1C2935` rounded cards, `#A3FF12` neon green accents, and responsive desktop/mobile layouts.
- **24-Product CSV Catalog (`data/products.csv`)**: Realistic fitness gear across 10 categories priced in **Pakistani Rupees (PKR)**:
  - Smart Watches, Fitness Bands, Dumbbells, Resistance Bands, Gym Gloves, Running Shoes, Yoga Mats, Protein Shakers, Foam Rollers, Gym Accessories
- **Interactive Product Catalog (`products.html`)**: Live search, category filtering, and price/rating sorting backed by `GET /api/products`.
- **Real AI Product Finder (`ai-finder.html`)**:
  - Takes user Fitness Goal, Budget (PKR), Experience Level, and Preferred Category.
  - Uses Scikit-learn `TfidfVectorizer` (unigrams + bigrams) and `cosine_similarity` plus PKR budget scoring in `backend/recommender.py`.
  - Returns top matches with compatibility percentage, raw TF-IDF cosine similarity score, and explainable natural-language reasons.
- **Persistent Shopping Cart (`cart.html`)**: Add/remove items, increment/decrement quantities, calculate PKR subtotal/shipping/total, and persist state in `localStorage`.
- **About & Contact Pages**: Explains the AI architecture and validates/persists contact messages via `POST /api/contact`.

---

## Project Structure

```text
SmartFit-AI/
  frontend/
    index.html
    products.html
    ai-finder.html
    about.html
    contact.html
    cart.html
    css/style.css
    js/main.js
    js/products.js
    js/cart.js
    js/ai-finder.js
    images/
  backend/
    app.py
    recommender.py
    requirements.txt
  data/
    products.csv
  README.md
```

---

## How to Run Locally

### 1. Navigate to the backend folder
```bash
cd SmartFit-AI/backend
```

### 2. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 3. Start the Flask server
```bash
python app.py
```

### 4. Open in your browser
Visit:
```text
http://127.0.0.1:5000
```

> **Note:** Flask serves both the REST API (`/api/*`) and the static frontend files (`frontend/`) from `http://127.0.0.1:5000`. If you open the HTML pages via a separate static server (such as VS Code Live Server), CORS is enabled in Flask and `frontend/js/main.js` automatically routes API calls to `http://127.0.0.1:5000`.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service status, catalog count, TF-IDF vocabulary size |
| `GET` | `/api/products` | List/filter/sort products (`search`, `category`, `featured`, `sort`) |
| `GET` | `/api/products/<id>` | Fetch single product details |
| `GET` | `/api/categories` | List all 10 product categories and item counts |
| `POST` | `/api/recommend` | Generate TF-IDF + Cosine Similarity recommendations |
| `POST` | `/api/contact` | Validate and save contact form submissions |
