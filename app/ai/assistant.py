"""
SmartFit AI Fitness Assistant Service.
Connects to the configured LLM API with user profile memory (when consented),
conversation history, and strict medical-safety guardrails.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.ai.llm_client import generate_chat_completion, get_ai_status
from app.models import AIConversationMessage, CustomerProfile

MEDICAL_KEYWORDS = {
    "chest pain",
    "dizzy",
    "dizziness",
    "faint",
    "shortness of breath",
    "injury",
    "injured",
    "sharp pain",
    "fracture",
    "swelling",
    "diabetes",
    "blood pressure",
    "hypertension",
    "asthma",
    "pregnancy",
    "pregnant",
    "medication",
    "diagnose",
    "prescription",
    "hernia",
    "slip disc",
}


def build_profile_context(profile: Optional[CustomerProfile]) -> str:
    if not profile or not profile.ai_memory_consent:
        return "User profile memory: Not shared or user has not opted into profile memory."

    parts = [
        f"Goal: {profile.fitness_goal}",
        f"Experience: {profile.experience_level}",
        f"Preferred training location: {profile.preferred_location}",
        f"Available equipment: {profile.available_equipment}",
        f"Daily food budget: PKR {profile.daily_budget_pkr}",
        f"Dietary preferences: {profile.dietary_preferences}",
        f"Allergies: {profile.food_allergies}",
    ]
    if profile.age:
        parts.append(f"Age: {profile.age}")
    if profile.height_cm:
        parts.append(f"Height: {profile.height_cm} cm")
    if profile.current_weight_kg:
        parts.append(f"Current weight: {profile.current_weight_kg} kg")
    if profile.target_weight_kg:
        parts.append(f"Target weight: {profile.target_weight_kg} kg")
    if profile.city:
        parts.append(f"City: {profile.city}")
    return "Consented User Profile Context -> " + "; ".join(parts)


def ask_fitness_assistant(
    user_message: str,
    history: List[AIConversationMessage],
    profile: Optional[CustomerProfile] = None,
) -> Dict[str, Any]:
    """
    Generate an AI fitness response using the live LLM API, or return a clearly
    labelled fallback notice when the API key is not configured/available.
    """
    profile_ctx = build_profile_context(profile)
    system_prompt = (
        "You are SmartFit AI, a helpful, evidence-based fitness and nutrition assistant tailored for users in Pakistan.\n"
        f"{profile_ctx}\n\n"
        "Guidelines:\n"
        "1. Understand the user's goal, experience level, equipment, and PKR budget.\n"
        "2. Ask 1-2 clarifying follow-up questions when needed so the plan becomes more tailored.\n"
        "3. Provide practical, step-by-step advice and a concise weekly action plan when helpful.\n"
        "4. Include affordable Pakistani food ideas (eggs, daal, chicken, roti, rice, dahi, chana, oats) when budget is discussed.\n"
        "5. SAFETY RULE: Never diagnose medical conditions, never prescribe medications, and never claim guaranteed results. "
        "If the user mentions pain, injury, dizziness, chest pain, or a medical condition, advise stopping the aggravating activity and consulting a qualified physician or physiotherapist."
    )

    conv_messages = [{"role": m.sender, "content": m.content} for m in history[-10:]]
    conv_messages.append({"role": "user", "content": user_message})

    text, provider, err = generate_chat_completion(system_prompt, conv_messages, temperature=0.55)
    if text:
        return {
            "reply": text,
            "provider": provider,
            "is_fallback": False,
            "error": None,
        }

    # Graceful fallback when GEMINI_API_KEY / OPENAI_API_KEY is not configured or unreachable
    ai_status = get_ai_status()
    lower_msg = user_message.lower()
    has_medical_flag = any(kw in lower_msg for kw in MEDICAL_KEYWORDS)

    lines = [
        "**AI API Fallback Notice:** Live LLM responses require setting `GEMINI_API_KEY` (or `OPENAI_API_KEY`) in `.env` "
        f"(current status: `{ai_status['model']}`).",
        "",
    ]

    if err and ai_status["configured"]:
        lines.append(f"_Connection detail: {err}_")
        lines.append("")

    if has_medical_flag:
        lines.extend(
            [
                "**Safety First:** Because your message mentions physical pain, symptoms, or a medical concern, "
                "SmartFit AI cannot diagnose conditions or prescribe treatment. Please pause strenuous training and consult a licensed doctor or physiotherapist before continuing.",
                "",
            ]
        )

    goal = profile.fitness_goal if (profile and profile.ai_memory_consent) else "General Fitness"
    budget = profile.daily_budget_pkr if (profile and profile.ai_memory_consent) else 800
    equip = profile.available_equipment if (profile and profile.ai_memory_consent) else "Bodyweight"

    lines.extend(
        [
            f"**Profile-Aware Guidance ({goal} | Equipment: {equip} | Budget ~PKR {budget}/day):**",
            "1. **Clarify Your Baseline:** Share your current weight, weekly workout days, and exact equipment so we can dial in volume.",
            "2. **Actionable Next Step:** Use our **AI Workout Generator** for a structured weekly split and the **Pakistani Budget Meal Planner** for PKR-estimated meals (eggs, daal, roti, chicken, yogurt, chana).",
            "3. **Follow-up Question:** How many days per week (e.g., 3, 4, or 5) can you realistically train for 35–45 minutes?",
        ]
    )

    return {
        "reply": "\n".join(lines),
        "provider": "offline-fallback",
        "is_fallback": True,
        "error": err,
    }
