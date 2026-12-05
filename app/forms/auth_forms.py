from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import BooleanField, FloatField, IntegerField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional


class RegisterForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=160)])
    phone = StringField("Phone (Optional)", validators=[Optional(), Length(max=32)])
    city = StringField("City", validators=[DataRequired(), Length(min=2, max=80)], default="Lahore")
    role = SelectField(
        "Account Type",
        choices=[
            ("customer", "Customer — Fitness Journey & Store"),
            ("trainer", "Personal Trainer — Coach & Marketplace"),
        ],
        validators=[DataRequired()],
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create SmartFit AI Account")


class LoginForm(FlaskForm):
    email = StringField("Email Address", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class ForgotPasswordForm(FlaskForm):
    email = StringField("Registered Email Address", validators=[DataRequired(), Email()])
    submit = SubmitField("Request Password Reset")


class ResetPasswordForm(FlaskForm):
    password = PasswordField("New Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Update Password")


class ProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    phone = StringField("Phone", validators=[Optional(), Length(max=32)])
    avatar = FileField(
        "Profile Picture (PNG, JPG, WEBP)",
        validators=[Optional(), FileAllowed(["png", "jpg", "jpeg", "webp"], "Images only!")],
    )
    age = IntegerField("Age", validators=[Optional(), NumberRange(min=13, max=100)])
    gender = SelectField(
        "Gender",
        choices=[("", "Prefer not to say"), ("Male", "Male"), ("Female", "Female"), ("Other", "Other")],
        validators=[Optional()],
    )
    height_cm = FloatField("Height (cm)", validators=[Optional(), NumberRange(min=100, max=250)])
    current_weight_kg = FloatField("Current Weight (kg)", validators=[Optional(), NumberRange(min=30, max=300)])
    target_weight_kg = FloatField("Target Weight (kg)", validators=[Optional(), NumberRange(min=30, max=300)])
    fitness_goal = SelectField(
        "Primary Fitness Goal",
        choices=[
            ("Muscle building", "Muscle building"),
            ("Weight gain", "Weight gain"),
            ("Fat loss", "Fat loss"),
            ("Strength training", "Strength training"),
            ("General fitness", "General fitness"),
        ],
        validators=[Optional()],
    )
    experience_level = SelectField(
        "Experience Level",
        choices=[("Beginner", "Beginner"), ("Intermediate", "Intermediate"), ("Advanced", "Advanced")],
        validators=[Optional()],
    )
    preferred_location = SelectField(
        "Preferred Training Location",
        choices=[("Home", "Home"), ("Gym", "Gym"), ("Home & Gym", "Home & Gym"), ("Outdoor", "Outdoor")],
        validators=[Optional()],
    )
    available_equipment = StringField("Available Equipment", validators=[Optional(), Length(max=255)])
    daily_budget_pkr = IntegerField("Daily Food Budget (PKR)", validators=[Optional(), NumberRange(min=200, max=50000)])
    dietary_preferences = StringField("Dietary Preferences", validators=[Optional(), Length(max=120)])
    food_allergies = StringField("Food Allergies", validators=[Optional(), Length(max=200)])
    city = StringField("City", validators=[Optional(), Length(max=80)])
    area = StringField("Area / Neighborhood", validators=[Optional(), Length(max=100)])
    bio = TextAreaField("Short Bio", validators=[Optional(), Length(max=600)])
    ai_memory_consent = BooleanField("Allow SmartFit AI Assistant to remember my fitness profile")
    submit = SubmitField("Save Profile")
