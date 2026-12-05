"""
Pakistani Budget Meal Planner.
Uses configurable FoodPriceConfig benchmarks from the database (never inventing live market prices),
and connects to the LLM API when configured with graceful fallback.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.ai.llm_client import extract_json_object, generate_chat_completion
from app.models import FoodPriceConfig


def _filter_foods_by_diet(foods: List[FoodPriceConfig], preferences: str, allergies: str) -> List[FoodPriceConfig]:
    pref_l = (preferences or "").lower()
    allergy_tokens = [a.strip().lower() for a in (allergies or "").split(",") if a.strip() and a.strip().lower() != "none"]

    filtered = []
    for f in foods:
        name_l = f.food_name.lower()
        if any(tok in name_l for tok in allergy_tokens):
            continue
        if "vegetarian" in pref_l and "chicken" in name_l:
            continue
        if "dairy-free" in pref_l and any(d in name_l for d in ("milk", "yogurt", "dahi")):
            continue
        filtered.append(f)
    return filtered or foods


def _build_budget_fallback_plan(
    foods: List[FoodPriceConfig],
    goal: str,
    daily_budget_pkr: int,
    preferences: str,
    allergies: str,
    meals_per_day: int,
) -> Dict[str, Any]:
    usable = _filter_foods_by_diet(foods, preferences, allergies)
    by_key = {f.food_name.lower(): f for f in usable}

    def pick(keyword: str, fallback_idx: int = 0) -> FoodPriceConfig:
        for k, obj in by_key.items():
            if keyword in k:
                return obj
        return usable[fallback_idx % len(usable)]

    eggs = pick("egg")
    oats = pick("oats")
    milk = pick("milk")
    chicken = pick("chicken")
    daal = pick("daal")
    rice = pick("rice")
    roti = pick("roti")
    yogurt = pick("yogurt")
    fruit = pick("fruit")
    veg = pick("vegetable")
    chana = pick("chana")
    pb = pick("peanut")

    # Select affordable vs higher-protein combo depending on daily budget
    use_chicken = daily_budget_pkr >= 550 and ("vegetarian" not in (preferences or "").lower())
    lunch_protein = chicken if use_chicken else daal

    meals = [
        {
            "meal_type": "Breakfast",
            "items": [
                f"{eggs.food_name} ({eggs.unit})",
                f"{oats.food_name} ({oats.unit})" if daily_budget_pkr >= 500 else f"{roti.food_name} (1/2 serving)",
                f"{milk.food_name} ({milk.unit})",
            ],
            "cost_pkr": eggs.estimated_price_pkr + (oats.estimated_price_pkr if daily_budget_pkr >= 500 else 25) + milk.estimated_price_pkr,
            "calories": eggs.calories_per_unit + (oats.calories_per_unit if daily_budget_pkr >= 500 else 120) + milk.calories_per_unit,
            "protein_g": round(eggs.protein_g + (oats.protein_g if daily_budget_pkr >= 500 else 4.0) + milk.protein_g, 1),
            "carbs_g": round(eggs.carbs_g + (oats.carbs_g if daily_budget_pkr >= 500 else 24.0) + milk.carbs_g, 1),
            "fats_g": round(eggs.fats_g + (oats.fats_g if daily_budget_pkr >= 500 else 0.8) + milk.fats_g, 1),
            "alternative": "Swap oats with 1 whole-wheat paratha or 2 boiled eggs + 1 roti if budget is tight.",
        },
        {
            "meal_type": "Lunch",
            "items": [
                f"{lunch_protein.food_name} ({lunch_protein.unit})",
                f"{rice.food_name} ({rice.unit})" if "gain" in goal.lower() or "muscle" in goal.lower() else f"{roti.food_name} ({roti.unit})",
                f"{yogurt.food_name} ({yogurt.unit})",
            ],
            "cost_pkr": lunch_protein.estimated_price_pkr + (rice.estimated_price_pkr if "gain" in goal.lower() or "muscle" in goal.lower() else roti.estimated_price_pkr) + yogurt.estimated_price_pkr,
            "calories": lunch_protein.calories_per_unit + (rice.calories_per_unit if "gain" in goal.lower() or "muscle" in goal.lower() else roti.calories_per_unit) + yogurt.calories_per_unit,
            "protein_g": round(lunch_protein.protein_g + rice.protein_g + yogurt.protein_g, 1),
            "carbs_g": round(lunch_protein.carbs_g + rice.carbs_g + yogurt.carbs_g, 1),
            "fats_g": round(lunch_protein.fats_g + rice.fats_g + yogurt.fats_g, 1),
            "alternative": "Replace chicken breast with 1.5 bowls of Masoor/Moong Daal or Chana Chaat to save ~PKR 90/day.",
        },
        {
            "meal_type": "Dinner",
            "items": [
                f"{daal.food_name} ({daal.unit})",
                f"{roti.food_name} ({roti.unit})",
                f"{veg.food_name} ({veg.unit})",
            ],
            "cost_pkr": daal.estimated_price_pkr + roti.estimated_price_pkr + veg.estimated_price_pkr,
            "calories": daal.calories_per_unit + roti.calories_per_unit + veg.calories_per_unit,
            "protein_g": round(daal.protein_g + roti.protein_g + veg.protein_g, 1),
            "carbs_g": round(daal.carbs_g + roti.carbs_g + veg.carbs_g, 1),
            "fats_g": round(daal.fats_g + roti.fats_g + veg.fats_g, 1),
            "alternative": "Swap daal with grilled chicken tikka (home-cooked) on higher-protein days.",
        },
    ]

    if int(meals_per_day) >= 4:
        snack_items = [f"{chana.food_name} ({chana.unit})", f"{fruit.food_name} ({fruit.unit})"]
        snack_cost = chana.estimated_price_pkr + fruit.estimated_price_pkr
        snack_kcal = chana.calories_per_unit + fruit.calories_per_unit
        snack_p = chana.protein_g + fruit.protein_g
        snack_c = chana.carbs_g + fruit.carbs_g
        snack_f = chana.fats_g + fruit.fats_g
        if "gain" in goal.lower() or "muscle" in goal.lower():
            snack_items.append(f"{pb.food_name} ({pb.unit})")
            snack_cost += pb.estimated_price_pkr
            snack_kcal += pb.calories_per_unit
            snack_p += pb.protein_g
            snack_c += pb.carbs_g
            snack_f += pb.fats_g

        meals.append(
            {
                "meal_type": "Snacks",
                "items": snack_items,
                "cost_pkr": snack_cost,
                "calories": snack_kcal,
                "protein_g": round(snack_p, 1),
                "carbs_g": round(snack_c, 1),
                "fats_g": round(snack_f, 1),
                "alternative": "Use seasonal banana + roasted peanuts or boiled egg whites for quick gym fuel.",
            }
        )

    total_cost = sum(m["cost_pkr"] for m in meals)
    total_kcal = sum(m["calories"] for m in meals)
    total_p = round(sum(m["protein_g"] for m in meals))
    total_c = round(sum(m["carbs_g"] for m in meals))
    total_f = round(sum(m["fats_g"] for m in meals))

    weekly_rotation = [
        {"day": "Monday", "highlight": "Chicken & Rice + Daal Roti + Eggs & Oats"},
        {"day": "Tuesday", "highlight": "Daal Chawal + Boiled Eggs + Dahi & Seasonal Sabzi"},
        {"day": "Wednesday", "highlight": "Home Chicken Karahi (Light Oil) + Roti + Roasted Chana"},
        {"day": "Thursday", "highlight": "Lobia / Chana Masala + Whole Wheat Roti + Milk & Banana"},
        {"day": "Friday", "highlight": "Egg Bhurji + Paratha/Roti + Chicken Pulao (Controlled Portion)"},
        {"day": "Saturday", "highlight": "Moong Daal + Zeera Rice + Yogurt Raita + Seasonal Fruit"},
        {"day": "Sunday", "highlight": "Family Meal Prep: Grilled Chicken/Paneer + Oats + Fresh Salad"},
    ]

    return {
        "title": f"Pakistani {goal} Plan (~PKR {total_cost}/day)",
        "estimated_daily_cost_pkr": total_cost,
        "estimated_calories": total_kcal,
        "protein_g": total_p,
        "carbs_g": total_c,
        "fats_g": total_f,
        "meals": meals,
        "weekly_plan": weekly_rotation,
        "disclaimer": (
            "Estimated costs and macro/calorie figures are approximate averages calculated from SmartFit AI's "
            "configurable reference food table (not live market quotes or laboratory nutrition assays)."
        ),
    }


def generate_pakistani_meal_plan(params: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a Pakistani budget meal plan using configurable reference food prices + LLM API if configured."""
    goal = params.get("fitness_goal", "General Fitness")
    budget = max(250, int(params.get("daily_budget_pkr", 800)))
    prefs = params.get("dietary_preferences", "Standard Pakistani")
    allergies = params.get("food_allergies", "None")
    meals_per_day = min(6, max(3, int(params.get("meals_per_day", 4))))

    foods = FoodPriceConfig.query.order_by(FoodPriceConfig.food_name).all()
    price_table_text = "\n".join(
        f"- {f.food_name} ({f.unit}): ~PKR {f.estimated_price_pkr}, ~{f.calories_per_unit} kcal, "
        f"P:{f.protein_g}g C:{f.carbs_g}g F:{f.fats_g}g"
        for f in foods
    )

    system_prompt = (
        "You are a Pakistani nutrition-aware meal planner. Return ONLY valid JSON with keys: "
        '"title", "estimated_daily_cost_pkr" (int), "estimated_calories" (int), "protein_g" (int), '
        '"carbs_g" (int), "fats_g" (int), "meals" (array of objects with "meal_type", "items" array, '
        '"cost_pkr", "calories", "protein_g", "carbs_g", "fats_g", "alternative"), '
        '"weekly_plan" (array of 7 objects with "day", "highlight"), and "disclaimer". '
        "Base costs ONLY on the provided reference prices and explicitly label all numbers as estimates."
    )
    user_prompt = (
        f"Goal: {goal}, Daily Budget: PKR {budget}, Dietary Preference: {prefs}, "
        f"Allergies: {allergies}, Meals/day: {meals_per_day}.\n\n"
        f"Configurable Pakistani Reference Food Table:\n{price_table_text}"
    )

    raw_text, provider, err = generate_chat_completion(
        system_prompt,
        [{"role": "user", "content": user_prompt}],
        temperature=0.45,
        expect_json=True,
    )
    parsed = extract_json_object(raw_text) if raw_text else None
    if parsed and isinstance(parsed.get("meals"), list) and len(parsed["meals"]) >= 3:
        parsed["ai_source"] = provider
        parsed["is_fallback"] = False
        parsed["api_notice"] = None
        return parsed

    fallback = _build_budget_fallback_plan(foods, goal, budget, prefs, allergies, meals_per_day)
    fallback["ai_source"] = "offline-fallback"
    fallback["is_fallback"] = True
    fallback["api_notice"] = err or "Generated from configurable Pakistani food benchmarks (offline fallback)."
    return fallback
