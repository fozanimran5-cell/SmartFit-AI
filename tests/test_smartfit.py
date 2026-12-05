from datetime import date, timedelta
from unittest.mock import patch

import pytest

from config import TestingConfig
from app import create_app
from app.extensions import db
from app.models import (
    AIConversationMessage,
    Booking,
    MealPlan,
    Notification,
    Order,
    Product,
    ProgressRecord,
    TrainerAvailability,
    TrainerProfile,
    User,
    WorkoutPlan,
    WorkoutSession,
)


@pytest.fixture()
def app():
    app = create_app(TestingConfig, seed_on_startup=True)
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, email, password):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def test_landing_page_and_public_routes(client):
    for url in ["/", "/auth/login", "/auth/register", "/ai/assistant", "/trainers", "/store/"]:
        resp = client.get(url)
        assert resp.status_code == 200, f"GET {url} failed with {resp.status_code}"
        assert b"Northline 3D" not in resp.data

    assert client.get("/northline-migration").status_code == 404


def test_every_category_and_product_has_unique_existing_image(app):
    import os

    with app.app_context():
        products = Product.query.all()
        assert len(products) == 28
        seen_paths = set()
        for p in products:
            assert p.image_path, f"Product {p.sku} missing image_path"
            abs_img = os.path.join(app.static_folder, p.image_path)
            assert os.path.isfile(abs_img), f"Missing image file for {p.sku}: {abs_img}"
            seen_paths.add(p.image_path)
        assert len(seen_paths) == 28, f"Expected 28 unique images, got {len(seen_paths)}"


