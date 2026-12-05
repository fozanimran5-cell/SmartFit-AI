"""
AI Fitness Progress Analyzer, AI Trainer Matching, and AI Store Product Recommender.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.ai.llm_client import generate_chat_completion
from app.models import CustomerProfile, Product, ProgressRecord, TrainerProfile, WorkoutPlan


def analyze_user_progress(
    records: List[ProgressRecord],
    profile: Optional[CustomerProfile],
    active_plan: Optional[WorkoutPlan],
) -> Dict[str, Any]:
    """
    Compute concrete metrics from ProgressRecord & WorkoutPlan, then request practical
    AI feedback (with graceful statistical fallback if LLM key is absent).
    Never promises guaranteed fitness results.
    """
    if not records:
        return {
            "has_data": False,
            "summary": "Log at least 2 progress entries (weight and activity) to unlock trend analysis.",
            "stats": {"entries": 0, "weight_change_kg": 0.0, "completion_pct": 0, "goal_pct": 0},
            "ai_source": "stats",
        }

    ordered = sorted(records, key=lambda r: r.recorded_date)
    first_w = ordered[0].weight_kg
    latest_w = ordered[-1].weight_kg
    weight_delta = round(latest_w - first_w, 2)

    completed_days = sum(1 for r in ordered if r.workout_completed)
    workout_pct = round((completed_days / len(ordered)) * 100)

    # Plan completion rate if active plan exists
    plan_pct = workout_pct
    if active_plan and active_plan.sessions:
        training_sessions = [s for s in active_plan.sessions if not s.is_rest_day]
        if training_sessions:
            done_sess = sum(1 for s in training_sessions if s.status == "completed")
            plan_pct = round((done_sess / len(training_sessions)) * 100)

    goal_pct = plan_pct
    if profile and profile.target_weight_kg and abs(profile.target_weight_kg - first_w) >= 0.5:
        progress_ratio = (latest_w - first_w) / (profile.target_weight_kg - first_w)
        goal_pct = int(max(0, min(100, round(progress_ratio * 100))))

    stats = {
        "entries": len(ordered),
        "start_weight_kg": first_w,
        "latest_weight_kg": latest_w,
        "weight_change_kg": weight_delta,
        "latest_bmi": ordered[-1].bmi,
        "workout_completion_pct": plan_pct,
        "goal_completion_pct": goal_pct,
        "avg_active_minutes": round(sum(r.active_minutes for r in ordered) / len(ordered)),
        "avg_steps": round(sum(r.steps for r in ordered) / len(ordered)),
    }

    goal_label = profile.fitness_goal if profile else "General Fitness"
    system_prompt = (
        "You are SmartFit AI Progress Analyst. Provide concise, practical, encouraging suggestions (3-4 bullet points) "
        "based strictly on the user's logged fitness metrics. Do NOT promise guaranteed results and do NOT give medical diagnoses."
    )
    user_prompt = (
        f"Goal: {goal_label}. Entries: {stats['entries']}, Start weight: {first_w}kg, Latest weight: {latest_w}kg "
        f"(change {weight_delta:+.2f}kg), Weekly workout completion: {plan_pct}%, "
        f"Avg active mins/entry: {stats['avg_active_minutes']}, Avg steps: {stats['avg_steps']}."
    )

    text, provider, _err = generate_chat_completion(
        system_prompt, [{"role": "user", "content": user_prompt}], temperature=0.45
    )
    if text:
        return {"has_data": True, "summary": text, "stats": stats, "ai_source": provider}

    # Practical statistical fallback
    direction = "upward" if weight_delta > 0 else ("downward" if weight_delta < 0 else "stable")
    advice = [
        f"Weight trend across {len(ordered)} logged check-ins is **{direction}** ({weight_delta:+.2f} kg total).",
        f"Workout consistency stands at **{plan_pct}%**. Aiming for steady weekly adherence matters more than extreme single sessions.",
    ]
    if stats["avg_steps"] < 7000:
        advice.append("Try adding a 15–20 minute brisk evening walk to lift your daily step average above 7,500 steps.")
    else:
        advice.append("Strong daily movement baseline! Keep logging weekly measurements on the same morning conditions for clean trend tracking.")
    advice.append("_Note: Fitness adaptations vary per individual; these suggestions are informational estimates rather than guaranteed outcomes._")

    return {
        "has_data": True,
        "summary": "\n".join(f"- {line}" for line in advice),
        "stats": stats,
        "ai_source": "statistical-fallback",
    }


def recommend_trainers_ai(
    goal: str,
    city: str,
    max_budget_pkr: int,
    training_type: str,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    AI Trainer Matching powered by Scikit-learn TF-IDF + Cosine Similarity
    plus city, budget, and online/physical modality scoring.
    Only includes approved & active trainers.
    """
    trainers = (
        TrainerProfile.query.filter_by(verification_status="approved", is_verified=True)
        .join(TrainerProfile.user)
        .filter_by(is_active=True)
        .all()
    )
    if not trainers:
        return []

    corpus = [
        f"{t.specializations} {t.bio} {t.qualifications} {t.city} {t.service_area} {t.training_type}".lower()
        for t in trainers
    ]
    query_str = f"{goal} {city} {training_type}".lower()

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vec.fit_transform(corpus)
    q_vec = vec.transform([query_str])
    cos_scores = cosine_similarity(q_vec, matrix).flatten()

    results = []
    for idx, t in enumerate(trainers):
        cos = float(cos_scores[idx])
        city_match = (not city or city.lower() == "any") or (t.city.lower() == city.lower()) or (t.training_type == "online")
        type_match = (not training_type or training_type.lower() == "any") or (
            t.training_type in {training_type.lower(), "both"}
        )
        within_budget = t.session_price_pkr <= max_budget_pkr if max_budget_pkr > 0 else True
        budget_score = 1.0 if within_budget else max(0.1, float(np.exp(-2.5 * (t.session_price_pkr - max_budget_pkr) / max(1, max_budget_pkr))))

        hybrid = (
            0.40 * cos
            + (0.20 if city_match else 0.0)
            + (0.20 if type_match else 0.0)
            + 0.20 * budget_score
        )
        match_pct = int(min(99, max(45, round(hybrid * 100))))

        reasons = []
        if cos > 0.05:
            reasons.append(f"Specializations align with '{goal}' (TF-IDF similarity: {cos:.2f})")
        if t.city.lower() == city.lower():
            reasons.append(f"Available locally in {t.city} ({t.service_area})")
        elif t.training_type in {"online", "both"}:
            reasons.append("Offers flexible online coaching sessions")
        if within_budget:
            reasons.append(f"Session rate PKR {t.session_price_pkr:,} fits your budget")
        else:
            reasons.append(f"Premium coach at PKR {t.session_price_pkr:,}/session")

        results.append(
            {
                "trainer": t,
                "match_percent": match_pct,
                "reasons": reasons,
                "_sort": (1 if (city_match and type_match) else 0, 1 if within_budget else 0, hybrid),
            }
        )

    results.sort(key=lambda x: x["_sort"], reverse=True)
    for r in results:
        r.pop("_sort", None)
    return results[:top_k]


