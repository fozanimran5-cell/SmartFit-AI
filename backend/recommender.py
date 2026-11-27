"""
SmartFit AI - Content-Based Product Recommendation Engine
---------------------------------------------------------
Uses Scikit-learn's TF-IDF Vectorizer and Cosine Similarity to match user
fitness profiles (goal, budget in PKR, experience level, preferred category)
against the fitness product catalog stored in data/products.csv.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# Domain keyword enrichment helps bridge short user selections (like "Weight Loss")
# with rich product descriptions and technical feature tags during TF-IDF vectorization.
GOAL_KEYWORDS: Dict[str, str] = {
    "muscle building": "muscle building strength hypertrophy lifting dumbbells weights grip protein recovery",
    "weight loss": "weight loss cardio fat burn calories steps aerobic jogging agility hiit slim",
    "general fitness": "general fitness daily wellness mobility stretching core home workout versatile",
    "endurance": "endurance marathon stamina running pace vo2max hydration recovery cardio",
}

EXPERIENCE_ADJACENCY: Dict[str, List[str]] = {
    "beginner": ["beginner", "intermediate"],
    "intermediate": ["intermediate", "beginner", "advanced"],
    "advanced": ["advanced", "intermediate"],
}


class SmartFitRecommender:
    """Content-based recommendation system powered by TF-IDF and Cosine Similarity."""

    def __init__(self, csv_path: str) -> None:
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Product dataset not found at: {csv_path}")

        self.csv_path = csv_path
        self.df = pd.read_csv(csv_path)

        # Normalize expected columns and fill any missing string fields safely.
        text_cols = [
            "id",
            "name",
            "category",
            "fitness_goal",
            "experience_level",
            "image",
            "short_description",
            "features",
        ]
        for col in text_cols:
            if col in self.df.columns:
                self.df[col] = self.df[col].fillna("").astype(str)

        self.df["price_pkr"] = pd.to_numeric(self.df["price_pkr"], errors="coerce").fillna(0).astype(int)
        self.df["rating"] = pd.to_numeric(self.df["rating"], errors="coerce").fillna(4.5).astype(float)
        self.df["featured"] = (
            self.df["featured"].astype(str).str.strip().str.lower().isin(["true", "1", "yes"])
        )

        # Build the weighted document representation for each product so TF-IDF
        # gives appropriate importance to goal, category, and skill level.
        self.df["ai_corpus"] = self.df.apply(self._build_product_corpus, axis=1)

        # Fit TF-IDF model with unigrams and bigrams for richer semantic matching.
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            lowercase=True,
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["ai_corpus"])

    @staticmethod
    def _build_product_corpus(row: pd.Series) -> str:
        """
        Combine product attributes into a single weighted text document.
        Repeating high-signal attributes (category, fitness_goal, experience_level)
        increases their term frequency weight in TF-IDF space.
        """
        category = str(row.get("category", "")).lower()
        goal = str(row.get("fitness_goal", "")).lower()
        level = str(row.get("experience_level", "")).lower()
        name = str(row.get("name", "")).lower()
        desc = str(row.get("short_description", "")).lower()
        features = str(row.get("features", "")).lower()

        return " ".join(
            [
                category,
                category,
                goal,
                goal,
                level,
                level,
                name,
                desc,
                features,
            ]
        )

    @staticmethod
    def _build_user_query(goal: str, experience: str, category: str) -> str:
        """Construct a text query vector matching the structure of the product corpus."""
        goal_clean = goal.strip().lower()
        exp_clean = experience.strip().lower()
        cat_clean = category.strip().lower()

        tokens = [
            goal_clean,
            goal_clean,
            GOAL_KEYWORDS.get(goal_clean, ""),
            exp_clean,
            exp_clean,
        ]
        if cat_clean and cat_clean not in {"any", "all", "no preference"}:
            tokens.extend([cat_clean, cat_clean, cat_clean])

        return " ".join(tokens)

    @staticmethod
    def _compute_budget_score(price: int, budget: float) -> float:
        """
        Score price compatibility in [0.0, 1.0].
        Products within budget score between 0.78 and 1.0 (rewarding good utilization
        and value); products above budget decay smoothly based on excess percentage.
        """
        if budget <= 0:
            return 0.5

        if price <= budget:
            # Avoid bias purely toward the cheapest item when user has a higher budget,
            # while still treating all within-budget items favorably.
            utilization = price / budget
            return 0.80 + 0.20 * min(utilization, 1.0)

        overshoot_ratio = (price - budget) / budget
        return max(0.05, float(np.exp(-3.0 * overshoot_ratio)))

    def get_all_products(self) -> List[Dict[str, Any]]:
        """Return all catalog products as serializable dictionaries."""
        records = self.df.drop(columns=["ai_corpus"]).to_dict(orient="records")
        return records

    def get_categories(self) -> List[Dict[str, Any]]:
        """Return unique product categories with item counts."""
        counts = self.df["category"].value_counts()
        return [{"name": cat, "count": int(cnt)} for cat, cnt in counts.items()]

    def recommend(
        self,
        goal: str,
        budget_pkr: float,
        experience_level: str,
        preferred_category: str = "Any",
        top_k: int = 6,
    ) -> Dict[str, Any]:
        """
        Generate top-K personalized fitness product recommendations using:
        1. TF-IDF + Cosine Similarity on product and user feature vectors.
        2. Budget compatibility scoring in PKR.
        3. Explicit category, goal, and experience level alignment signals.
        """
        goal_clean = goal.strip() or "General Fitness"
        exp_clean = experience_level.strip() or "Beginner"
        cat_clean = preferred_category.strip() or "Any"
        has_cat_pref = cat_clean.lower() not in {"any", "all", "no preference", ""}

        # Step 1: Vectorize the user profile and compute cosine similarity against all products.
        user_query = self._build_user_query(goal_clean, exp_clean, cat_clean)
        query_vector = self.vectorizer.transform([user_query])
        cosine_scores = cosine_similarity(query_vector, self.tfidf_matrix).flatten()

        # Normalize cosine scores relative to max similarity for readable ranking separation,
        # while keeping raw cosine similarity available for transparency.
        max_cos = float(np.max(cosine_scores)) if len(cosine_scores) else 1.0
        norm_cos = cosine_scores / max_cos if max_cos > 0 else cosine_scores

        scored_items: List[Dict[str, Any]] = []

        for idx, row in self.df.iterrows():
            raw_cos = float(cosine_scores[idx])
            rel_cos = float(norm_cos[idx])
            price = int(row["price_pkr"])
            prod_cat = str(row["category"])
            prod_goals = [g.strip().lower() for g in str(row["fitness_goal"]).split(",") if g.strip()]
            prod_level = str(row["experience_level"]).strip()

            # Step 2: Calculate structured compatibility components.
            budget_score = self._compute_budget_score(price, budget_pkr)
            goal_match = goal_clean.lower() in prod_goals
            level_exact = prod_level.lower() == exp_clean.lower()
            level_compatible = prod_level.lower() in EXPERIENCE_ADJACENCY.get(exp_clean.lower(), [])
            cat_match = has_cat_pref and (prod_cat.lower() == cat_clean.lower())

            # Weighted hybrid score combining content-based TF-IDF similarity with
            # practical e-commerce constraints (budget, category, experience level).
            hybrid_score = (
                0.45 * rel_cos
                + 0.25 * budget_score
                + (0.15 if goal_match else 0.0)
                + (0.10 if level_exact else (0.04 if level_compatible else 0.0))
                + (0.15 if cat_match else (0.05 if not has_cat_pref else 0.0))
            )

            # Cap display match score cleanly in [52, 99] for top candidates.
            match_percent = int(round(min(99, max(40, hybrid_score * 96))))

            # Step 3: Build human-readable reasons explaining why the AI picked this product.
            reasons: List[str] = []
            if goal_match:
                reasons.append(f"Directly supports your {goal_clean} fitness goal")
            else:
                reasons.append(f"Complements {goal_clean} routines via {row['fitness_goal']}")

            if cat_match:
                reasons.append(f"Matches your preferred {prod_cat} category")

            if level_exact:
                reasons.append(f"Designed specifically for {prod_level} users")
            elif level_compatible:
                reasons.append(f"Adaptable for {exp_clean} users ({prod_level}-grade build)")

            within_budget = price <= budget_pkr
            if within_budget:
                savings = int(budget_pkr - price)
                if savings > 0:
                    reasons.append(f"Fits your budget with PKR {savings:,} to spare")
                else:
                    reasons.append("Exact fit for your PKR budget")
            else:
                over = int(price - budget_pkr)
                reasons.append(f"High-match upgrade (PKR {over:,} above target budget)")

            reasons.append(f"TF-IDF cosine similarity score: {raw_cos:.2f}")

            product_dict = {
                "id": str(row["id"]),
                "name": str(row["name"]),
                "category": prod_cat,
                "price_pkr": price,
                "fitness_goal": str(row["fitness_goal"]),
                "experience_level": prod_level,
                "featured": bool(row["featured"]),
                "rating": float(row["rating"]),
                "image": str(row["image"]),
                "short_description": str(row["short_description"]),
                "match_percent": match_percent,
                "cosine_similarity": round(raw_cos, 4),
                "within_budget": within_budget,
                "reasons": reasons,
                "_sort_key": (1 if within_budget else 0, hybrid_score, raw_cos),
            }
            scored_items.append(product_dict)

        # Prioritize within-budget items with highest hybrid + cosine scores first.
        scored_items.sort(key=lambda item: item["_sort_key"], reverse=True)

        top_results = []
        for rank, item in enumerate(scored_items[:top_k], start=1):
            item.pop("_sort_key", None)
            item["rank"] = rank
            top_results.append(item)

        return {
            "query": {
                "goal": goal_clean,
                "budget_pkr": int(budget_pkr),
                "experience_level": exp_clean,
                "preferred_category": cat_clean,
            },
            "algorithm": {
                "method": "Content-Based Filtering (TF-IDF + Cosine Similarity)",
                "vocabulary_size": int(len(self.vectorizer.vocabulary_)),
                "catalog_size": int(len(self.df)),
            },
            "recommendations": top_results,
        }
