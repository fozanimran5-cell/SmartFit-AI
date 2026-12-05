import secrets
from datetime import timedelta

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.forms.auth_forms import ForgotPasswordForm, LoginForm, ProfileForm, RegisterForm, ResetPasswordForm
from app.models import CustomerProfile, TrainerProfile, User
from app.models.user import utcnow
from app.services.notifications import create_notification, send_email_if_configured
from app.services.uploads import save_uploaded_file

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _redirect_for_role(user: User):
    if user.role == "admin":
        return redirect(url_for("dashboards.admin_dashboard"))
    if user.role == "trainer":
        return redirect(url_for("trainers.trainer_dashboard"))
    return redirect(url_for("dashboards.customer_dashboard"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return _redirect_for_role(current_user)

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists. Please sign in.", "warning")
            return render_template("auth/register.html", form=form)

        role = form.role.data if form.role.data in {"customer", "trainer"} else "customer"
        user = User(
            email=email,
            full_name=form.full_name.data.strip(),
            phone=(form.phone.data or "").strip(),
            role=role,
            is_active=True,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()

        city = form.city.data.strip() or "Lahore"
        if role == "trainer":
            tp = TrainerProfile(
                user_id=user.id,
                city=city,
                service_area="Citywide & Online",
                bio="New personal trainer on SmartFit AI. Complete your profile and upload certifications for admin approval.",
                qualifications="Certified Fitness Trainer",
                specializations="Personal fitness, Home workout coaching",
                verification_status="pending",
                is_verified=False,
                is_demo_seed=False,
            )
            db.session.add(tp)
            # Notify admins of pending trainer registration
            admins = User.query.filter_by(role="admin", is_active=True).all()
            for adm in admins:
                create_notification(
                    adm.id,
                    "New Trainer Registration",
                    f"{user.full_name} registered as a trainer in {city} and awaits verification.",
                    category="system",
                    link_url="/admin",
                    commit=False,
                )
        else:
            db.session.add(CustomerProfile(user_id=user.id, city=city))

        create_notification(
            user.id,
            "Welcome to SmartFit AI",
            "Your account is active. Complete your profile or explore AI tools and the trainer marketplace.",
            category="system",
            link_url="/auth/profile",
            commit=False,
        )
        db.session.commit()

        login_user(user)
        flash(
            "Trainer account created! Please upload your certifications while an admin reviews your verification."
            if role == "trainer"
            else "Welcome to SmartFit AI! Your account has been created.",
            "success",
        )
        return _redirect_for_role(user)

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_for_role(current_user)

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(form.password.data):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", form=form)

        if not user.is_active:
            flash("This account has been suspended by an administrator.", "danger")
            return render_template("auth/login.html", form=form)

        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        flash(f"Welcome back, {user.full_name}!", "success")
        return _redirect_for_role(user)

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    cp = current_user.customer_profile
    form = ProfileForm(obj=current_user)

    if request.method == "GET" and cp:
        form.age.data = cp.age
        form.gender.data = cp.gender or ""
        form.height_cm.data = cp.height_cm
        form.current_weight_kg.data = cp.current_weight_kg
        form.target_weight_kg.data = cp.target_weight_kg
        form.fitness_goal.data = cp.fitness_goal
        form.experience_level.data = cp.experience_level
        form.preferred_location.data = cp.preferred_location
        form.available_equipment.data = cp.available_equipment
        form.daily_budget_pkr.data = cp.daily_budget_pkr
        form.dietary_preferences.data = cp.dietary_preferences
        form.food_allergies.data = cp.food_allergies
        form.city.data = cp.city
        form.area.data = cp.area
        form.bio.data = cp.bio
        form.ai_memory_consent.data = cp.ai_memory_consent

    if form.validate_on_submit():
        current_user.full_name = form.full_name.data.strip()
        current_user.phone = (form.phone.data or "").strip()

        if form.avatar.data:
            try:
                saved = save_uploaded_file(form.avatar.data, "avatars")
                if saved:
                    current_user.avatar_path = saved
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("auth/profile.html", form=form)

        if current_user.role == "customer":
            if not cp:
                cp = CustomerProfile(user_id=current_user.id)
                db.session.add(cp)
            cp.age = form.age.data
            cp.gender = form.gender.data or None
            cp.height_cm = form.height_cm.data
            cp.current_weight_kg = form.current_weight_kg.data
            cp.target_weight_kg = form.target_weight_kg.data
            cp.fitness_goal = form.fitness_goal.data or "General fitness"
            cp.experience_level = form.experience_level.data or "Beginner"
            cp.preferred_location = form.preferred_location.data or "Home"
            cp.available_equipment = (form.available_equipment.data or "Bodyweight Only").strip()
            cp.daily_budget_pkr = form.daily_budget_pkr.data or 800
            cp.dietary_preferences = (form.dietary_preferences.data or "Standard Pakistani").strip()
            cp.food_allergies = (form.food_allergies.data or "None").strip()
            cp.city = (form.city.data or "Lahore").strip()
            cp.area = (form.area.data or "").strip()
            cp.bio = (form.bio.data or "").strip()
            cp.ai_memory_consent = bool(form.ai_memory_consent.data)

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = ForgotPasswordForm()
    dev_reset_url = None
    mail_notice = None

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = secrets.token_urlsafe(24)
            user.reset_token = token
            user.reset_token_expires_at = utcnow() + timedelta(hours=1)
            db.session.commit()

            reset_url = url_for("auth.reset_password", token=token, _external=True)
            sent, detail = send_email_if_configured(
                user.email,
                "SmartFit AI Password Reset",
                f"Reset your SmartFit AI password using this link (valid for 1 hour):\n{reset_url}",
            )
            if sent:
                flash("Password reset instructions have been sent to your email address.", "success")
            else:
                mail_notice = detail
                if current_app.debug or current_app.config.get("ENV") == "development" or not current_app.config.get("MAIL_ENABLED"):
                    # Transparent local preview when SMTP is unconfigured; never pretend email was sent.
                    dev_reset_url = url_for("auth.reset_password", token=token)
                    flash("SMTP email is not configured. Use the local reset preview link below.", "warning")
        else:
            flash("If an account matches that email, reset instructions are generated.", "info")

    return render_template(
        "auth/forgot_password.html",
        form=form,
        dev_reset_url=dev_reset_url,
        mail_notice=mail_notice,
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.reset_token_expires_at or user.reset_token_expires_at < utcnow():
        flash("This password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.reset_token = None
        user.reset_token_expires_at = None
        db.session.commit()
        flash("Your password has been updated. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form)
