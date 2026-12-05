import json
import uuid
from datetime import date, datetime

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from app.ai.analytics_and_matching import analyze_user_progress
from app.ai.assistant import ask_fitness_assistant
from app.ai.llm_client import get_ai_status
from app.ai.meal_planner import generate_pakistani_meal_plan
from app.ai.workout_engine import (
    apply_reschedule_proposal,
    create_plan_sessions_for_week,
    generate_workout_plan_data,
    propose_reschedule,
)
from app.extensions import db
from app.models import (
    AIConversation,
    AIConversationMessage,
    FoodPriceConfig,
    MealPlan,
    ProgressRecord,
    WorkoutPlan,
    WorkoutSession,
)
from app.models.user import utcnow

ai_bp = Blueprint("ai", __name__, url_prefix="/ai")


def _get_or_create_conversation(conv_id=None) -> AIConversation:
    if conv_id:
        conv = db.session.get(AIConversation, conv_id)
        if conv:
            if current_user.is_authenticated and conv.user_id == current_user.id:
                return conv
            if not current_user.is_authenticated and conv.session_key == session.get("ai_guest_key"):
                return conv

    if current_user.is_authenticated:
        conv = (
            AIConversation.query.filter_by(user_id=current_user.id)
            .order_by(AIConversation.updated_at.desc())
            .first()
        )
        if not conv:
            conv = AIConversation(
                user_id=current_user.id,
                session_key=uuid.uuid4().hex,
                title="Personal Fitness Consultation",
            )
            db.session.add(conv)
            db.session.commit()
        return conv

    guest_key = session.get("ai_guest_key")
    if not guest_key:
        guest_key = uuid.uuid4().hex
        session["ai_guest_key"] = guest_key
    conv = AIConversation.query.filter_by(session_key=guest_key).order_by(AIConversation.updated_at.desc()).first()
    if not conv:
        conv = AIConversation(user_id=None, session_key=guest_key, title="Guest Fitness Session")
        db.session.add(conv)
        db.session.commit()
    return conv


# ---------------------------------------------------------------------------
# AI Fitness Assistant
# ---------------------------------------------------------------------------
@ai_bp.route("/assistant", methods=["GET"])
def assistant():
    conv_id = request.args.get("conversation_id", type=int)
    active_conv = _get_or_create_conversation(conv_id)
    conversations = []
    if current_user.is_authenticated:
        conversations = (
            AIConversation.query.filter_by(user_id=current_user.id)
            .order_by(AIConversation.updated_at.desc())
            .limit(12)
            .all()
        )

    return render_template(
        "ai/assistant.html",
        conversation=active_conv,
        conversations=conversations,
        ai_status=get_ai_status(),
    )


@ai_bp.route("/assistant/new", methods=["POST"])
def new_conversation():
    if current_user.is_authenticated:
        conv = AIConversation(
            user_id=current_user.id,
            session_key=uuid.uuid4().hex,
            title="New Fitness Consultation",
        )
    else:
        guest_key = session.get("ai_guest_key") or uuid.uuid4().hex
        session["ai_guest_key"] = guest_key
        conv = AIConversation(user_id=None, session_key=guest_key, title="Guest Fitness Session")
    db.session.add(conv)
    db.session.commit()
    return redirect(url_for("ai.assistant", conversation_id=conv.id))


@ai_bp.route("/assistant/chat", methods=["POST"])
def assistant_chat():
    payload = request.get_json(silent=True) or request.form
    message = str(payload.get("message", "")).strip()
    conv_id = payload.get("conversation_id")
    try:
        conv_id = int(conv_id) if conv_id else None
    except (TypeError, ValueError):
        conv_id = None

    if not message:
        return jsonify({"error": "Please enter a fitness question or goal."}), 400

    conv = _get_or_create_conversation(conv_id)
    if conv.title in {"Personal Fitness Consultation", "New Fitness Consultation", "Guest Fitness Session"}:
        conv.title = message[:60] + ("..." if len(message) > 60 else "")

    history = list(conv.messages)
    profile = current_user.customer_profile if current_user.is_authenticated else None

    result = ask_fitness_assistant(message, history, profile=profile)

    user_msg = AIConversationMessage(conversation_id=conv.id, sender="user", content=message)
    bot_msg = AIConversationMessage(
        conversation_id=conv.id,
        sender="assistant",
        content=result["reply"],
        ai_provider=result["provider"],
    )
    conv.updated_at = utcnow()
    db.session.add(user_msg)
    db.session.add(bot_msg)
    db.session.commit()

    return jsonify(
        {
            "conversation_id": conv.id,
            "reply": result["reply"],
            "provider": result["provider"],
            "is_fallback": result["is_fallback"],
        }
    )


