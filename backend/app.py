"""
SmartFit AI - Flask Backend Server
----------------------------------
Provides REST API endpoints for:
- Product catalog listing, search, filtering, and sorting
- Scikit-learn TF-IDF + Cosine Similarity AI recommendations
- Contact form submissions
- Serving the static frontend application for seamless local execution
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from recommender import SmartFitRecommender

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def find_existing(relative_file: str, directory_name: str | None = None) -> str | None:
    search_roots = [BASE_DIR, os.path.dirname(BASE_DIR), "/var/task", "/var"]
    for root in search_roots:
        if not os.path.isdir(root):
            continue
        for current_root, dir_names, file_names in os.walk(root):
            if directory_name is not None:
                dir_names[:] = [name for name in dir_names if name != "__pycache__"]
            if relative_file in file_names:
                if directory_name is None or os.path.basename(current_root) == directory_name:
                    return os.path.join(current_root, relative_file)
    return None


PRODUCTS_CSV = find_existing("products.csv", "data")
if PRODUCTS_CSV is None:
    raise FileNotFoundError("Product dataset products.csv was not found in the Vercel bundle")

FRONTEND_DIR = os.path.dirname(
    find_existing("index.html", "frontend")
    or os.path.join(BASE_DIR, "..", "frontend")
)
DATA_DIR = os.path.dirname(PRODUCTS_CSV)
PROJECT_ROOT = os.path.dirname(DATA_DIR)

# Keep CONTACTS_FILE compatible with local and serverless paths.
CONTACTS_FILE = os.path.join(DATA_DIR, "contact_messages.json")

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)

# Initialize the AI recommender once at startup so the TF-IDF matrix stays cached in memory.
recommender = SmartFitRecommender(PRODUCTS_CSV)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# Frontend Static Routes
# ---------------------------------------------------------------------------
@app.route("/")
def serve_home():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>")
def serve_frontend_files(filename: str):
    if filename.startswith("api/"):
        return jsonify({"error": "API endpoint not found."}), 404
    file_path = os.path.join(FRONTEND_DIR, filename)
    if os.path.isfile(file_path):
        return send_from_directory(FRONTEND_DIR, filename)
    return jsonify({"error": "Requested resource not found."}), 404


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------
@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify(
        {
            "status": "ok",
            "service": "SmartFit AI Backend",
            "catalog_count": len(recommender.df),
            "tfidf_features": len(recommender.vectorizer.vocabulary_),
            "categories": recommender.get_categories(),
        }
    )


@app.route("/api/products", methods=["GET"])
def get_products():
    """Return products with optional search, category, goal, experience, featured, and sort filters."""
    try:
        products = recommender.get_all_products()

        search = request.args.get("search", "").strip().lower()
        category = request.args.get("category", "").strip()
        goal = request.args.get("goal", "").strip()
        experience = request.args.get("experience", "").strip()
        featured_only = request.args.get("featured", "").strip().lower() == "true"
        sort_by = request.args.get("sort", "featured").strip().lower()

        if search:
            products = [
                p
                for p in products
                if search in p["name"].lower()
                or search in p["category"].lower()
                or search in p["short_description"].lower()
                or search in p["fitness_goal"].lower()
                or search in p.get("features", "").lower()
            ]

        if category and category.lower() not in {"all", "any"}:
            products = [p for p in products if p["category"].lower() == category.lower()]

        if goal and goal.lower() not in {"all", "any"}:
            products = [p for p in products if goal.lower() in p["fitness_goal"].lower()]

        if experience and experience.lower() not in {"all", "any"}:
            products = [p for p in products if p["experience_level"].lower() == experience.lower()]

        if featured_only:
            products = [p for p in products if p["featured"]]

        if sort_by == "price_asc":
            products.sort(key=lambda p: p["price_pkr"])
        elif sort_by == "price_desc":
            products.sort(key=lambda p: p["price_pkr"], reverse=True)
        elif sort_by == "rating_desc":
            products.sort(key=lambda p: p["rating"], reverse=True)
        elif sort_by == "name_asc":
            products.sort(key=lambda p: p["name"].lower())
        else:
            # Default: featured items first, then higher rating
            products.sort(key=lambda p: (p["featured"], p["rating"]), reverse=True)

        return jsonify(
            {
                "count": len(products),
                "categories": recommender.get_categories(),
                "products": products,
            }
        )
    except Exception as exc:
        return jsonify({"error": f"Failed to load products: {str(exc)}"}), 500


@app.route("/api/products/<product_id>", methods=["GET"])
def get_product_by_id(product_id: str):
    products = recommender.get_all_products()
    match = next((p for p in products if p["id"].lower() == product_id.strip().lower()), None)
    if not match:
        return jsonify({"error": f"Product '{product_id}' not found."}), 404
    return jsonify(match)


@app.route("/api/categories", methods=["GET"])
def get_categories():
    return jsonify({"categories": recommender.get_categories()})


@app.route("/api/recommend", methods=["POST"])
def recommend_products():
    """
    Accept user fitness profile JSON and return Scikit-learn TF-IDF + Cosine Similarity
    product recommendations with natural-language explanations.
    """
    data: Dict[str, Any] = request.get_json(silent=True) or {}

    goal = str(data.get("goal", "")).strip()
    experience = str(data.get("experience", "")).strip()
    category = str(data.get("category", "Any")).strip() or "Any"
    raw_budget = data.get("budget")
    top_k = data.get("top_k", 6)

    valid_goals = {"Muscle Building", "Weight Loss", "General Fitness", "Endurance"}
    valid_levels = {"Beginner", "Intermediate", "Advanced"}

    if goal not in valid_goals:
        return jsonify({"error": "Please select a valid fitness goal."}), 400

    if experience not in valid_levels:
        return jsonify({"error": "Please select a valid experience level."}), 400

    try:
        budget_pkr = float(raw_budget)
        if budget_pkr < 500 or budget_pkr > 1_000_000:
            return jsonify({"error": "Budget must be between PKR 500 and PKR 1,000,000."}), 400
    except (TypeError, ValueError):
        return jsonify({"error": "Please enter a valid numeric budget in PKR."}), 400

    try:
        top_k_int = max(1, min(12, int(top_k)))
    except (TypeError, ValueError):
        top_k_int = 6

    try:
        result = recommender.recommend(
            goal=goal,
            budget_pkr=budget_pkr,
            experience_level=experience,
            preferred_category=category,
            top_k=top_k_int,
        )
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": f"AI recommendation engine error: {str(exc)}"}), 500


@app.route("/api/contact", methods=["POST"])
def submit_contact():
    """Validate and persist contact form inquiries."""
    data: Dict[str, Any] = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    subject = str(data.get("subject", "General Inquiry")).strip() or "General Inquiry"
    message = str(data.get("message", "")).strip()

    if len(name) < 2:
        return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400
    if not EMAIL_REGEX.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(message) < 10:
        return jsonify({"error": "Please enter a message with at least 10 characters."}), 400

    entry = {
        "reference_id": f"MSG-{uuid.uuid4().hex[:8].upper()}",
        "name": name,
        "email": email,
        "subject": subject,
        "message": message,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        existing = []
        if os.path.exists(CONTACTS_FILE):
            with open(CONTACTS_FILE, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
                if isinstance(loaded, list):
                    existing = loaded
        existing.append(entry)
        with open(CONTACTS_FILE, "w", encoding="utf-8") as fh:
            json.dump(existing, fh, indent=2)

        return jsonify(
            {
                "status": "success",
                "message": "Thank you for contacting SmartFit AI! Our team will respond shortly.",
                "reference_id": entry["reference_id"],
            }
        ), 201
    except Exception as exc:
        return jsonify({"error": f"Failed to save contact message: {str(exc)}"}), 500


@app.errorhandler(404)
def handle_404(_err):
    return jsonify({"error": "Endpoint not found."}), 404


@app.errorhandler(500)
def handle_500(_err):
    return jsonify({"error": "Internal server error."}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"SmartFit AI running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
