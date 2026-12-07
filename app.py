import os

from flask import Flask, render_template, request, redirect, session, flash, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

from gamification import update_xp, XP_PER_LESSON

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Works whether the HTML files are in a "templates/" folder or flat at the repo root
_TEMPLATE_DIR = os.path.join(_BASE_DIR, "templates")
if not os.path.isdir(_TEMPLATE_DIR):
    _TEMPLATE_DIR = _BASE_DIR

app = Flask(__name__, template_folder=_TEMPLATE_DIR)

# ---------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")


def _database_uri():
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if url:
        # SQLAlchemy 2.x needs "postgresql://", not "postgres://"
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url
    # Vercel's filesystem is read-only except /tmp (and /tmp is ephemeral).
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/database.db"
    base = os.path.dirname(os.path.abspath(__file__))
    return "sqlite:///" + os.path.join(base, "instance", "database.db")


app.config["SQLALCHEMY_DATABASE_URI"] = _database_uri()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///") and not os.environ.get("VERCEL"):
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance"), exist_ok=True)

db = SQLAlchemy(app)


# ---------------------------------------------------------------
# Models
# ---------------------------------------------------------------
class User(db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    xp = db.Column(db.Integer, default=0)
    level = db.Column(db.Integer, default=1)
    badge = db.Column(db.String(100), default="Beginner")


class Lesson(db.Model):
    __tablename__ = "lesson"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    content = db.Column(db.Text)


class Completion(db.Model):
    """Tracks finished lessons so XP can only be earned once per lesson."""
    __tablename__ = "completion"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lesson.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson"),)


SAMPLE_LESSONS = [
    ("Introduction to Python",
     "Python is a beginner-friendly programming language. Try: print('Hello, PyQuest!')"),
    ("Variables and Data Types",
     "Variables store data values, e.g. name = 'Sai', age = 21. Common types: int, float, str, bool, list, dict."),
    ("Conditional Statements",
     "if, elif and else are used for decision making: if x > 0: print('positive') else: print('not positive')"),
    ("Loops in Python",
     "for and while loops repeat code execution, e.g. for i in range(5): print(i)"),
]


def init_db():
    """Create tables and seed lessons. Runs on import so it also works on Vercel."""
    try:
        with app.app_context():
            db.create_all()
            if Lesson.query.count() == 0:
                for title, content in SAMPLE_LESSONS:
                    db.session.add(Lesson(title=title, content=content))
                db.session.commit()
    except Exception as exc:  # don't crash the whole app at import time
        db.session.rollback()
        app.logger.error("Database initialisation failed: %s", exc)


init_db()


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None


# ---------------------------------------------------------------
# Routes
# ---------------------------------------------------------------
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("All fields are required.")
            return render_template("register.html"), 400

        if User.query.filter_by(email=email).first():
            flash("User already exists with this email.")
            return render_template("register.html"), 400

        db.session.add(User(username=username, email=email,
                            password=generate_password_hash(password)))
        db.session.commit()
        flash("Account created! Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))

        flash("Invalid login credentials.")
        return render_template("login.html"), 401

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        session.clear()
        return redirect(url_for("login"))
    return render_template("dashboard.html", user=user)


@app.route("/lessons")
def lessons():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    done = {c.lesson_id for c in Completion.query.filter_by(user_id=user.id)}
    return render_template("lessons.html",
                           lessons=Lesson.query.order_by(Lesson.id).all(),
                           done=done)


@app.route("/lesson/<int:id>")
def lesson(id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    lesson = db.get_or_404(Lesson, id)
    completed = Completion.query.filter_by(user_id=user.id, lesson_id=id).first() is not None
    return render_template("lesson.html", lesson=lesson, completed=completed, xp=XP_PER_LESSON)


@app.route("/complete/<int:id>", methods=["POST"])
def complete(id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    db.get_or_404(Lesson, id)

    if Completion.query.filter_by(user_id=user.id, lesson_id=id).first():
        flash("You already completed this lesson.")
        return redirect(url_for("lesson", id=id))

    db.session.add(Completion(user_id=user.id, lesson_id=id))
    update_xp(user, XP_PER_LESSON)
    db.session.commit()
    flash(f"+{XP_PER_LESSON} XP earned!")
    return redirect(url_for("dashboard"))


@app.route("/leaderboard")
def leaderboard():
    users = User.query.order_by(User.xp.desc(), User.id).limit(50).all()
    return render_template("leaderboard.html", users=users, me=session.get("user_id"))


@app.route("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
