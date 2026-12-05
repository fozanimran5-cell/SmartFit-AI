from app.extensions import db
from app.models.user import utcnow


class TrainerProfile(db.Model):
    __tablename__ = "trainer_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bio = db.Column(db.Text, nullable=False, default="")
    qualifications = db.Column(db.String(255), nullable=False, default="")
    years_experience = db.Column(db.Integer, nullable=False, default=1)
    specializations = db.Column(db.String(255), nullable=False, default="Personal fitness")
    city = db.Column(db.String(80), nullable=False, default="Lahore", index=True)
    service_area = db.Column(db.String(120), nullable=False, default="")
    training_type = db.Column(db.String(20), nullable=False, default="both", index=True)  # online, physical, both
    session_price_pkr = db.Column(db.Integer, nullable=False, default=2500, index=True)
    verification_status = db.Column(db.String(20), nullable=False, default="pending", index=True)  # pending, approved, rejected
    is_verified = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_demo_seed = db.Column(db.Boolean, nullable=False, default=False)
    average_rating = db.Column(db.Float, nullable=False, default=0.0, index=True)
    total_reviews = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="trainer_profile")
    certifications = db.relationship(
        "TrainerCertification", back_populates="trainer", cascade="all, delete-orphan"
    )
    availability_slots = db.relationship(
        "TrainerAvailability", back_populates="trainer", cascade="all, delete-orphan"
    )
    bookings = db.relationship("Booking", back_populates="trainer", cascade="all, delete-orphan")
    reviews = db.relationship("Review", back_populates="trainer", cascade="all, delete-orphan")

    @property
    def specialization_list(self):
        return [s.strip() for s in (self.specializations or "").split(",") if s.strip()]

    def recalculate_rating(self):
        all_reviews = self.reviews
        if not all_reviews:
            self.average_rating = 0.0
            self.total_reviews = 0
        else:
            self.total_reviews = len(all_reviews)
            self.average_rating = round(sum(r.rating for r in all_reviews) / len(all_reviews), 2)


class TrainerCertification(db.Model):
    __tablename__ = "trainer_certifications"

    id = db.Column(db.Integer, primary_key=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    issuing_org = db.Column(db.String(140), nullable=False)
    issue_year = db.Column(db.Integer, nullable=True)
    document_path = db.Column(db.String(255), nullable=True)
    verified_by_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    trainer = db.relationship("TrainerProfile", back_populates="certifications")


class TrainerAvailability(db.Model):
    __tablename__ = "trainer_availability"

    id = db.Column(db.Integer, primary_key=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Monday ... 6=Sunday
    start_time = db.Column(db.String(10), nullable=False)  # "09:00"
    end_time = db.Column(db.String(10), nullable=False)  # "10:00"
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    trainer = db.relationship("TrainerProfile", back_populates="availability_slots")

    DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    @property
    def day_name(self) -> str:
        if 0 <= self.day_of_week <= 6:
            return self.DAY_NAMES[self.day_of_week]
        return "Day"


class FavoriteTrainer(db.Model):
    __tablename__ = "favorite_trainers"
    __table_args__ = (
        db.UniqueConstraint("customer_id", "trainer_id", name="uq_customer_fav_trainer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    customer = db.relationship("User", foreign_keys=[customer_id])
    trainer = db.relationship("TrainerProfile", foreign_keys=[trainer_id])


class Booking(db.Model):
    __tablename__ = "bookings"
    __table_args__ = (
        db.Index("ix_booking_trainer_date_time", "trainer_id", "session_date", "start_time"),
    )

    id = db.Column(db.Integer, primary_key=True)
    booking_code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    availability_id = db.Column(db.Integer, db.ForeignKey("trainer_availability.id", ondelete="SET NULL"), nullable=True)
    training_type = db.Column(db.String(20), nullable=False)  # online, physical
    session_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    location_address = db.Column(db.String(255), nullable=True)
    goals_note = db.Column(db.Text, nullable=True)
    price_pkr = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)  # pending, accepted, rejected, cancelled, completed
    trainer_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    customer = db.relationship("User", foreign_keys=[customer_id])
    trainer = db.relationship("TrainerProfile", back_populates="bookings")
    review = db.relationship("Review", back_populates="booking", uselist=False, cascade="all, delete-orphan")


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    booking = db.relationship("Booking", back_populates="review")
    customer = db.relationship("User", foreign_keys=[customer_id])
    trainer = db.relationship("TrainerProfile", back_populates="reviews")