# ---------------------------------------------------------------------------
# AI Workout Generator & Smart Workout Rescheduler
# ---------------------------------------------------------------------------
@ai_bp.route("/workout", methods=["GET"])
@login_required
def workout_generator():
    plans = (
        WorkoutPlan.query.filter_by(user_id=current_user.id)
        .order_by(WorkoutPlan.created_at.desc())
        .all()
    )
    active_plan = next((p for p in plans if p.is_active), plans[0] if plans else None)
    return render_template(
        "ai/workout.html",
        active_plan=active_plan,
        plans=plans,
        profile=current_user.customer_profile,
        ai_status=get_ai_status(),
    )


@ai_bp.route("/workout/generate", methods=["POST"])
@login_required
def generate_workout():
    params = {
        "age": request.form.get("age", 24),
        "height_cm": request.form.get("height_cm", 172),
        "weight_kg": request.form.get("weight_kg", 70),
        "fitness_goal": request.form.get("fitness_goal", "Muscle building"),
        "experience_level": request.form.get("experience_level", "Beginner"),
        "location": request.form.get("location", "Home"),
        "equipment": request.form.get("equipment", "Bodyweight Only"),
        "days_per_week": request.form.get("days_per_week", 4),
        "daily_duration_min": request.form.get("daily_duration_min", 45),
    }

    plan_data = generate_workout_plan_data(params)

    # Deactivate old plans
    WorkoutPlan.query.filter_by(user_id=current_user.id, is_active=True).update({"is_active": False})

    plan = WorkoutPlan(
        user_id=current_user.id,
        title=plan_data.get("title", f"{params['days_per_week']}-Day {params['fitness_goal']} Plan"),
        fitness_goal=params["fitness_goal"],
        experience_level=params["experience_level"],
        location=params["location"],
        equipment=params["equipment"],
        days_per_week=int(params["days_per_week"]),
        daily_duration_min=int(params["daily_duration_min"]),
        ai_source=plan_data.get("ai_source", "fallback"),
        summary=plan_data.get("summary", ""),
        is_active=True,
    )
    db.session.add(plan)
    db.session.flush()
    create_plan_sessions_for_week(plan, plan_data.get("days", []))
    db.session.commit()

    if plan_data.get("is_fallback"):
        flash(
            f"Workout plan saved ({plan_data.get('ai_notice')}).",
            "info",
        )
    else:
        flash("Personalized AI workout plan generated and saved!", "success")
    return redirect(url_for("ai.workout_generator"))


@ai_bp.route("/workout/activate/<int:plan_id>", methods=["POST"])
@login_required
def activate_workout_plan(plan_id: int):
    plan = WorkoutPlan.query.filter_by(id=plan_id, user_id=current_user.id).first_or_404()
    WorkoutPlan.query.filter_by(user_id=current_user.id, is_active=True).update({"is_active": False})
    plan.is_active = True
    db.session.commit()
    flash(f"Activated plan: {plan.title}", "success")
    return redirect(url_for("ai.workout_generator"))


@ai_bp.route("/workout/session/<int:session_id>/complete", methods=["POST"])
@login_required
def complete_workout_session(session_id: int):
    sess = WorkoutSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    if sess.status == "completed":
        sess.status = "scheduled"
        sess.completed_at = None
        flash(f"Marked {sess.day_name} as scheduled.", "info")
    else:
        sess.status = "completed"
        sess.completed_at = utcnow()
        flash(f"Great job! Completed {sess.day_name} ({sess.focus_area}).", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("ai.workout_generator"))


@ai_bp.route("/workout/session/<int:session_id>/edit", methods=["POST"])
@login_required
def edit_workout_session(session_id: int):
    sess = WorkoutSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    focus = request.form.get("focus_area", "").strip()
    duration = request.form.get("duration_min", type=int)
    notes = request.form.get("notes", "").strip()
    is_rest = request.form.get("is_rest_day") == "1"

    if focus:
        sess.focus_area = focus[:120]
    if duration is not None and 0 <= duration <= 180:
        sess.duration_min = duration
    sess.notes = notes
    sess.is_rest_day = is_rest
    db.session.commit()
    flash(f"Updated {sess.day_name} workout session.", "success")
    return redirect(url_for("ai.workout_generator"))


@ai_bp.route("/workout/reschedule/<int:session_id>", methods=["GET", "POST"])
@login_required
def reschedule_workout(session_id: int):
    sess = WorkoutSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    plan = sess.plan
    proposal = propose_reschedule(plan, sess)

    if request.method == "POST":
        decision = request.form.get("decision", "reject")
        if decision == "accept" and proposal.get("can_reschedule"):
            apply_reschedule_proposal(proposal)
            flash("Smart reschedule applied! Recovery days have been preserved.", "success")
        else:
            flash("Suggested reschedule rejected. Original weekly schedule kept.", "info")
        return redirect(url_for("ai.workout_generator"))

    return render_template("ai/reschedule.html", session_obj=sess, plan=plan, proposal=proposal)


