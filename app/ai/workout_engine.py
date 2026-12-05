"""
AI Workout Generator & Smart Workout Rescheduler.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Dict, List

from app.ai.llm_client import extract_json_object, generate_chat_completion
from app.models import WorkoutPlan, WorkoutSession

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _build_fallback_schedule(
    goal: str,
    experience: str,
    location: str,
    equipment: str,
    days_per_week: int,
    duration_min: int,
) -> Dict[str, Any]:
    """Deterministic fallback workout generator when LLM API key is unavailable."""
    eq_lower = (equipment or "").lower()
    has_dumbbells = "dumbbell" in eq_lower or "gym" in location.lower()
    has_bands = "band" in eq_lower

    sets_main = 4 if experience.lower() in {"intermediate", "advanced"} else 3
    reps_main = "6-10" if "strength" in goal.lower() else ("12-15" if "fat" in goal.lower() else "8-12")
    rest_main = "90s" if "strength" in goal.lower() or "muscle" in goal.lower() else "60s"

    push_ex = [
        {
            "name": "Dumbbell Floor / Bench Press" if has_dumbbells else "Incline or Standard Push-Ups",
            "sets": sets_main,
            "reps": reps_main,
            "rest": rest_main,
            "instructions": "Control the lowering phase for 2 seconds and press smoothly.",
        },
        {
            "name": "Dumbbell Overhead Shoulder Press" if has_dumbbells else "Pike Push-Ups",
            "sets": 3,
            "reps": "10-12",
            "rest": "75s",
            "instructions": "Brace your core and keep ribs stacked over hips.",
        },
        {
            "name": "Resistance Band Triceps Pushdown" if has_bands else "Bench / Chair Triceps Dips",
            "sets": 3,
            "reps": "12-15",
            "rest": "60s",
            "instructions": "Keep elbows tucked close to your torso throughout.",
        },
    ]

    pull_ex = [
        {
            "name": "Single-Arm Dumbbell Row" if has_dumbbells else "Inverted Bodyweight Row / Towel Row",
            "sets": sets_main,
            "reps": reps_main,
            "rest": rest_main,
            "instructions": "Pull elbow toward your hip and pause briefly at the top.",
        },
        {
            "name": "Band Face Pulls" if has_bands else "Prone Y-T-W Raises",
            "sets": 3,
            "reps": "15",
            "rest": "45s",
            "instructions": "Squeeze rear delts and upper back without shrugging.",
        },
        {
            "name": "Dumbbell Hammer Curls" if has_dumbbells else "Doorframe / Band Biceps Curls",
            "sets": 3,
            "reps": "12",
            "rest": "60s",
            "instructions": "Avoid swinging your torso; keep wrists neutral.",
        },
    ]

    legs_ex = [
        {
            "name": "Dumbbell Goblet Squats" if has_dumbbells else "Tempo Bodyweight Squats",
            "sets": sets_main,
            "reps": reps_main,
            "rest": rest_main,
            "instructions": "Sit hips back and keep knees tracking over mid-foot.",
        },
        {
            "name": "Dumbbell Romanian Deadlift" if has_dumbbells else "Single-Leg Glute Bridges",
            "sets": 3,
            "reps": "10-12",
            "rest": "75s",
            "instructions": "Keep spine neutral and feel tension in hamstrings and glutes.",
        },
        {
            "name": "Forearm Plank Hold",
            "sets": 3,
            "reps": "45s",
            "rest": "45s",
            "instructions": "Squeeze glutes and brace abs steadily.",
        },
    ]

    cond_ex = [
        {
            "name": "Brisk Jumping Jacks / Shadow Boxing",
            "sets": 4,
            "reps": "60s",
            "rest": "30s",
            "instructions": "Maintain a steady athletic rhythm you can sustain.",
        },
        {
            "name": "Alternating Reverse Lunges",
            "sets": 3,
            "reps": "12/leg",
            "rest": "60s",
            "instructions": "Step back softly and drive through the front heel.",
        },
        {
            "name": "Mountain Climbers",
            "sets": 3,
            "reps": "30s",
            "rest": "45s",
            "instructions": "Keep shoulders stacked over wrists and hips steady.",
        },
    ]

    templates_by_days = {
        3: [
            ("Full Body Strength A", False, push_ex[:2] + legs_ex[:1]),
            ("Rest & Light Walk", True, []),
            ("Full Body Strength B", False, pull_ex[:2] + legs_ex[1:]),
            ("Rest & Mobility", True, []),
            ("Full Body Conditioning", False, cond_ex),
            ("Rest Day", True, []),
            ("Rest Day", True, []),
        ],
        4: [
            ("Upper Body Push", False, push_ex),
            ("Lower Body & Core", False, legs_ex),
            ("Active Recovery", True, []),
            ("Upper Body Pull", False, pull_ex),
            ("Conditioning & Full Body", False, cond_ex),
            ("Rest Day", True, []),
            ("Rest Day", True, []),
        ],
        5: [
            ("Upper Body Push", False, push_ex),
            ("Lower Body Strength", False, legs_ex),
            ("Active Recovery", True, []),
            ("Upper Body Pull", False, pull_ex),
            ("Athletic Conditioning", False, cond_ex),
            ("Full Body & Core", False, push_ex[:1] + pull_ex[:1] + legs_ex[2:]),
            ("Rest Day", True, []),
        ],
        6: [
            ("Upper Body Push", False, push_ex),
            ("Lower Body Strength", False, legs_ex),
            ("Upper Body Pull", False, pull_ex),
            ("Conditioning & Core", False, cond_ex),
            ("Upper Body Hypertrophy", False, push_ex[:2] + pull_ex[:1]),
            ("Lower Body & Mobility", False, legs_ex[:2] + cond_ex[1:2]),
            ("Mandatory Rest Day", True, []),
        ],
    }
    clamped = min(6, max(3, int(days_per_week)))
    chosen = templates_by_days.get(clamped, templates_by_days[4])

    days = []
    for i, (focus, is_rest, exs) in enumerate(chosen, start=1):
        days.append(
            {
                "day_number": i,
                "day_name": DAY_NAMES[i - 1],
                "focus_area": focus,
                "is_rest_day": is_rest,
                "duration_min": 0 if is_rest else int(duration_min),
                "exercises": exs,
            }
        )

    return {
        "title": f"{clamped}-Day {goal} Plan ({experience})",
        "summary": f"Structured {clamped}-day {goal.lower()} plan for {location.lower()} training using {equipment}.",
        "days": days,
    }


def generate_workout_plan_data(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a 7-day personalized workout plan via LLM API (if configured),
    falling back gracefully to a safe structured builder when offline.
    """
    goal = params.get("fitness_goal", "General Fitness")
    exp = params.get("experience_level", "Beginner")
    location = params.get("location", "Home")
    equipment = params.get("equipment", "Bodyweight Only")
    days_per_week = min(6, max(2, int(params.get("days_per_week", 4))))
    duration_min = min(120, max(15, int(params.get("daily_duration_min", 45))))
    age = params.get("age", 25)
    height = params.get("height_cm", 172)
    weight = params.get("weight_kg", 70)

    system_prompt = (
        "You are an expert certified strength and conditioning coach. Return ONLY valid JSON with keys: "
        '"title" (string), "summary" (string), "days" (array of exactly 7 objects for Monday..Sunday). '
        'Each day object must contain: "day_number" (1..7), "day_name", "focus_area", "is_rest_day" (boolean), '
        '"duration_min" (integer), and "exercises" (array of objects with "name", "sets", "reps", "rest", "instructions"). '
        "Include appropriate rest days and safe exercise form cues."
    )
    user_prompt = (
        f"Build a 7-day weekly workout plan for: Age {age}, Height {height}cm, Weight {weight}kg, "
        f"Goal: {goal}, Experience: {exp}, Location: {location}, Equipment: {equipment}, "
        f"Training Days/Week: {days_per_week}, Daily Workout Duration: {duration_min} minutes."
    )

    raw_text, provider, err = generate_chat_completion(
        system_prompt,
        [{"role": "user", "content": user_prompt}],
        temperature=0.4,
        expect_json=True,
    )
    parsed = extract_json_object(raw_text) if raw_text else None
    if parsed and isinstance(parsed.get("days"), list) and len(parsed["days"]) == 7:
        parsed["ai_source"] = provider
        parsed["is_fallback"] = False
        parsed["api_notice"] = None
        return parsed

    fallback = _build_fallback_schedule(goal, exp, location, equipment, days_per_week, duration_min)
    fallback["ai_source"] = "offline-fallback"
    fallback["is_fallback"] = True
    fallback["api_notice"] = err or "Generated with offline exercise builder because no LLM API key is configured."
    return fallback


