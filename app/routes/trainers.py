import uuid
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.ai.analytics_and_matching import recommend_trainers_ai
from app.extensions import db
from app.models import (
    Booking,
    FavoriteTrainer,
    Review,
    TrainerAvailability,
    TrainerCertification,
    TrainerProfile,
    User,
)
from app.services.authz import roles_required
from app.services.notifications import create_notification
from app.services.uploads import save_uploaded_file

trainers_bp = Blueprint("trainers", __name__)

SPECIALIZATION_CHOICES = [
    "Weight loss",
    "Muscle building",
    "Bodybuilding",
    "Strength training",
    "Personal fitness",
    "Home workout coaching",
    "Sports fitness",
]


@trainers_bp.route("/trainers")
def marketplace():
    search = request.args.get("search", "").strip()
    city = request.args.get("city", "").strip()
    specialization = request.args.get("specialization", "").strip()
    training_type = request.args.get("training_type", "").strip()
    max_price = request.args.get("max_price", type=int)
    min_rating = request.args.get("min_rating", type=float)
    sort_by = request.args.get("sort", "rating").strip()

    query = (
        TrainerProfile.query.filter_by(verification_status="approved", is_verified=True)
        .join(TrainerProfile.user)
        .filter(User.is_active.is_(True))
    )

    if search:
        like_pat = f"%{search}%"
        query = query.filter(
            db.or_(
                User.full_name.ilike(like_pat),
                TrainerProfile.bio.ilike(like_pat),
                TrainerProfile.specializations.ilike(like_pat),
                TrainerProfile.service_area.ilike(like_pat),
            )
        )

    if city and city.lower() != "all":
        query = query.filter(TrainerProfile.city.ilike(f"%{city}%"))

    if specialization and specialization.lower() != "all":
        query = query.filter(TrainerProfile.specializations.ilike(f"%{specialization}%"))

    if training_type and training_type.lower() != "all":
        if training_type.lower() in {"online", "physical"}:
            query = query.filter(TrainerProfile.training_type.in_([training_type.lower(), "both"]))
        else:
            query = query.filter(TrainerProfile.training_type == training_type.lower())

    if max_price:
        query = query.filter(TrainerProfile.session_price_pkr <= max_price)

    if min_rating:
        query = query.filter(TrainerProfile.average_rating >= min_rating)

    if sort_by == "price_asc":
        query = query.order_by(TrainerProfile.session_price_pkr.asc())
    elif sort_by == "price_desc":
        query = query.order_by(TrainerProfile.session_price_pkr.desc())
    elif sort_by == "experience":
        query = query.order_by(TrainerProfile.years_experience.desc())
    else:
        query = query.order_by(TrainerProfile.average_rating.desc(), TrainerProfile.total_reviews.desc())

    trainers = query.all()

    # AI Trainer Matching (optional query params)
    ai_matches = []
    if request.args.get("ai_match") == "1":
        ai_goal = request.args.get("ai_goal", "Muscle building")
        ai_city = request.args.get("ai_city", "Lahore")
        ai_budget = request.args.get("ai_budget", type=int) or 3500
        ai_type = request.args.get("ai_type", "both")
        ai_matches = recommend_trainers_ai(ai_goal, ai_city, ai_budget, ai_type, top_k=3)

    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.trainer_id for f in FavoriteTrainer.query.filter_by(customer_id=current_user.id).all()}

    cities = sorted({t.city for t in TrainerProfile.query.filter_by(verification_status="approved").all()})

    return render_template(
        "trainers/marketplace.html",
        trainers=trainers,
        ai_matches=ai_matches,
        fav_ids=fav_ids,
        cities=cities,
        specializations=SPECIALIZATION_CHOICES,
        filters={
            "search": search,
            "city": city,
            "specialization": specialization,
            "training_type": training_type,
            "max_price": max_price or "",
            "min_rating": min_rating or "",
            "sort": sort_by,
        },
    )


