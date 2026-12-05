from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Booking, Notification, Product, TrainerProfile, User

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    featured_trainers = (
        TrainerProfile.query.filter_by(verification_status="approved", is_verified=True)
        .join(TrainerProfile.user)
        .filter(User.is_active.is_(True))
        .order_by(TrainerProfile.average_rating.desc())
        .limit(3)
        .all()
    )
    featured_products = (
        Product.query.filter_by(is_active=True, is_featured=True)
        .order_by(Product.average_rating.desc())
        .limit(4)
        .all()
    )
    if len(featured_products) < 4:
        featured_products = (
            Product.query.filter_by(is_active=True)
            .order_by(Product.average_rating.desc())
            .limit(4)
            .all()
        )

    stats = {
        "users_count": User.query.count(),
        "trainers_count": TrainerProfile.query.filter_by(verification_status="approved").count(),
        "products_count": Product.query.filter_by(is_active=True).count(),
        "bookings_count": Booking.query.count(),
    }

    return render_template(
        "index.html",
        featured_trainers=featured_trainers,
        featured_products=featured_products,
        stats=stats,
    )


@main_bp.route("/notifications")
@login_required
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template("notifications.html", notifications=items)


@main_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notif_id: int):
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first_or_404()
    notif.is_read = True
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"status": "ok"})
    if notif.link_url:
        return redirect(notif.link_url)
    return redirect(url_for("main.notifications"))


@main_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("main.notifications"))
