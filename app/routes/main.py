from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Booking, Notification, Product, TrainerProfile, User

main_bp = Blueprint("main", __name__)


_VORTEX_CURATION = {
    "SF-001": ("ApexPulse X1", "Track every / beat live.", "band", "#D01C35", "#FFF3F1", 0.50),
    "SF-005": ("IronCore Hex", "Knurled grip, / zero roll.", "full", "#FF5A3C", "#FFF6F0", 0.55),
    "SF-012": ("VelocityVolt", "Carbon snap, / fast miles.", "side", "#E5E5E0", "#141414", 0.45),
    "SF-006": ("TitanFlex 24", "One dial, / full rack.", "band", "#A3967F", "#141414", 0.50),
    "SF-003": ("AeroTrack 5", "Slim band, / all-day pulse.", "full", "#B3122B", "#FFF1F1", 0.50),
    "SF-014": ("ZenGrip Mat", "Dual-layer / floor anchor.", "side", "#7A1020", "#FFEDEF", 0.50),
    "SF-008": ("ProStretch", "Stack load / anywhere.", "band", "#E5E5E0", "#141414", 0.50),
    "SF-018": ("DeepTissue", "Grid foam / fast recovery.", "full", "#A3967F", "#141414", 0.50),
    "SF-025": ("TitanBench", "Seven angles / steel core.", "side", "#FF5A3C", "#FFF6F0", 0.50),
    "SF-004": ("PulseStride", "Swim-proof / HIIT pace.", "band", "#949291", "#111111", 0.50),
    "SF-015": ("StudioPro", "Sweat-lock / rubber grip.", "full", "#D01C35", "#FFF3F1", 0.50),
    "SF-016": ("HydroMix", "Cold steel / silent blend.", "side", "#F2F0EA", "#B3122B", 0.50),
    "SF-019": ("VibroPulse", "High torque / deep relief.", "band", "#C9A27A", "#141414", 0.50),
    "SF-024": ("ApexDuffle", "40L haul, / vented shoe bay.", "full", "#7A1020", "#FFEDEF", 0.50),
}
_FALLBACK_PALETTE = [
    ("band", "#D01C35", "#FFF3F1"),
    ("full", "#FF5A3C", "#FFF6F0"),
    ("side", "#E5E5E0", "#141414"),
    ("band", "#A3967F", "#141414"),
]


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

    vortex_products = (
        Product.query.filter_by(is_active=True)
        .order_by(Product.is_featured.desc(), Product.average_rating.desc(), Product.id.asc())
        .limit(14)
        .all()
    )
    vortex_items = []
    for idx, p in enumerate(vortex_products):
        cur = _VORTEX_CURATION.get(p.sku)
        if cur:
            brand, headline, layout, color, ink, fy = cur
        else:
            layout, color, ink = _FALLBACK_PALETTE[idx % len(_FALLBACK_PALETTE)]
            words = p.name.split()
            brand = " ".join(words[:2]) if len(words) >= 2 else p.name
            headline = f"{p.category.name} / built to last."
            fy = 0.50
        vortex_items.append(
            {
                "id": p.id,
                "sku": p.sku,
                "brand": brand,
                "title": p.name,
                "headline": headline,
                "layout": layout,
                "color": color,
                "ink": ink,
                "fy": fy,
                "category": p.category.name if p.category else "Gear",
                "level": p.experience_level or "All Levels",
                "goal": p.fitness_goal or "General Fitness",
                "price_pkr": int(p.price_pkr or 0),
                "rating": round(float(p.average_rating or 4.8), 1),
                "stock": int(p.stock or 0),
                "desc": p.short_description,
                "image_url": url_for("static", filename=p.image_path),
                "detail_url": url_for("store.product_detail", product_id=p.id),
            }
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
        vortex_items=vortex_items,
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