@trainers_bp.route("/trainers/compare")
def compare_trainers():
    raw_ids = request.args.getlist("ids")
    ids = []
    for x in raw_ids:
        try:
            ids.append(int(x))
        except ValueError:
            pass
    selected = (
        TrainerProfile.query.filter(TrainerProfile.id.in_(ids[:3]), TrainerProfile.verification_status == "approved").all()
        if ids
        else []
    )
    return render_template("trainers/compare.html", trainers=selected)


@trainers_bp.route("/trainers/<int:trainer_id>")
def trainer_detail(trainer_id: int):
    trainer = TrainerProfile.query.get_or_404(trainer_id)
    if trainer.verification_status != "approved" and not (
        current_user.is_authenticated and (current_user.is_admin or current_user.id == trainer.user_id)
    ):
        flash("This trainer profile is pending verification.", "warning")
        return redirect(url_for("trainers.marketplace"))

    slots = (
        TrainerAvailability.query.filter_by(trainer_id=trainer.id, is_active=True)
        .order_by(TrainerAvailability.day_of_week, TrainerAvailability.start_time)
        .all()
    )
    reviews = Review.query.filter_by(trainer_id=trainer.id).order_by(Review.created_at.desc()).all()

    is_favorite = False
    customer_bookings = []
    if current_user.is_authenticated:
        is_favorite = (
            FavoriteTrainer.query.filter_by(customer_id=current_user.id, trainer_id=trainer.id).first() is not None
        )
        customer_bookings = (
            Booking.query.filter_by(customer_id=current_user.id, trainer_id=trainer.id)
            .order_by(Booking.created_at.desc())
            .all()
        )

    return render_template(
        "trainers/detail.html",
        trainer=trainer,
        slots=slots,
        reviews=reviews,
        is_favorite=is_favorite,
        customer_bookings=customer_bookings,
    )