# ---------------------------------------------------------------------------
# Pakistani Budget Meal Planner
# ---------------------------------------------------------------------------
@ai_bp.route("/meal-planner", methods=["GET", "POST"])
@login_required
def meal_planner():
    if request.method == "POST":
        params = {
            "fitness_goal": request.form.get("fitness_goal", "Muscle building"),
            "daily_budget_pkr": request.form.get("daily_budget_pkr", 800),
            "dietary_preferences": request.form.get("dietary_preferences", "Standard Pakistani"),
            "food_allergies": request.form.get("food_allergies", "None"),
            "meals_per_day": request.form.get("meals_per_day", 4),
        }
        result = generate_pakistani_meal_plan(params)

        MealPlan.query.filter_by(user_id=current_user.id, is_active=True).update({"is_active": False})
        plan = MealPlan(
            user_id=current_user.id,
            title=result.get("title", "Pakistani Budget Meal Plan"),
            fitness_goal=params["fitness_goal"],
            daily_budget_pkr=int(params["daily_budget_pkr"]),
            dietary_preferences=params["dietary_preferences"],
            food_allergies=params["food_allergies"],
            meals_per_day=int(params["meals_per_day"]),
            estimated_daily_cost_pkr=int(result.get("estimated_daily_cost_pkr", 0)),
            estimated_calories=int(result.get("estimated_calories", 0)),
            protein_g=int(result.get("protein_g", 0)),
            carbs_g=int(result.get("carbs_g", 0)),
            fats_g=int(result.get("fats_g", 0)),
            plan_json=json.dumps(result),
            ai_source=result.get("ai_source", "fallback"),
            is_active=True,
        )
        db.session.add(plan)
        db.session.commit()
        flash("Pakistani budget meal plan generated and saved!", "success")
        return redirect(url_for("ai.meal_planner"))

    plans = (
        MealPlan.query.filter_by(user_id=current_user.id)
        .order_by(MealPlan.created_at.desc())
        .all()
    )
    active_meal_plan = next((p for p in plans if p.is_active), plans[0] if plans else None)
    food_configs = FoodPriceConfig.query.order_by(FoodPriceConfig.food_name).all()
    return render_template(
        "ai/meal_planner.html",
        active_meal_plan=active_meal_plan,
        plans=plans,
        food_configs=food_configs,
        profile=current_user.customer_profile,
        ai_status=get_ai_status(),
    )


# ---------------------------------------------------------------------------
# AI Fitness Progress Analyzer
# ---------------------------------------------------------------------------
@ai_bp.route("/progress", methods=["GET", "POST"])
@login_required
def progress_analyzer():
    if request.method == "POST":
        try:
            rec_date_str = request.form.get("recorded_date") or date.today().isoformat()
            rec_date = datetime.strptime(rec_date_str, "%Y-%m-%d").date()
            weight_kg = float(request.form.get("weight_kg"))
            height_cm = request.form.get("height_cm", type=float)
            if not height_cm and current_user.customer_profile and current_user.customer_profile.height_cm:
                height_cm = current_user.customer_profile.height_cm
            bmi = round(weight_kg / ((height_cm / 100.0) ** 2), 1) if height_cm and height_cm > 0 else None

            record = ProgressRecord(
                user_id=current_user.id,
                recorded_date=rec_date,
                weight_kg=weight_kg,
                height_cm=height_cm,
                bmi=bmi,
                waist_cm=request.form.get("waist_cm", type=float),
                chest_cm=request.form.get("chest_cm", type=float),
                arms_cm=request.form.get("arms_cm", type=float),
                workout_completed=request.form.get("workout_completed") == "1",
                active_minutes=request.form.get("active_minutes", type=int) or 0,
                steps=request.form.get("steps", type=int) or 0,
                goal_note=(request.form.get("goal_note") or "").strip()[:255],
            )
            db.session.add(record)

            # Sync latest weight to profile if present
            if current_user.customer_profile:
                current_user.customer_profile.current_weight_kg = weight_kg
                if height_cm:
                    current_user.customer_profile.height_cm = height_cm

            db.session.commit()
            flash("Progress record logged to your analytics history.", "success")
            return redirect(url_for("ai.progress_analyzer"))
        except Exception as exc:
            flash(f"Could not save progress entry: {exc}", "danger")

    records = (
        ProgressRecord.query.filter_by(user_id=current_user.id)
        .order_by(ProgressRecord.recorded_date.asc())
        .all()
    )
    active_plan = WorkoutPlan.query.filter_by(user_id=current_user.id, is_active=True).first()
    analysis = analyze_user_progress(records, current_user.customer_profile, active_plan)

    chart_labels = [r.recorded_date.strftime("%d %b") for r in records]
    chart_weights = [r.weight_kg for r in records]
    chart_minutes = [r.active_minutes for r in records]

    return render_template(
        "ai/progress.html",
        records=list(reversed(records)),
        analysis=analysis,
        chart_labels=chart_labels,
        chart_weights=chart_weights,
        chart_minutes=chart_minutes,
        profile=current_user.customer_profile,
    )
