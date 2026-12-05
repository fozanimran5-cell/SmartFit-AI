from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(32), nullable=True)
    role = db.Column(db.String(20), nullable=False, default="customer", index=True)  # customer, trainer, admin
    avatar_path = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    reset_token = db.Column(db.String(128), nullable=True, index=True)
    reset_token_expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    customer_profile = db.relationship(
        "CustomerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    trainer_profile = db.relationship(
        "TrainerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    workout_plans = db.relationship(
        "WorkoutPlan", back_populates="user", cascade="all, delete-orphan"
    )
    meal_plans = db.relationship(
        "MealPlan", back_populates="user", cascade="all, delete-orphan"
    )
    progress_records = db.relationship(
        "ProgressRecord", back_populates="user", cascade="all, delete-orphan"
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    cart_items = db.relationship(
        "CartItem", back_populates="user", cascade="all, delete-orphan"
    )
    wishlist_items = db.relationship(
        "WishlistItem", back_populates="user", cascade="all, delete-orphan"
    )
    orders = db.relationship("Order", back_populates="user", cascade="all, delete-orphan")
    ai_conversations = db.relationship(
        "AIConversation", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_trainer(self) -> bool:
        return self.role == "trainer"

    @property
    def is_customer(self) -> bool:
        return self.role == "customer"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class CustomerProfile(db.Model):
    __tablename__ = "customer_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    age = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    current_weight_kg = db.Column(db.Float, nullable=True)
    target_weight_kg = db.Column(db.Float, nullable=True)
    fitness_goal = db.Column(db.String(60), nullable=False, default="General Fitness")
    experience_level = db.Column(db.String(30), nullable=False, default="Beginner")
    preferred_location = db.Column(db.String(40), nullable=False, default="Home")
    available_equipment = db.Column(db.String(255), nullable=False, default="Bodyweight Only")
    daily_budget_pkr = db.Column(db.Integer, nullable=False, default=800)
    dietary_preferences = db.Column(db.String(120), nullable=False, default="Standard Pakistani")
    food_allergies = db.Column(db.String(200), nullable=False, default="None")
    ai_memory_consent = db.Column(db.Boolean, nullable=False, default=True)
    city = db.Column(db.String(80), nullable=False, default="Lahore")
    area = db.Column(db.String(100), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="customer_profile")
