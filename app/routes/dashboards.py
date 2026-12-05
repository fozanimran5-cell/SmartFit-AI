import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.ai.analytics_and_matching import analyze_user_progress, recommend_products_ai, recommend_trainers_ai
from app.extensions import db
from app.models import (
    Booking,
    FavoriteTrainer,
    FoodPriceConfig,
    MealPlan,
    Order,
    Product,
    ProductCategory,
    ProgressRecord,
    TrainerCertification,
    TrainerProfile,
    User,
    WorkoutPlan,
)
from app.services.authz import roles_required
from app.services.notifications import create_notification
from app.services.uploads import save_uploaded_file

dashboards_bp = Blueprint("dashboards", __name__)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


@dashboards_bp.route("/dashboard")
@login_required
def customer_dashboard():
    if current_user.is_admin:
        return redirect(url_for("dashboards.admin_dashboard"))
    if current_user.is_trainer:
        return redirect(url_for("trainers.trainer_dashboard"))

    profile = current_user.customer_profile
    active_plan = WorkoutPlan.query.filter_by(user_id=current_user.id, is_active=True).first()
    today_session = None
    if active_plan and active_plan.sessions:
        today_dow = date.today().weekday() + 1
        today_session = next((s for s in active_plan.sessions if s.day_number == today_dow), active_plan.sessions[0])

    active_meal_plan = (
        MealPlan.query.filter_by(user_id=current_user.id, is_active=True)
        .order_by(MealPlan.created_at.desc())
        .first()
    )

    records = (
        ProgressRecord.query.filter_by(user_id=current_user.id)
        .order_by(ProgressRecord.recorded_date.asc())
        .all()
    )
    progress_analysis = analyze_user_progress(records, profile, active_plan)

    bookings = (
        Booking.query.filter_by(customer_id=current_user.id)
        .order_by(Booking.session_date.desc(), Booking.created_at.desc())
        .all()
    )
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).limit(6).all()
    saved_trainers = [
        f.trainer for f in FavoriteTrainer.query.filter_by(customer_id=current_user.id).all() if f.trainer
    ]

    # Live AI recommendations tailored to the user's DB profile
    goal = profile.fitness_goal if profile else "General Fitness"
    city = profile.city if profile else "Lahore"
    ai_product_recs = recommend_products_ai(goal, 18000, profile.experience_level if profile else "Beginner", "Any", top_k=3)
    ai_trainer_recs = recommend_trainers_ai(goal, city, 3500, "both", top_k=2)

    return render_template(
        "dashboards/customer.html",
        profile=profile,
        active_plan=active_plan,
        today_session=today_session,
        active_meal_plan=active_meal_plan,
        progress_analysis=progress_analysis,
        chart_labels=[r.recorded_date.strftime("%d %b") for r in records],
        chart_weights=[r.weight_kg for r in records],
        bookings=bookings,
        orders=orders,
        saved_trainers=saved_trainers,
        ai_product_recs=ai_product_recs,
        ai_trainer_recs=ai_trainer_recs,
    )


# ---------------------------------------------------------------------------
# Admin Dashboard
# ---------------------------------------------------------------------------
@dashboards_bp.route("/admin")
@roles_required("admin")
def admin_dashboard():
    users = User.query.order_by(User.created_at.desc()).all()
    trainers = TrainerProfile.query.order_by(TrainerProfile.created_at.desc()).all()
    products = Product.query.order_by(Product.created_at.desc()).all()
    categories = ProductCategory.query.order_by(ProductCategory.name).all()
    bookings = Booking.query.order_by(Booking.created_at.desc()).all()
    orders = Order.query.order_by(Order.created_at.desc()).all()
    foods = FoodPriceConfig.query.order_by(FoodPriceConfig.food_name).all()

    analytics = {
        "total_users": len(users),
        "customers_count": sum(1 for u in users if u.role == "customer"),
        "trainers_count": len(trainers),
        "pending_trainers": sum(1 for t in trainers if t.verification_status == "pending"),
        "total_bookings": len(bookings),
        "total_orders": len(orders),
        "total_products": len(products),
        "gross_order_revenue_pkr": sum(o.total_pkr for o in orders if o.status != "cancelled"),
    }

    return render_template(
        "dashboards/admin.html",
        analytics=analytics,
        users=users,
        trainers=trainers,
        products=products,
        categories=categories,
        bookings=bookings,
        orders=orders,
        foods=foods,
    )