def test_registration_login_and_role_permissions(app, client):
    # Register a new customer
    resp = client.post(
        "/auth/register",
        data={
            "full_name": "Zainab Malik",
            "email": "zainab@example.pk",
            "phone": "+92-300-1112233",
            "city": "Karachi",
            "role": "customer",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Welcome back, Zainab Malik" in resp.data or b"Customer Dashboard" in resp.data

    # Customer cannot access Trainer Dashboard or Admin Panel
    assert client.get("/trainer/dashboard").status_code == 403
    assert client.get("/admin").status_code == 403

    # Logout and login as Admin
    client.get("/auth/logout", follow_redirects=True)
    login_resp = login(client, "admin@smartfit.pk", "Admin@123")
    assert login_resp.status_code == 200
    assert b"SmartFit AI Admin Panel" in login_resp.data


def test_ai_assistant_live_mock_and_fallback(app, client):
    login(client, "ali@smartfit.pk", "Customer@123")

    # 1. Offline fallback when no API key is configured
    resp = client.post(
        "/ai/assistant/chat",
        json={"message": "I am not gaining weight on a low budget."},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["is_fallback"] is True
    assert "Fallback Notice" in data["reply"]

    # 2. Live LLM API path via mocked Gemini HTTP response
    with patch("app.ai.assistant.generate_chat_completion", return_value=("Eat 4 eggs + daal daily.", "gemini:gemini-2.5-flash", None)):
        resp2 = client.post(
            "/ai/assistant/chat",
            json={"message": "What should I eat for breakfast?", "conversation_id": data["conversation_id"]},
        )
        assert resp2.status_code == 200
        d2 = resp2.get_json()
        assert d2["is_fallback"] is False
        assert d2["provider"] == "gemini:gemini-2.5-flash"
        assert "eggs" in d2["reply"].lower()

    with app.app_context():
        assert AIConversationMessage.query.count() >= 4


def test_workout_generation_completion_and_smart_rescheduler(app, client):
    login(client, "ali@smartfit.pk", "Customer@123")

    # Generate new workout plan
    resp = client.post(
        "/ai/workout/generate",
        data={
            "age": "23",
            "height_cm": "176",
            "weight_kg": "70",
            "fitness_goal": "Muscle building",
            "experience_level": "Intermediate",
            "location": "Home",
            "equipment": "Dumbbells",
            "days_per_week": "4",
            "daily_duration_min": "45",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    with app.app_context():
        plan = WorkoutPlan.query.filter_by(is_active=True).first()
        assert plan is not None
        assert len(plan.sessions) == 7
        first_training = next(s for s in plan.sessions if not s.is_rest_day)
        rest_count_before = sum(1 for s in plan.sessions if s.is_rest_day)
        sess_id = first_training.id

    # Preview reschedule and accept
    preview = client.get(f"/ai/workout/reschedule/{sess_id}")
    assert preview.status_code == 200
    assert b"Safe Rest-Day Slot Swap" in preview.data

    accept = client.post(
        f"/ai/workout/reschedule/{sess_id}",
        data={"decision": "accept"},
        follow_redirects=True,
    )
    assert accept.status_code == 200

    with app.app_context():
        plan = WorkoutPlan.query.filter_by(is_active=True).first()
        rest_count_after = sum(1 for s in plan.sessions if s.is_rest_day)
        # Safe swap moves the missed workout onto a remaining rest slot -> preserves >= 1 recovery day
        assert rest_count_after >= 1
        assert rest_count_after == rest_count_before - 1
        missed_sess = db.session.get(WorkoutSession, sess_id)
        assert missed_sess.status == "missed"
        resched_sess = next((s for s in plan.sessions if s.status == "rescheduled"), None)
        assert resched_sess is not None

    # Test completing and editing a workout session
    complete_resp = client.post(f"/ai/workout/session/{resched_sess.id}/complete", follow_redirects=True)
    assert complete_resp.status_code == 200
    edit_resp = client.post(
        f"/ai/workout/session/{resched_sess.id}/edit",
        data={"focus_area": "Updated Upper Push", "duration_min": "50", "notes": "Felt strong"},
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    with app.app_context():
        updated_sess = db.session.get(WorkoutSession, resched_sess.id)
        assert updated_sess.status == "completed"
        assert updated_sess.focus_area == "Updated Upper Push"


def test_pakistani_meal_planner_and_progress_tracking(app, client):
    login(client, "ali@smartfit.pk", "Customer@123")

    meal_resp = client.post(
        "/ai/meal-planner",
        data={
            "fitness_goal": "Weight gain",
            "daily_budget_pkr": "700",
            "dietary_preferences": "Standard Pakistani",
            "food_allergies": "None",
            "meals_per_day": "4",
        },
        follow_redirects=True,
    )
    assert meal_resp.status_code == 200
    assert b"Pakistani" in meal_resp.data

    with app.app_context():
        mp = MealPlan.query.filter_by(is_active=True).first()
        assert mp is not None
        assert mp.estimated_daily_cost_pkr > 0

    prog_resp = client.post(
        "/ai/progress",
        data={
            "recorded_date": date.today().isoformat(),
            "weight_kg": "71.2",
            "height_cm": "176",
            "active_minutes": "55",
            "steps": "9500",
            "workout_completed": "1",
            "goal_note": "Strong week",
        },
        follow_redirects=True,
    )
    assert prog_resp.status_code == 200
    with app.app_context():
        latest = ProgressRecord.query.order_by(ProgressRecord.id.desc()).first()
        assert latest.weight_kg == 71.2
        assert latest.bmi is not None


def test_trainer_registration_verification_booking_conflict_and_review(app, client):
    # 1. Register a new trainer
    client.post(
        "/auth/register",
        data={
            "full_name": "Coach Saad",
            "email": "saad.coach@example.pk",
            "phone": "+92-322-7778899",
            "city": "Lahore",
            "role": "trainer",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
        follow_redirects=True,
    )

    with app.app_context():
        saad = User.query.filter_by(email="saad.coach@example.pk").first()
        tp = saad.trainer_profile
        assert tp.verification_status == "pending"
        tp_id = tp.id

    # Trainer adds Monday 10:00-11:00 slot
    client.post(
        "/trainer/availability/add",
        data={"day_of_week": "0", "start_time": "10:00", "end_time": "11:00"},
        follow_redirects=True,
    )
    client.get("/auth/logout", follow_redirects=True)

    # Unverified trainer should NOT appear in public marketplace
    mkt = client.get("/trainers")
    assert b"Coach Saad" not in mkt.data

    # Admin verifies Coach Saad
    login(client, "admin@smartfit.pk", "Admin@123")
    client.post(f"/admin/trainers/{tp_id}/verify", data={"action": "approve"}, follow_redirects=True)
    client.get("/auth/logout", follow_redirects=True)

    # Now Coach Saad appears in marketplace & matches city filter
    mkt2 = client.get("/trainers?city=Lahore")
    assert b"Coach Saad" in mkt2.data

    # Customer logs in and books Coach Saad on the next Monday
    login(client, "ali@smartfit.pk", "Customer@123")
    with app.app_context():
        slot = TrainerAvailability.query.filter_by(trainer_id=tp_id, day_of_week=0).first()
        slot_id = slot.id

    today = date.today()
    days_until_mon = (0 - today.weekday()) % 7
    if days_until_mon == 0:
        days_until_mon = 7
    next_monday = (today + timedelta(days=days_until_mon)).isoformat()

    book1 = client.post(
        f"/trainers/{tp_id}/book",
        data={
            "training_type": "online",
            "availability_id": str(slot_id),
            "session_date": next_monday,
            "goals_note": "Strength basics",
        },
        follow_redirects=True,
    )
    assert book1.status_code == 200

    # Double-booking same slot & date MUST be rejected
    book2 = client.post(
        f"/trainers/{tp_id}/book",
        data={
            "training_type": "online",
            "availability_id": str(slot_id),
            "session_date": next_monday,
            "goals_note": "Duplicate attempt",
        },
        follow_redirects=True,
    )
    assert b"already booked" in book2.data

    with app.app_context():
        bookings = Booking.query.filter_by(trainer_id=tp_id, session_date=date.fromisoformat(next_monday)).all()
        assert len(bookings) == 1
        booking_id = bookings[0].id

    # Trainer accepts and completes booking
    client.get("/auth/logout", follow_redirects=True)
    login(client, "saad.coach@example.pk", "Password@123")
    client.post(f"/trainer/bookings/{booking_id}/status", data={"status": "accepted"}, follow_redirects=True)
    client.post(f"/trainer/bookings/{booking_id}/status", data={"status": "completed", "trainer_note": "Well done"}, follow_redirects=True)
    client.get("/auth/logout", follow_redirects=True)

    # Customer reviews completed booking
    login(client, "ali@smartfit.pk", "Customer@123")
    rev = client.post(
        f"/bookings/{booking_id}/review",
        data={"rating": "5", "comment": "Excellent guidance and clear cues!"},
        follow_redirects=True,
    )
    assert rev.status_code == 200
    with app.app_context():
        tp_refreshed = db.session.get(TrainerProfile, tp_id)
        assert tp_refreshed.average_rating == 5.0
        assert tp_refreshed.total_reviews == 1


def test_ecommerce_store_cart_checkout_and_admin_order_management(app, client):
    # Admin adds a product
    login(client, "admin@smartfit.pk", "Admin@123")
    with app.app_context():
        first_cat_id = Product.query.first().category_id

    client.post(
        "/admin/products/add",
        data={
            "sku": "SF-TEST-99",
            "name": "Pro Kettlebell 16kg",
            "category_id": str(first_cat_id),
            "price_pkr": "8500",
            "stock": "5",
            "short_description": "Cast iron kettlebell for swings and presses.",
            "fitness_goal": "Strength training",
            "experience_level": "Intermediate",
            "is_featured": "1",
        },
        follow_redirects=True,
    )
    client.get("/auth/logout", follow_redirects=True)

    # Customer searches, adds to wishlist & cart, checks out
    login(client, "ali@smartfit.pk", "Customer@123")
    search_resp = client.get("/store/?search=Kettlebell")
    assert b"Pro Kettlebell 16kg" in search_resp.data

    with app.app_context():
        prod = Product.query.filter_by(sku="SF-TEST-99").first()
        assert prod is not None
        prod_id = prod.id

    client.post(f"/store/wishlist/toggle/{prod_id}", follow_redirects=True)
    client.post(f"/store/cart/add/{prod_id}", data={"quantity": "2"}, follow_redirects=True)

    checkout_resp = client.post(
        "/store/checkout",
        data={
            "shipping_name": "Ali Raza",
            "shipping_phone": "+92-300-5551234",
            "shipping_city": "Lahore",
            "shipping_address": "123 Johar Town Block H",
            "payment_method": "cod",
        },
        follow_redirects=True,
    )
    assert checkout_resp.status_code == 200

    with app.app_context():
        prod_after = db.session.get(Product, prod_id)
        assert prod_after.stock == 3  # 5 - 2
        latest_order = Order.query.order_by(Order.id.desc()).first()
        assert latest_order.total_pkr == 17000  # >= 10000 -> free shipping
        order_id = latest_order.id

    # Admin updates order status -> shipped -> customer receives notification
    client.get("/auth/logout", follow_redirects=True)
    login(client, "admin@smartfit.pk", "Admin@123")
    client.post(f"/admin/orders/{order_id}/status", data={"status": "shipped"}, follow_redirects=True)

    with app.app_context():
        updated_order = db.session.get(Order, order_id)
        assert updated_order.status == "shipped"
        ali = User.query.filter_by(email="ali@smartfit.pk").first()
        notifs = Notification.query.filter_by(user_id=ali.id, category="order").all()
        assert any("SHIPPED" in n.message for n in notifs)


def test_dashboards_trainer_comparison_and_admin_user_suspension(app, client):
    # Customer dashboard
    login(client, "ali@smartfit.pk", "Customer@123")
    assert client.get("/dashboard").status_code == 200
    assert client.get("/notifications").status_code == 200
    assert client.get("/auth/profile").status_code == 200
    client.get("/auth/logout", follow_redirects=True)

    # Trainer dashboard
    login(client, "hamza.trainer@smartfit.pk", "Trainer@123")
    assert client.get("/trainer/dashboard").status_code == 200
    client.get("/auth/logout", follow_redirects=True)

    # Compare trainers & forgot password
    assert client.get("/trainers/compare?ids=1&ids=2").status_code == 200
    assert client.get("/auth/forgot-password").status_code == 200

    # Admin suspends customer and verifies login is blocked
    login(client, "admin@smartfit.pk", "Admin@123")
    with app.app_context():
        ali = User.query.filter_by(email="ali@smartfit.pk").first()
        ali_id = ali.id
    client.post(f"/admin/users/{ali_id}/toggle", follow_redirects=True)
    client.get("/auth/logout", follow_redirects=True)

    blocked = login(client, "ali@smartfit.pk", "Customer@123")
    assert b"suspended" in blocked.data.lower()