def propose_reschedule(plan: WorkoutPlan, missed_session: WorkoutSession) -> Dict[str, Any]:
    """
    Smart Workout Rescheduler:
    Analyzes remaining sessions in the weekly plan after a missed session.
    Moves the missed workout onto a remaining rest day while preserving at least
    one rest/recovery day and never stacking two full workouts on the same day.
    """
    sessions = sorted(plan.sessions, key=lambda s: s.day_number)
    remaining = [s for s in sessions if s.day_number > missed_session.day_number]
    remaining_rest_days = [s for s in remaining if s.is_rest_day]
    total_rest_days = sum(1 for s in sessions if s.is_rest_day)

    if missed_session.is_rest_day:
        return {
            "can_reschedule": False,
            "reason": "Rest days do not need to be rescheduled.",
            "proposed_changes": [],
        }

    # Ensure we always preserve at least 1 recovery day in the week
    if len(remaining_rest_days) >= 1 and total_rest_days >= 2:
        # Pick the first remaining rest day that isn't adjacent to back-to-back extreme fatigue if possible
        target_slot = remaining_rest_days[0]
        proposed = [
            {
                "session_id": missed_session.id,
                "day_name": missed_session.day_name,
                "action": "mark_missed",
                "new_focus": f"Missed -> Shifted to {target_slot.day_name}",
                "new_is_rest": True,
                "new_duration_min": 0,
                "new_exercises": [],
            },
            {
                "session_id": target_slot.id,
                "day_name": target_slot.day_name,
                "action": "reassign_rest_day",
                "new_focus": f"{missed_session.focus_area} (Rescheduled)",
                "new_is_rest": False,
                "new_duration_min": missed_session.duration_min or plan.daily_duration_min,
                "new_exercises": missed_session.exercises,
            },
        ]
        return {
            "can_reschedule": True,
            "strategy": "Safe Rest-Day Slot Swap",
            "reason": (
                f"Moved '{missed_session.focus_area}' from {missed_session.day_name} to "
                f"{target_slot.day_name} (previously rest), keeping {total_rest_days - 1} recovery day(s) intact and avoiding double workouts."
            ),
            "proposed_changes": proposed,
        }

    # Otherwise, compress gently without stacking two workouts on one day:
    # mark missed and keep remaining recovery intact
    return {
        "can_reschedule": True,
        "strategy": "Recovery-First Skip & Carry Forward",
        "reason": (
            f"Only {len(remaining_rest_days)} recovery slot remains this week. To preserve essential muscle recovery "
            f"and avoid stacking excessive workouts, {missed_session.day_name} is logged as missed and your remaining sessions continue as scheduled."
        ),
        "proposed_changes": [
            {
                "session_id": missed_session.id,
                "day_name": missed_session.day_name,
                "action": "mark_missed",
                "new_focus": f"{missed_session.focus_area} (Skipped for Recovery)",
                "new_is_rest": missed_session.is_rest_day,
                "new_duration_min": missed_session.duration_min,
                "new_exercises": missed_session.exercises,
            }
        ],
    }