def recommend_products_ai(
    goal: str,
    budget_pkr: int,
    experience_level: str,
    category_name: str = "Any",
    top_k: int = 6,
) -> List[Dict[str, Any]]:
    """TF-IDF + Cosine Similarity recommender operating directly over the live SQLAlchemy Product catalog."""
    products = Product.query.filter_by(is_active=True).all()
    if not products:
        return []

    corpus = [
        f"{p.category.name} {p.category.name} {p.fitness_goal} {p.fitness_goal} {p.experience_level} {p.name} {p.description}".lower()
        for p in products
    ]
    q = f"{goal} {goal} {experience_level} {'' if category_name.lower() in {'any', 'all'} else category_name}".lower()

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vec.fit_transform(corpus)
    cos_scores = cosine_similarity(vec.transform([q]), matrix).flatten()

    scored = []
    for idx, p in enumerate(products):
        cos = float(cos_scores[idx])
        within_budget = p.price_pkr <= budget_pkr if budget_pkr > 0 else True
        budget_score = 1.0 if within_budget else max(0.08, float(np.exp(-2.8 * (p.price_pkr - budget_pkr) / max(1, budget_pkr))))
        cat_match = category_name.lower() in {"any", "all", ""} or p.category.name.lower() == category_name.lower()
        hybrid = 0.50 * cos + 0.25 * budget_score + (0.20 if cat_match else 0.0)
        scored.append(
            {
                "product": p,
                "match_percent": int(min(99, max(45, round(hybrid * 115)))),
                "cosine_similarity": round(cos, 3),
                "within_budget": within_budget,
                "_sort": (1 if within_budget else 0, hybrid),
            }
        )

    scored.sort(key=lambda x: x["_sort"], reverse=True)
    for item in scored:
        item.pop("_sort", None)
    return scored[:top_k]
