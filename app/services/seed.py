import csv
import json
import os
import re
from datetime import date, timedelta

from app.extensions import db
from app.models import (
    Booking,
    CustomerProfile,
    FoodPriceConfig,
    Notification,
    Order,
    OrderItem,
    Product,
    ProductCategory,
    ProgressRecord,
    Review,
    TrainerAvailability,
    TrainerCertification,
    TrainerProfile,
    User,
    WorkoutPlan,
    WorkoutSession,
)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def seed_database() -> None:
    """
    Populate initial categories, products, Pakistani food price benchmarks,
    demo users (Customer, Admin, clearly-marked Demo Trainers), sample progress,
    and sample workout plan if the database is empty.
    """
    if User.query.first() is not None:
        return

    # 1. Seed Categories (covering all requested store categories + existing image assets)
    categories_data = [
        ("Gym equipment", "Heavy-duty racks, benches, and home gym machines", "fa-dumbbell"),
        ("Dumbbells", "Hex, neoprene, and adjustable dumbbells for strength", "fa-weight-hanging"),
        ("Resistance bands", "Latex tubes and fabric glute bands for portable training", "fa-ring"),
        ("Yoga mats", "High-density non-slip TPE & natural rubber mats", "fa-spa"),
        ("Fitness accessories", "Smart watches, fitness bands, foam rollers, jump ropes", "fa-stopwatch"),
        ("Gym clothing", "Breathable performance tees, compression wear & lifting gloves", "fa-shirt"),
        ("Nutrition products", "Protein shakers, hydration flasks & meal prep accessories", "fa-bottle-water"),
        ("Workout accessories", "Ab rollers, hand grippers, duffle bags & straps", "fa-bolt"),
    ]
    cat_map = {}
    for name, desc, icon in categories_data:
        cat = ProductCategory(name=name, slug=_slugify(name), description=desc, icon=icon)
        db.session.add(cat)
        cat_map[name.lower()] = cat
    db.session.flush()

    # Map legacy CSV categories cleanly into the platform's 8 marketplace categories
    csv_cat_remap = {
        "smart watches": "fitness accessories",
        "fitness bands": "fitness accessories",
        "foam rollers": "fitness accessories",
        "dumbbells": "dumbbells",
        "resistance bands": "resistance bands",
        "yoga mats": "yoga mats",
        "gym gloves": "gym clothing",
        "running shoes": "gym clothing",
        "protein shakers": "nutrition products",
        "gym accessories": "workout accessories",
    }

    # 2. Seed Products from data/products.csv if available + extra items for Gym equipment / Gym clothing
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    csv_path = os.path.join(base_dir, "data", "products.csv")
    existing_skus = set()

    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                sku = row["id"].strip()
                if sku in existing_skus:
                    continue
                existing_skus.add(sku)
                raw_cat = row["category"].strip().lower()
                mapped_key = csv_cat_remap.get(raw_cat, "workout accessories")
                cat_obj = cat_map[mapped_key]
                prod = Product(
                    sku=sku,
                    category_id=cat_obj.id,
                    name=row["name"].strip(),
                    slug=_slugify(f"{row['name']}-{sku}"),
                    short_description=row["short_description"].strip(),
                    description=f"{row['short_description'].strip()} Ideal for {row['fitness_goal'].strip()} ({row['experience_level'].strip()} level). Key traits: {row.get('features', '').strip()}.",
                    price_pkr=int(float(row["price_pkr"])),
                    stock=18,
                    image_path=row["image"].strip(),
                    fitness_goal=row["fitness_goal"].strip(),
                    experience_level=row["experience_level"].strip(),
                    is_featured=row["featured"].strip().lower() in {"true", "1", "yes"},
                    is_active=True,
                    average_rating=float(row.get("rating") or 4.7),
                    review_count=3,
                )
                db.session.add(prod)

    # Extra products so "Gym equipment" & "Gym clothing" & "Nutrition products" are well stocked
    extra_products = [
        (
            "SF-025",
            "gym equipment",
            "TitanBench Pro Adjustable Weight Bench",
            "7-position incline/decline steel bench rated up to 300kg for home strength setups.",
            26500,
            "images/weight-bench.png",
            "Muscle Building, Strength training",
            "Intermediate",
            True,
        ),
        (
            "SF-026",
            "gym equipment",
            "PullUp Doorway & Wall Steel Bar",
            "Multi-grip heavy gauge pull-up bar with padded foam handles for back and core training.",
            5800,
            "images/pullup-bar.png",
            "Muscle Building, General Fitness",
            "Beginner",
            False,
        ),
        (
            "SF-027",
            "gym clothing",
            "AeroDry Compression Training Tee",
            "Moisture-wicking 4-way stretch athletic shirt engineered for humid gym sessions.",
            2450,
            "images/compression-tee.png",
            "General Fitness, Fat loss",
            "Beginner",
            False,
        ),
        (
            "SF-028",
            "nutrition products",
            "PureElectrolyte Hydration Mix (30 Servings)",
            "Zero-sugar sodium, potassium, and magnesium recovery hydration powder for hot workouts.",
            3100,
            "images/electrolyte-mix.png",
            "Endurance, General Fitness",
            "Beginner",
            False,
        ),
    ]
    for sku, cat_key, name, desc, price, img, goal, level, feat in extra_products:
        if sku not in existing_skus:
            db.session.add(
                Product(
                    sku=sku,
                    category_id=cat_map[cat_key].id,
                    name=name,
                    slug=_slugify(f"{name}-{sku}"),
                    short_description=desc,
                    description=desc,
                    price_pkr=price,
                    stock=14,
                    image_path=img,
                    fitness_goal=goal,
                    experience_level=level,
                    is_featured=feat,
                    is_active=True,
                    average_rating=4.8,
                    review_count=2,
                )
            )

    # 3. Seed Configurable Pakistani Food Prices (reference estimates, editable by Admin)
    pakistani_foods = [
        ("Whole Eggs", "2 eggs", 65, 145, 12.6, 1.1, 10.0),
        ("Chicken Breast (Boneless)", "150g", 185, 248, 46.0, 0.0, 5.4),
        ("Masoor / Moong Daal (Cooked)", "1 bowl (200g)", 75, 220, 14.0, 38.0, 1.2),
        ("Boiled Basmati Rice", "1 cup (180g)", 65, 235, 4.5, 51.0, 0.5),
        ("Whole Wheat Roti (Chakki Atta)", "2 rotis", 50, 240, 8.0, 48.0, 1.6),
        ("Fresh Milk (Full Cream)", "250ml glass", 60, 155, 8.0, 12.0, 8.5),
        ("Plain Dahi (Yogurt)", "1 bowl (180g)", 65, 115, 6.5, 9.0, 5.5),
        ("Rolled Oats (Daliya / Porridge)", "60g", 70, 228, 8.0, 40.0, 4.0),
        ("Seasonal Fruit (Banana / Apple)", "1 serving", 55, 105, 1.3, 27.0, 0.3),
        ("Seasonal Vegetables (Sabzi / Salad)", "1 plate", 60, 95, 3.0, 16.0, 2.0),
        ("Roasted Chana (Black Chickpeas)", "50g", 40, 180, 10.0, 29.0, 2.8),
        ("Peanut Butter (Natural)", "1 tbsp (16g)", 45, 95, 4.0, 3.2, 8.0),
    ]
    for fname, unit, pkr, kcal, prot, carb, fat in pakistani_foods:
        db.session.add(
            FoodPriceConfig(
                food_name=fname,
                unit=unit,
                estimated_price_pkr=pkr,
                calories_per_unit=kcal,
                protein_g=prot,
                carbs_g=carb,
                fats_g=fat,
            )
        )

    # 4. Seed Admin, Customer, and Clearly-Labelled Demo Personal Trainers
    admin = User(
        email="admin@smartfit.pk",
        full_name="SmartFit Admin",
        phone="+92-300-0000001",
        role="admin",
        is_active=True,
    )
    admin.set_password("Admin@123")
    db.session.add(admin)

    customer = User(
        email="ali@smartfit.pk",
        full_name="Ali Raza",
        phone="+92-300-5551234",
        role="customer",
        is_active=True,
    )
    customer.set_password("Customer@123")
    db.session.add(customer)
    db.session.flush()

    db.session.add(
        CustomerProfile(
            user_id=customer.id,
            age=23,
            gender="Male",
            height_cm=176,
            current_weight_kg=69.5,
            target_weight_kg=74.0,
            fitness_goal="Muscle Building",
            experience_level="Intermediate",
            preferred_location="Home & Gym",
            available_equipment="Dumbbells, Resistance Bands, Pull-up Bar",
            daily_budget_pkr=950,
            dietary_preferences="Halal Pakistani High-Protein",
            food_allergies="None",
            ai_memory_consent=True,
            city="Lahore",
            area="Johar Town",
        )
    )

    demo_trainers = [
        {
            "email": "hamza.trainer@smartfit.pk",
            "name": "Hamza Khan (Demo)",
            "phone": "+92-321-4100111",
            "city": "Lahore",
            "area": "DHA Phase 5 & Gulberg",
            "type": "both",
            "price": 3000,
            "exp": 6,
            "specs": "Muscle building, Strength training, Bodybuilding",
            "quals": "BS Sports Sciences, ACE Certified Personal Trainer",
            "bio": "Demonstration trainer profile specializing in lean hypertrophy, compound lifting technique, and realistic Pakistani nutrition.",
            "cert": ("ACE Personal Trainer", "American Council on Exercise", 2021),
        },
        {
            "email": "sana.trainer@smartfit.pk",
            "name": "Sana Tariq (Demo)",
            "phone": "+92-333-8200222",
            "city": "Islamabad",
            "area": "F-7, F-10 & Online",
            "type": "online",
            "price": 2200,
            "exp": 5,
            "specs": "Weight loss, Home workout coaching, Personal fitness",
            "quals": "NASM-CPT, Precision Nutrition Level 1",
            "bio": "Demonstration trainer profile helping busy students and professionals burn fat sustainably from home with minimal gear.",
            "cert": ("NASM Certified Personal Trainer", "National Academy of Sports Medicine", 2022),
        },
        {
            "email": "bilal.trainer@smartfit.pk",
            "name": "Bilal Siddiqui (Demo)",
            "phone": "+92-301-9300333",
            "city": "Karachi",
            "area": "Clifton & Defence Phase 6",
            "type": "physical",
            "price": 3500,
            "exp": 8,
            "specs": "Sports fitness, Strength training, Weight loss",
            "quals": "CSCS Strength & Conditioning Specialist",
            "bio": "Demonstration trainer profile focused on athletic conditioning, sprint mechanics, and injury-free strength progression.",
            "cert": ("CSCS Conditioning Specialist", "NSCA", 2020),
        },
        {
            "email": "usman.pending@smartfit.pk",
            "name": "Usman Farooq (Pending Applicant)",
            "phone": "+92-345-7400444",
            "city": "Rawalpindi",
            "area": "Bahria Town Phase 7",
            "type": "both",
            "price": 1800,
            "exp": 2,
            "specs": "Home workout coaching, Personal fitness",
            "quals": "ISSA Fitness Trainer Candidate",
            "bio": "Newly registered trainer awaiting admin verification.",
            "cert": ("ISSA CPT Certificate", "ISSA", 2025),
            "status": "pending",
        },
    ]

    trainer_profiles = []
    for idx, t in enumerate(demo_trainers):
        u = User(
            email=t["email"],
            full_name=t["name"],
            phone=t["phone"],
            role="trainer",
            is_active=True,
        )
        u.set_password("Trainer@123")
        db.session.add(u)
        db.session.flush()

        status = t.get("status", "approved")
        tp = TrainerProfile(
            user_id=u.id,
            bio=t["bio"],
            qualifications=t["quals"],
            years_experience=t["exp"],
            specializations=t["specs"],
            city=t["city"],
            service_area=t["area"],
            training_type=t["type"],
            session_price_pkr=t["price"],
            verification_status=status,
            is_verified=(status == "approved"),
            is_demo_seed=True,
            average_rating=4.8 if status == "approved" else 0.0,
            total_reviews=1 if status == "approved" else 0,
        )
        db.session.add(tp)
        db.session.flush()
        trainer_profiles.append(tp)

        cert_title, cert_org, cert_yr = t["cert"]
        db.session.add(
            TrainerCertification(
                trainer_id=tp.id,
                title=cert_title,
                issuing_org=cert_org,
                issue_year=cert_yr,
                verified_by_admin=(status == "approved"),
            )
        )

        # Availability slots across the week
        for dow in [0, 1, 2, 3, 4, 5]:
            db.session.add(
                TrainerAvailability(
                    trainer_id=tp.id,
                    day_of_week=dow,
                    start_time="18:00",
                    end_time="19:00",
                    is_active=True,
                )
            )
            if idx % 2 == 0:
                db.session.add(
                    TrainerAvailability(
                        trainer_id=tp.id,
                        day_of_week=dow,
                        start_time="08:00",
                        end_time="09:00",
                        is_active=True,
                    )
                )

    # 5. Seed Sample Progress Records for Ali Raza so Chart.js dashboard has immediate history
    today = date.today()
    sample_weights = [
        (today - timedelta(days=28), 67.8, True, 45, 7200, "Started lean bulk phase"),
        (today - timedelta(days=21), 68.3, True, 50, 8100, "Increased protein intake with eggs & chicken"),
        (today - timedelta(days=14), 68.7, True, 45, 7900, "Hit PR on dumbbell bench press"),
        (today - timedelta(days=7), 69.1, True, 55, 8600, "Consistent 4 workouts completed"),
        (today, 69.5, True, 50, 9100, "Steady progressive overload"),
    ]
    for rec_date, wt, done, mins, steps, note in sample_weights:
        bmi = round(wt / ((1.76) ** 2), 1)
        db.session.add(
            ProgressRecord(
                user_id=customer.id,
                recorded_date=rec_date,
                weight_kg=wt,
                height_cm=176,
                bmi=bmi,
                waist_cm=79.5,
                workout_completed=done,
                active_minutes=mins,
                steps=steps,
                goal_note=note,
            )
        )

    # 6. Seed Sample Workout Plan with Today's Session & Reschedulable Days
    plan = WorkoutPlan(
        user_id=customer.id,
        title="4-Day Lean Hypertrophy Split",
        fitness_goal="Muscle Building",
        experience_level="Intermediate",
        location="Home & Gym",
        equipment="Dumbbells, Resistance Bands, Pull-up Bar",
        days_per_week=4,
        daily_duration_min=50,
        ai_source="seed",
        summary="Balanced upper/lower hypertrophy routine with built-in recovery days.",
        is_active=True,
    )
    db.session.add(plan)
    db.session.flush()

    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    templates = [
        (1, "Upper Body Push (Chest, Shoulders, Triceps)", False, [
            {"name": "Dumbbell Bench Press", "sets": 4, "reps": "8-12", "rest": "90s", "instructions": "Lower dumbbells under control to chest level, press explosively."},
            {"name": "Overhead Dumbbell Press", "sets": 3, "reps": "10-12", "rest": "75s", "instructions": "Brace core tightly and avoid arching your lower back."},
            {"name": "Push-Ups (Weighted/Tempo)", "sets": 3, "reps": "12-15", "rest": "60s", "instructions": "2-second descent on each rep."},
        ]),
        (2, "Lower Body & Core Strength", False, [
            {"name": "Goblet Squats", "sets": 4, "reps": "10-12", "rest": "90s", "instructions": "Keep chest upright and push knees outward."},
            {"name": "Romanian Deadlifts (Dumbbells)", "sets": 3, "reps": "10-12", "rest": "90s", "instructions": "Hinge at hips with slight knee bend until hamstring stretch."},
            {"name": "Plank Hold", "sets": 3, "reps": "45-60s", "rest": "45s", "instructions": "Maintain a straight line from shoulders to heels."},
        ]),
        (3, "Active Recovery & Mobility", True, []),
        (4, "Upper Body Pull (Back & Biceps)", False, [
            {"name": "Pull-Ups / Assisted Pull-Ups", "sets": 4, "reps": "6-10", "rest": "90s", "instructions": "Pull chest toward the bar and squeeze shoulder blades."},
            {"name": "Single-Arm Dumbbell Row", "sets": 3, "reps": "10-12", "rest": "75s", "instructions": "Pull elbow toward hip rather than straight up."},
            {"name": "Dumbbell Hammer Curls", "sets": 3, "reps": "12", "rest": "60s", "instructions": "Keep elbows tucked at sides without swinging."},
        ]),
        (5, "Full Body Conditioning & Arms", False, [
            {"name": "Dumbbell Lunges", "sets": 3, "reps": "10/leg", "rest": "75s", "instructions": "Take controlled strides keeping front knee aligned."},
            {"name": "Resistance Band Face Pulls", "sets": 3, "reps": "15", "rest": "45s", "instructions": "Pull toward forehead level with external rotation."},
            {"name": "Jump Rope / Brisk Intervals", "sets": 4, "reps": "2 min", "rest": "45s", "instructions": "Stay light on balls of feet."},
        ]),
        (6, "Rest & Stretching", True, []),
        (7, "Rest Day", True, []),
    ]
    start_of_week = today - timedelta(days=today.weekday())
    for day_num, focus, is_rest, ex_list in templates:
        s_date = start_of_week + timedelta(days=day_num - 1)
        status = "completed" if (not is_rest and s_date < today) else "scheduled"
        db.session.add(
            WorkoutSession(
                plan_id=plan.id,
                user_id=customer.id,
                day_number=day_num,
                day_name=day_names[day_num - 1],
                focus_area=focus,
                is_rest_day=is_rest,
                duration_min=0 if is_rest else 50,
                exercises_json=json.dumps(ex_list),
                status=status,
                scheduled_date=s_date,
            )
        )

    # 7. Seed One Completed Booking + Review + One Sample Order for realistic marketplace/admin data
    completed_booking = Booking(
        booking_code="BK-DEMO001",
        customer_id=customer.id,
        trainer_id=trainer_profiles[0].id,
        training_type="online",
        session_date=today - timedelta(days=3),
        start_time="18:00",
        end_time="19:00",
        goals_note="Form check on dumbbell compound lifts.",
        price_pkr=trainer_profiles[0].session_price_pkr,
        status="completed",
        trainer_note="Great form progress! Focus on controlled eccentric tempo.",
    )
    db.session.add(completed_booking)
    db.session.flush()

    db.session.add(
        Review(
            booking_id=completed_booking.id,
            customer_id=customer.id,
            trainer_id=trainer_profiles[0].id,
            rating=5,
            comment="Very practical coaching and easy-to-follow cues for home dumbbells.",
        )
    )

    first_product = Product.query.first()
    if first_product:
        sample_order = Order(
            order_number="ORD-DEMO101",
            user_id=customer.id,
            shipping_name=customer.full_name,
            shipping_phone=customer.phone or "+92-300-5551234",
            shipping_city="Lahore",
            shipping_address="Block G, Johar Town, Lahore",
            payment_method="cod",
            payment_status="unpaid_cod",
            status="confirmed",
            subtotal_pkr=first_product.price_pkr,
            shipping_pkr=0 if first_product.price_pkr >= 10000 else 350,
            total_pkr=first_product.price_pkr + (0 if first_product.price_pkr >= 10000 else 350),
        )
        db.session.add(sample_order)
        db.session.flush()
        db.session.add(
            OrderItem(
                order_id=sample_order.id,
                product_id=first_product.id,
                product_name=first_product.name,
                unit_price_pkr=first_product.price_pkr,
                quantity=1,
                line_total_pkr=first_product.price_pkr,
            )
        )

    db.session.add(
        Notification(
            user_id=customer.id,
            title="Welcome to SmartFit AI",
            message="Your profile, starter workout plan, and progress tracker are ready. Explore AI tools or book a trainer!",
            category="system",
            link_url="/dashboard",
        )
    )
    db.session.add(
        Notification(
            user_id=admin.id,
            title="Trainer Verification Pending",
            message="1 trainer application (Usman Farooq) is waiting for verification review.",
            category="system",
            link_url="/admin",
        )
    )

    db.session.commit()
