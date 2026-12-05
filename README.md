# SmartFit AI – Your AI Fitness Partner & Personal Trainer Marketplace

A complete full-stack AI fitness ecosystem built with **Python, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, Scikit-learn, Chart.js, and Bootstrap 5**.

SmartFit AI combines:
1. **AI Fitness Assistant** (configurable Gemini / OpenAI API integration with profile memory consent, conversation history, and medical-safety guardrails).
2. **AI Workout Generator & Smart Workout Rescheduler** (personalized weekly splits + recovery-preserving missed-workout rescheduling).
3. **Pakistani Budget Meal Planner** (affordable Pakistani dishes with configurable PKR food price benchmarks and calorie/macro estimates).
4. **AI Fitness Progress Analyzer** (Chart.js weight & activity analytics with AI progress commentary).
5. **Personal Trainer Marketplace** (trainer registration, admin verification, search/filters, side-by-side comparison, AI TF-IDF trainer matching, conflict-free slot booking, and verified post-session reviews).
6. **Fitness E-Commerce Store** (PKR catalog, search/filter/sort, DB cart, wishlist, Cash-on-Delivery / clearly labelled Simulated Card checkout, order tracking, and Admin inventory management).
7. **Separate Role Dashboards** for **Customers**, **Personal Trainers**, and **Admins** plus an in-app **Notification System**.

---

## Project Structure

```text
SmartFit-AI/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── ai/
│   │   ├── llm_client.py
│   │   ├── assistant.py
│   │   ├── workout_engine.py
│   │   ├── meal_planner.py
│   │   └── analytics_and_matching.py
│   ├── forms/
│   │   └── auth_forms.py
│   ├── models/
│   │   ├── user.py
│   │   ├── trainer.py
│   │   ├── fitness.py
│   │   ├── store.py
│   │   └── notification.py
│   ├── routes/
│   │   ├── main.py
│   │   ├── auth.py
│   │   ├── ai_routes.py
│   │   ├── trainers.py
│   │   ├── store.py
│   │   └── dashboards.py
│   ├── services/
│   │   ├── authz.py
│   │   ├── notifications.py
│   │   ├── uploads.py
│   │   └── seed.py
│   ├── static/
│   │   ├── css/smartfit.css
│   │   ├── js/smartfit.js
│   │   ├── images/
│   │   └── uploads/
│   └── templates/
├── data/
│   └── products.csv
├── tests/
│   └── test_smartfit.py
├── config.py
├── requirements.txt
├── run.py
├── .env.example
└── README.md
```

---

## Environment Variables & API Keys

Copy `.env.example` to `.env` inside `SmartFit-AI/` and configure any optional credentials:

```bash
cp .env.example .env
```

- `SECRET_KEY`: Flask session & CSRF signing key.
- `DATABASE_URL`: Defaults to local SQLite (`instance/smartfit_ai.db`). Compatible with MySQL (`mysql+pymysql://user:pass@localhost:3306/smartfit_ai`).
- `AI_PROVIDER`: `gemini` (default) or `openai`.
- `GEMINI_API_KEY` / `OPENAI_API_KEY`: Required for live LLM inference in the AI Assistant, Workout Generator, Meal Planner, and Progress Analyzer. Without a key, SmartFit AI clearly indicates offline fallback mode.
- `MAIL_ENABLED`, `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`: Optional SMTP settings for password-reset emails.
- `WHATSAPP_ENABLED`, `WHATSAPP_API_URL`, `WHATSAPP_API_TOKEN`: Optional WhatsApp webhook settings.

---

## Installation & Setup

### 1. Navigate to the project folder
```powershell
cd "c:\Users\Paradise Computers\OneDrive\Desktop\ai project\SmartFit-AI"
```

### 2. Install dependencies
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Database Initialization & Sample Data
Database tables and realistic Pakistani sample data (demo customer, clearly-labelled demo trainers, pending trainer applicant, admin, 28 fitness products, configurable food prices, starter workout plan, and progress history) are automatically initialized on first run in `instance/smartfit_ai.db`.

### 4. Run the Application
```powershell
.\.venv\Scripts\python.exe run.py
```
Then open:
```text
http://127.0.0.1:5000
```

### Seeded Demo Accounts
- **Customer**: `ali@smartfit.pk` / `Customer@123`
- **Trainer (Demo Seed)**: `hamza.trainer@smartfit.pk` / `Trainer@123`
- **Admin**: `admin@smartfit.pk` / `Admin@123`

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