def apply_reschedule_proposal(proposal: Dict[str, Any]) -> None:
    """Persist an accepted reschedule proposal to the database."""
    from app.extensions import db

    for change in proposal.get("proposed_changes", []):
        sess = db.session.get(WorkoutSession, change["session_id"])
        if not sess:
            continue
        if change["action"] == "mark_missed":
            sess.status = "missed"
            sess.notes = f"Rescheduled safely: {proposal.get('strategy', '')}"
        elif change["action"] == "reassign_rest_day":
            sess.focus_area = change["new_focus"]
            sess.is_rest_day = False
            sess.duration_min = int(change["new_duration_min"])
            sess.exercises = change["new_exercises"]
            sess.status = "rescheduled"
            sess.notes = "Rescheduled from earlier missed day"
    db.session.commit()


def create_plan_sessions_for_week(plan: WorkoutPlan, days_data: List[Dict[str, Any]]) -> None:
    from app.extensions import db

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    for day in days_data:
        day_num = int(day.get("day_number", 1))
        sched_date = monday + timedelta(days=day_num - 1)
        sess = WorkoutSession(
            plan_id=plan.id,
            user_id=plan.user_id,
            day_number=day_num,
            day_name=day.get("day_name") or DAY_NAMES[min(6, max(0, day_num - 1))],
            focus_area=day.get("focus_area", "Training"),
            is_rest_day=bool(day.get("is_rest_day", False)),
            duration_min=int(day.get("duration_min", 0 if day.get("is_rest_day") else plan.daily_duration_min)),
            exercises_json=json.dumps(day.get("exercises") or []),
            status="scheduled",
            scheduled_date=sched_date,
        )
        db.session.add(sess)
