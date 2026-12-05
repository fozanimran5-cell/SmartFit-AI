import json
from app.extensions import db
from app.models.user import utcnow


class WorkoutPlan(db.Model):
    __tablename__ = "workout_plans"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    fitness_goal = db.Column(db.String(60), nullable=False)
    experience_level = db.Column(db.String(30), nullable=False)
    location = db.Column(db.String(40), nullable=False)
    equipment = db.Column(db.String(255), nullable=False)
    days_per_week = db.Column(db.Integer, nullable=False, default=4)
    daily_duration_min = db.Column(db.Integer, nullable=False, default=45)
    ai_source = db.Column(db.String(40), nullable=False, default="fallback")
    summary = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="workout_plans")
    sessions = db.relationship(
        "WorkoutSession",
        back_populates="plan",
        order_by="WorkoutSession.day_number",
        cascade="all, delete-orphan",
    )


class WorkoutSession(db.Model):
    __tablename__ = "workout_sessions"

    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("workout_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number = db.Column(db.Integer, nullable=False)  # 1..7
    day_name = db.Column(db.String(20), nullable=False)
    focus_area = db.Column(db.String(120), nullable=False)
    is_rest_day = db.Column(db.Boolean, nullable=False, default=False)
    duration_min = db.Column(db.Integer, nullable=False, default=45)
    exercises_json = db.Column(db.Text, nullable=False, default="[]")
    status = db.Column(db.String(20), nullable=False, default="scheduled", index=True)  # scheduled, completed, missed, rescheduled
    scheduled_date = db.Column(db.Date, nullable=True, index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    plan = db.relationship("WorkoutPlan", back_populates="sessions")

    @property
    def exercises(self):
        try:
            data = json.loads(self.exercises_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []

    @exercises.setter
    def exercises(self, value):
        self.exercises_json = json.dumps(value or [])


class MealPlan(db.Model):
    __tablename__ = "meal_plans"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    fitness_goal = db.Column(db.String(60), nullable=False)
    daily_budget_pkr = db.Column(db.Integer, nullable=False)
    dietary_preferences = db.Column(db.String(120), nullable=False, default="Standard Pakistani")
    food_allergies = db.Column(db.String(200), nullable=False, default="None")
    meals_per_day = db.Column(db.Integer, nullable=False, default=4)
    estimated_daily_cost_pkr = db.Column(db.Integer, nullable=False, default=0)
    estimated_calories = db.Column(db.Integer, nullable=False, default=0)
    protein_g = db.Column(db.Integer, nullable=False, default=0)
    carbs_g = db.Column(db.Integer, nullable=False, default=0)
    fats_g = db.Column(db.Integer, nullable=False, default=0)
    plan_json = db.Column(db.Text, nullable=False, default="{}")
    ai_source = db.Column(db.String(40), nullable=False, default="fallback")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="meal_plans")

    @property
    def plan_data(self):
        try:
            data = json.loads(self.plan_json or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}


class FoodPriceConfig(db.Model):
    __tablename__ = "food_price_configs"

    id = db.Column(db.Integer, primary_key=True)
    food_name = db.Column(db.String(100), unique=True, nullable=False)
    unit = db.Column(db.String(40), nullable=False)
    estimated_price_pkr = db.Column(db.Integer, nullable=False)
    calories_per_unit = db.Column(db.Integer, nullable=False)
    protein_g = db.Column(db.Float, nullable=False)
    carbs_g = db.Column(db.Float, nullable=False)
    fats_g = db.Column(db.Float, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class ProgressRecord(db.Model):
    __tablename__ = "progress_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_date = db.Column(db.Date, nullable=False, index=True)
    weight_kg = db.Column(db.Float, nullable=False)
    height_cm = db.Column(db.Float, nullable=True)
    bmi = db.Column(db.Float, nullable=True)
    waist_cm = db.Column(db.Float, nullable=True)
    chest_cm = db.Column(db.Float, nullable=True)
    arms_cm = db.Column(db.Float, nullable=True)
    workout_completed = db.Column(db.Boolean, nullable=False, default=True)
    active_minutes = db.Column(db.Integer, nullable=False, default=0)
    steps = db.Column(db.Integer, nullable=False, default=0)
    goal_note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="progress_records")


class AIConversation(db.Model):
    __tablename__ = "ai_conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_key = db.Column(db.String(64), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False, default="Fitness Consultation")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="ai_conversations")
    messages = db.relationship(
        "AIConversationMessage",
        back_populates="conversation",
        order_by="AIConversationMessage.id",
        cascade="all, delete-orphan",
    )


class AIConversationMessage(db.Model):
    __tablename__ = "ai_conversation_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender = db.Column(db.String(20), nullable=False)  # user, assistant
    content = db.Column(db.Text, nullable=False)
    ai_provider = db.Column(db.String(40), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    conversation = db.relationship("AIConversation", back_populates="messages")