@trainers_bp.route("/trainers/<int:trainer_id>/favorite", methods=["POST"])
@login_required
def toggle_favorite(trainer_id: int):
    trainer = TrainerProfile.query.get_or_404(trainer_id)
    existing = FavoriteTrainer.query.filter_by(customer_id=current_user.id, trainer_id=trainer.id).first()
    if existing:
        db.session.delete(existing)
        flash(f"Removed {trainer.user.full_name} from saved trainers.", "info")
    else:
        db.session.add(FavoriteTrainer(customer_id=current_user.id, trainer_id=trainer.id))
        flash(f"Saved {trainer.user.full_name} to your favorite trainers.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("trainers.trainer_detail", trainer_id=trainer.id))


@trainers_bp.route("/trainers/<int:trainer_id>/book", methods=["POST"])
@login_required
def book_trainer(trainer_id: int):
    trainer = TrainerProfile.query.get_or_404(trainer_id)
    if trainer.verification_status != "approved" or not trainer.user.is_active:
        flash("This trainer is not currently verified for bookings.", "danger")
        return redirect(url_for("trainers.marketplace"))

    if current_user.id == trainer.user_id:
        flash("You cannot book a session with yourself.", "warning")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    training_type = request.form.get("training_type", "online").strip().lower()
    session_date_str = request.form.get("session_date", "").strip()
    slot_id = request.form.get("availability_id", type=int)
    location_address = request.form.get("location_address", "").strip()
    goals_note = request.form.get("goals_note", "").strip()

    if training_type not in {"online", "physical"}:
        flash("Please choose either Online or Physical training.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    if trainer.training_type != "both" and trainer.training_type != training_type:
        flash(f"This trainer only offers {trainer.training_type} training.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    if training_type == "physical" and len(location_address) < 5:
        flash("Please provide your preferred physical training location/address.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    try:
        session_date = datetime.strptime(session_date_str, "%Y-%m-%d").date()
    except ValueError:
        flash("Please choose a valid session date.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    if session_date < datetime.now().date():
        flash("Please select today or a future date.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    slot = TrainerAvailability.query.filter_by(id=slot_id, trainer_id=trainer.id, is_active=True).first()
    if not slot:
        flash("Please select an active availability slot from the trainer's schedule.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    if session_date.weekday() != slot.day_of_week:
        flash(f"The chosen date must fall on a {slot.day_name} to match the selected time slot.", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    # Double-booking conflict check: prevent two pending/accepted bookings for same trainer, date, start_time
    conflict = Booking.query.filter(
        Booking.trainer_id == trainer.id,
        Booking.session_date == session_date,
        Booking.start_time == slot.start_time,
        Booking.status.in_(["pending", "accepted"]),
    ).first()
    if conflict:
        flash(
            f"Time slot {slot.start_time}-{slot.end_time} on {session_date.isoformat()} is already booked. Please choose another slot.",
            "danger",
        )
        return redirect(url_for("trainers.trainer_detail", trainer_id=trainer.id))

    booking = Booking(
        booking_code=f"BK-{uuid.uuid4().hex[:7].upper()}",
        customer_id=current_user.id,
        trainer_id=trainer.id,
        availability_id=slot.id,
        training_type=training_type,
        session_date=session_date,
        start_time=slot.start_time,
        end_time=slot.end_time,
        location_address=location_address if training_type == "physical" else "Online Video Session",
        goals_note=goals_note,
        price_pkr=trainer.session_price_pkr,
        status="pending",
    )
    db.session.add(booking)
    create_notification(
        trainer.user_id,
        "New Booking Request",
        f"{current_user.full_name} requested a {training_type} session on {session_date.isoformat()} at {slot.start_time}.",
        category="booking",
        link_url="/trainer/dashboard",
        commit=False,
    )
    create_notification(
        current_user.id,
        "Booking Request Sent",
        f"Booking {booking.booking_code} with {trainer.user.full_name} is pending trainer approval.",
        category="booking",
        link_url="/dashboard",
        commit=False,
    )
    db.session.commit()

    flash(f"Booking request {booking.booking_code} sent to {trainer.user.full_name}!", "success")
    return redirect(url_for("dashboards.customer_dashboard"))


@trainers_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    if booking.customer_id != current_user.id and not current_user.is_admin:
        flash("You are not authorized to cancel this booking.", "danger")
        return redirect(url_for("dashboards.customer_dashboard"))

    if booking.status not in {"pending", "accepted"}:
        flash("Only pending or accepted bookings can be cancelled.", "warning")
        return redirect(request.referrer or url_for("dashboards.customer_dashboard"))

    booking.status = "cancelled"
    create_notification(
        booking.trainer.user_id,
        "Booking Cancelled",
        f"Booking {booking.booking_code} on {booking.session_date.isoformat()} was cancelled by the customer.",
        category="booking",
        link_url="/trainer/dashboard",
        commit=False,
    )
    db.session.commit()
    flash(f"Booking {booking.booking_code} has been cancelled.", "info")
    return redirect(request.referrer or url_for("dashboards.customer_dashboard"))


@trainers_bp.route("/bookings/<int:booking_id>/review", methods=["POST"])
@login_required
def review_booking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    if booking.customer_id != current_user.id:
        flash("You can only review your own completed bookings.", "danger")
        return redirect(url_for("dashboards.customer_dashboard"))

    if booking.status != "completed":
        flash("Reviews are only unlocked after a session is marked completed.", "warning")
        return redirect(url_for("trainers.trainer_detail", trainer_id=booking.trainer_id))

    if booking.review:
        flash("You have already reviewed this booking.", "info")
        return redirect(url_for("trainers.trainer_detail", trainer_id=booking.trainer_id))

    rating = request.form.get("rating", type=int) or 5
    rating = min(5, max(1, rating))
    comment = request.form.get("comment", "").strip()
    if len(comment) < 5:
        flash("Please write a short review (at least 5 characters).", "danger")
        return redirect(url_for("trainers.trainer_detail", trainer_id=booking.trainer_id))

    review = Review(
        booking_id=booking.id,
        customer_id=current_user.id,
        trainer_id=booking.trainer_id,
        rating=rating,
        comment=comment,
    )
    db.session.add(review)
    db.session.flush()
    booking.trainer.recalculate_rating()
    create_notification(
        booking.trainer.user_id,
        "New Trainer Review",
        f"{current_user.full_name} rated your session {rating}/5 stars.",
        category="booking",
        link_url="/trainer/dashboard",
        commit=False,
    )
    db.session.commit()
    flash("Thank you! Your trainer review has been published.", "success")
    return redirect(url_for("trainers.trainer_detail", trainer_id=booking.trainer_id))


# ---------------------------------------------------------------------------
# Trainer Dashboard & Management
# ---------------------------------------------------------------------------
@trainers_bp.route("/trainer/dashboard")
@roles_required("trainer")
def trainer_dashboard():
    tp = current_user.trainer_profile
    if not tp:
        tp = TrainerProfile(user_id=current_user.id)
        db.session.add(tp)
        db.session.commit()

    bookings = Booking.query.filter_by(trainer_id=tp.id).order_by(Booking.session_date.asc(), Booking.start_time.asc()).all()
    slots = (
        TrainerAvailability.query.filter_by(trainer_id=tp.id)
        .order_by(TrainerAvailability.day_of_week, TrainerAvailability.start_time)
        .all()
    )
    reviews = Review.query.filter_by(trainer_id=tp.id).order_by(Review.created_at.desc()).all()
    certs = TrainerCertification.query.filter_by(trainer_id=tp.id).order_by(TrainerCertification.created_at.desc()).all()

    return render_template(
        "dashboards/trainer.html",
        trainer=tp,
        bookings=bookings,
        slots=slots,
        reviews=reviews,
        certs=certs,
        specializations=SPECIALIZATION_CHOICES,
    )


@trainers_bp.route("/trainer/profile/update", methods=["POST"])
@roles_required("trainer")
def update_trainer_profile():
    tp = current_user.trainer_profile
    current_user.full_name = (request.form.get("full_name") or current_user.full_name).strip()
    current_user.phone = (request.form.get("phone") or "").strip()

    tp.bio = (request.form.get("bio") or "").strip()
    tp.qualifications = (request.form.get("qualifications") or "").strip()
    tp.years_experience = request.form.get("years_experience", type=int) or 1
    selected_specs = request.form.getlist("specializations")
    extra_specs = (request.form.get("custom_specializations") or "").strip()
    combined_specs = ", ".join([s for s in selected_specs if s] + ([extra_specs] if extra_specs else []))
    if combined_specs:
        tp.specializations = combined_specs
    tp.city = (request.form.get("city") or tp.city).strip()
    tp.service_area = (request.form.get("service_area") or "").strip()
    tp.training_type = request.form.get("training_type", "both")
    tp.session_price_pkr = max(300, request.form.get("session_price_pkr", type=int) or tp.session_price_pkr)

    avatar_file = request.files.get("avatar")
    if avatar_file and avatar_file.filename:
        try:
            saved = save_uploaded_file(avatar_file, "avatars")
            if saved:
                current_user.avatar_path = saved
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("trainers.trainer_dashboard"))

    db.session.commit()
    flash("Trainer profile updated!", "success")
    return redirect(url_for("trainers.trainer_dashboard"))


@trainers_bp.route("/trainer/certifications/add", methods=["POST"])
@roles_required("trainer")
def add_certification():
    tp = current_user.trainer_profile
    title = (request.form.get("title") or "").strip()
    issuing_org = (request.form.get("issuing_org") or "").strip()
    issue_year = request.form.get("issue_year", type=int)

    if not title or not issuing_org:
        flash("Certification title and issuing organization are required.", "danger")
        return redirect(url_for("trainers.trainer_dashboard"))

    doc_path = None
    doc_file = request.files.get("document")
    if doc_file and doc_file.filename:
        try:
            doc_path = save_uploaded_file(doc_file, "certifications", allow_pdf=True)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("trainers.trainer_dashboard"))

    cert = TrainerCertification(
        trainer_id=tp.id,
        title=title,
        issuing_org=issuing_org,
        issue_year=issue_year,
        document_path=doc_path,
        verified_by_admin=False,
    )
    db.session.add(cert)
    db.session.commit()
    flash("Certification added and queued for admin review.", "success")
    return redirect(url_for("trainers.trainer_dashboard"))


@trainers_bp.route("/trainer/availability/add", methods=["POST"])
@roles_required("trainer")
def add_availability():
    tp = current_user.trainer_profile
    dow = request.form.get("day_of_week", type=int)
    start_time = (request.form.get("start_time") or "").strip()
    end_time = (request.form.get("end_time") or "").strip()

    if dow is None or not (0 <= dow <= 6) or not start_time or not end_time:
        flash("Please choose a valid day, start time, and end time.", "danger")
        return redirect(url_for("trainers.trainer_dashboard"))

    if start_time >= end_time:
        flash("End time must be after start time.", "danger")
        return redirect(url_for("trainers.trainer_dashboard"))

    exists = TrainerAvailability.query.filter_by(
        trainer_id=tp.id, day_of_week=dow, start_time=start_time, is_active=True
    ).first()
    if exists:
        flash("That availability slot already exists.", "warning")
        return redirect(url_for("trainers.trainer_dashboard"))

    db.session.add(
        TrainerAvailability(
            trainer_id=tp.id,
            day_of_week=dow,
            start_time=start_time,
            end_time=end_time,
            is_active=True,
        )
    )
    db.session.commit()
    flash("Availability slot added.", "success")
    return redirect(url_for("trainers.trainer_dashboard"))


@trainers_bp.route("/trainer/availability/<int:slot_id>/delete", methods=["POST"])
@roles_required("trainer")
def delete_availability(slot_id: int):
    tp = current_user.trainer_profile
    slot = TrainerAvailability.query.filter_by(id=slot_id, trainer_id=tp.id).first_or_404()
    db.session.delete(slot)
    db.session.commit()
    flash("Availability slot removed.", "info")
    return redirect(url_for("trainers.trainer_dashboard"))


@trainers_bp.route("/trainer/bookings/<int:booking_id>/status", methods=["POST"])
@roles_required("trainer")
def update_booking_status(booking_id: int):
    tp = current_user.trainer_profile
    booking = Booking.query.filter_by(id=booking_id, trainer_id=tp.id).first_or_404()
    new_status = request.form.get("status", "").strip().lower()
    note = (request.form.get("trainer_note") or "").strip()

    allowed_transitions = {
        "pending": {"accepted", "rejected"},
        "accepted": {"completed", "cancelled"},
    }
    if new_status not in allowed_transitions.get(booking.status, set()):
        flash(f"Cannot transition booking from '{booking.status}' to '{new_status}'.", "danger")
        return redirect(url_for("trainers.trainer_dashboard"))

    booking.status = new_status
    if note:
        booking.trainer_note = note

    msg_map = {
        "accepted": f"Your session {booking.booking_code} with {current_user.full_name} on {booking.session_date} was accepted!",
        "rejected": f"Your booking request {booking.booking_code} was declined by {current_user.full_name}.",
        "completed": f"Session {booking.booking_code} is marked completed. You can now leave a trainer review!",
        "cancelled": f"Session {booking.booking_code} was cancelled by {current_user.full_name}.",
    }
    create_notification(
        booking.customer_id,
        f"Booking {new_status.capitalize()}",
        msg_map[new_status],
        category="booking",
        link_url=f"/trainers/{tp.id}",
        commit=False,
    )
    db.session.commit()
    flash(f"Booking {booking.booking_code} updated to {new_status}.", "success")
    return redirect(url_for("trainers.trainer_dashboard"))
