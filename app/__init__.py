import os
from flask import Flask, render_template
from flask_login import current_user

from config import Config
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_class=Config, seed_on_startup: bool = True) -> Flask:
    instance_dir = "/tmp/smartfit_instance" if os.environ.get("VERCEL") else None
    app = (
        Flask(__name__, instance_path=instance_dir, instance_relative_config=False)
        if instance_dir
        else Flask(__name__, instance_relative_config=True)
    )
    app.config.from_object(config_class)

    # Ensure instance & upload folders exist (safe on read-only serverless filesystems)
    for folder in (
        app.instance_path,
        *(os.path.join(app.config["UPLOAD_FOLDER"], sub) for sub in ("avatars", "certifications", "products")),
    ):
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    from app.models import CartItem, Notification, User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except Exception:
            return None

    # Register Blueprints
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.ai_routes import ai_bp
    from app.routes.trainers import trainers_bp
    from app.routes.store import store_bp
    from app.routes.dashboards import dashboards_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(trainers_bp)
    app.register_blueprint(store_bp)
    app.register_blueprint(dashboards_bp)

    @app.context_processor
    def inject_global_ui_state():
        unread_count = 0
        cart_count = 0
        if current_user.is_authenticated:
            unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
            cart_count = (
                db.session.query(db.func.coalesce(db.func.sum(CartItem.quantity), 0))
                .filter_by(user_id=current_user.id)
                .scalar()
                or 0
            )
        return {
            "unread_notifications_count": int(unread_count),
            "cart_items_count": int(cart_count),
        }

    @app.template_filter("pkr")
    def format_pkr(value):
        try:
            return f"PKR {int(round(float(value))):,}"
        except Exception:
            return "PKR 0"

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/error.html", code=403, title="Access Denied", message="You do not have permission to access this resource."), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The requested page or resource could not be found."), 404

    @app.errorhandler(413)
    def too_large(_err):
        return render_template("errors/error.html", code=413, title="File Too Large", message="Uploaded file exceeds the 5 MB size limit."), 413

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("errors/error.html", code=500, title="Server Error", message="An unexpected error occurred. Please try again."), 500

    with app.app_context():
        db.create_all()
        if seed_on_startup:
            from app.services.seed import seed_database
            seed_database()

    return app