@dashboards_bp.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("admin")
def admin_toggle_user(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot suspend your own admin account.", "warning")
        return redirect(url_for("dashboards.admin_dashboard"))
    user.is_active = not user.is_active
    create_notification(
        user.id,
        "Account Status Updated",
        f"Your account has been {'activated' if user.is_active else 'suspended'} by an administrator.",
        category="system",
        commit=False,
    )
    db.session.commit()
    flash(f"User {user.email} is now {'active' if user.is_active else 'suspended'}.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/trainers/<int:trainer_id>/verify", methods=["POST"])
@roles_required("admin")
def admin_verify_trainer(trainer_id: int):
    tp = TrainerProfile.query.get_or_404(trainer_id)
    action = request.form.get("action", "approve")
    if action == "approve":
        tp.verification_status = "approved"
        tp.is_verified = True
        for cert in tp.certifications:
            cert.verified_by_admin = True
        msg = "Congratulations! Your trainer profile has been approved and verified on the SmartFit AI marketplace."
    else:
        tp.verification_status = "rejected"
        tp.is_verified = False
        msg = "Your trainer verification application was not approved. Please update your qualifications and certifications."

    create_notification(
        tp.user_id,
        f"Trainer Verification: {tp.verification_status.capitalize()}",
        msg,
        category="system",
        link_url="/trainer/dashboard",
        commit=False,
    )
    db.session.commit()
    flash(f"Trainer {tp.user.full_name} marked as {tp.verification_status}.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/products/add", methods=["POST"])
@roles_required("admin")
def admin_add_product():
    name = (request.form.get("name") or "").strip()
    sku = (request.form.get("sku") or "").strip().upper()
    category_id = request.form.get("category_id", type=int)
    price_pkr = request.form.get("price_pkr", type=int) or 1000
    stock = request.form.get("stock", type=int) or 10
    short_desc = (request.form.get("short_description") or "").strip()
    desc = (request.form.get("description") or short_desc).strip()
    goal = (request.form.get("fitness_goal") or "General Fitness").strip()
    level = (request.form.get("experience_level") or "Beginner").strip()
    is_featured = request.form.get("is_featured") == "1"

    if not name or not sku or not category_id:
        flash("Product name, SKU, and category are required.", "danger")
        return redirect(url_for("dashboards.admin_dashboard"))

    if Product.query.filter_by(sku=sku).first():
        flash(f"A product with SKU '{sku}' already exists.", "danger")
        return redirect(url_for("dashboards.admin_dashboard"))

    img_path = "images/dumbbells-hex.png"
    img_file = request.files.get("image_file")
    if img_file and img_file.filename:
        try:
            saved = save_uploaded_file(img_file, "products")
            if saved:
                img_path = saved
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("dashboards.admin_dashboard"))

    prod = Product(
        sku=sku,
        category_id=category_id,
        name=name,
        slug=_slugify(f"{name}-{sku}"),
        short_description=short_desc or name,
        description=desc or name,
        price_pkr=max(50, price_pkr),
        stock=max(0, stock),
        image_path=img_path,
        fitness_goal=goal,
        experience_level=level,
        is_featured=is_featured,
        is_active=True,
    )
    db.session.add(prod)
    db.session.commit()
    flash(f"Added product '{prod.name}' to the store.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/products/<int:product_id>/edit", methods=["POST"])
@roles_required("admin")
def admin_edit_product(product_id: int):
    prod = Product.query.get_or_404(product_id)
    prod.name = (request.form.get("name") or prod.name).strip()
    prod.price_pkr = max(50, request.form.get("price_pkr", type=int) or prod.price_pkr)
    prod.stock = max(0, request.form.get("stock", type=int) if request.form.get("stock") is not None else prod.stock)
    prod.is_featured = request.form.get("is_featured") == "1"
    prod.is_active = request.form.get("is_active") == "1"
    db.session.commit()
    flash(f"Updated product '{prod.name}'.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/products/<int:product_id>/delete", methods=["POST"])
@roles_required("admin")
def admin_delete_product(product_id: int):
    prod = Product.query.get_or_404(product_id)
    name = prod.name
    db.session.delete(prod)
    db.session.commit()
    flash(f"Deleted product '{name}'.", "info")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/categories/add", methods=["POST"])
@roles_required("admin")
def admin_add_category():
    name = (request.form.get("name") or "").strip()
    desc = (request.form.get("description") or "").strip()
    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("dashboards.admin_dashboard"))
    slug = _slugify(name)
    if ProductCategory.query.filter_by(slug=slug).first():
        flash("Category already exists.", "warning")
        return redirect(url_for("dashboards.admin_dashboard"))
    db.session.add(ProductCategory(name=name, slug=slug, description=desc))
    db.session.commit()
    flash(f"Category '{name}' added.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/orders/<int:order_id>/status", methods=["POST"])
@roles_required("admin")
def admin_update_order_status(order_id: int):
    order = Order.query.get_or_404(order_id)
    new_status = request.form.get("status", "").strip().lower()
    if new_status not in {"pending", "confirmed", "processing", "shipped", "delivered", "cancelled"}:
        flash("Invalid order status.", "danger")
        return redirect(url_for("dashboards.admin_dashboard"))

    order.status = new_status
    if new_status == "delivered" and order.payment_method == "cod":
        order.payment_status = "paid_cod"

    create_notification(
        order.user_id,
        f"Order {order.order_number} {new_status.capitalize()}",
        f"Your SmartFit AI order {order.order_number} status is now: {new_status.upper()}.",
        category="order",
        link_url=f"/store/orders/{order.id}",
        commit=False,
    )
    db.session.commit()
    flash(f"Order {order.order_number} updated to {new_status}.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))


@dashboards_bp.route("/admin/foods/<int:food_id>/update", methods=["POST"])
@roles_required("admin")
def admin_update_food_price(food_id: int):
    food = FoodPriceConfig.query.get_or_404(food_id)
    new_price = request.form.get("estimated_price_pkr", type=int)
    if new_price and new_price > 0:
        food.estimated_price_pkr = new_price
        db.session.commit()
        flash(f"Updated estimated price for {food.food_name} to PKR {new_price}.", "success")
    return redirect(url_for("dashboards.admin_dashboard"))
