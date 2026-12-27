"""
Flask Web Application for Scenario 27:
Gym Membership Management and Fitness Activity Analysis System

Student: V. Dharshan | Reg No: 732925ITR027 | Class: 25IT3A
Velalar College of Engineering and Technology, Erode - 12
"""

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    redirect,
    url_for,
    flash,
    send_from_directory,
)
import sqlite3
import socket
import os
import re
from datetime import date

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "fitzone-secret-key-2026")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("RENDER", "").lower() == "true"
        or os.environ.get("FORCE_SECURE_COOKIE", "").lower() == "true"
    ),
)

SECURITY_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
    "font-src 'self' https://cdnjs.cloudflare.com https://fonts.gstatic.com data:; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'self'; "
    "base-uri 'self'; "
    "form-action 'self';"
)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", SECURITY_CSP)
    if request.is_secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    if response.content_type.startswith("text/html"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "database", "gym.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")
SEED_PATH = os.path.join(BASE_DIR, "database", "seed_data.sql")
VIZ_DIR = os.path.join(BASE_DIR, "visualizations")


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def ensure_database():
    """Initialize SQLite database from schema & seed scripts if missing or empty."""
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    needs_init = not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0
    if not needs_init:
        try:
            conn = get_db()
            try:
                table = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='members'"
                ).fetchone()
                needs_init = table is None
            finally:
                conn.close()
        except sqlite3.Error:
            needs_init = True

    if needs_init and os.path.exists(SCHEMA_PATH):
        conn = sqlite3.connect(DB_PATH, timeout=15)
        try:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
            if os.path.exists(SEED_PATH):
                with open(SEED_PATH, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())
            conn.commit()
        finally:
            conn.close()


ensure_database()


def get_local_ip():
    """Return this machine's LAN IPv4 address for mobile device testing."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


# -------------------------------------------------------------
# Static Assets & Health Check
# -------------------------------------------------------------
@app.route("/visualizations/<path:filename>")
def serve_visualization(filename):
    return send_from_directory(VIZ_DIR, filename)


@app.route("/health")
def health():
    conn = None
    try:
        conn = get_db()
        conn.execute("SELECT 1").fetchone()
        return jsonify({"status": "ok", "database": "connected"}), 200
    except Exception as exc:
        return jsonify({"status": "error", "detail": str(exc)}), 500
    finally:
        if conn:
            conn.close()


# -------------------------------------------------------------
# 1. Dashboard Route
# -------------------------------------------------------------
@app.route("/")
def dashboard():
    conn = get_db()
    try:
        c = conn.cursor()

        total_members = c.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        total_plans = c.execute("SELECT COUNT(*) FROM membership_plans").fetchone()[0]
        total_trainers = c.execute("SELECT COUNT(*) FROM trainers").fetchone()[0]
        total_revenue = c.execute(
            "SELECT COALESCE(SUM(amount_paid), 0) FROM member_subscriptions"
        ).fetchone()[0]

        expiring_count = c.execute("""
            SELECT COUNT(*) FROM member_subscriptions
            WHERE date(expiry_date) BETWEEN date('now') AND date('now', '+7 days')
        """).fetchone()[0]

        recent_attendance = c.execute("""
            SELECT a.*, m.name AS member_name
            FROM attendance a
            JOIN members m ON a.member_id = m.member_id
            ORDER BY a.attendance_date DESC, a.check_in_time DESC
            LIMIT 6
        """).fetchall()

        trainer_workload = c.execute("SELECT * FROM vw_trainer_workload").fetchall()
    finally:
        conn.close()

    return render_template(
        "index.html",
        total_members=total_members,
        total_plans=total_plans,
        total_trainers=total_trainers,
        total_revenue=total_revenue,
        expiring_count=expiring_count,
        recent_attendance=recent_attendance,
        trainer_workload=trainer_workload,
    )


# -------------------------------------------------------------
# 2. Members Management
# -------------------------------------------------------------
@app.route("/members", methods=["GET", "POST"])
def members():
    conn = get_db()
    try:
        c = conn.cursor()

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            age = request.form.get("age", type=int)
            gender = request.form.get("gender", "Male")
            contact = request.form.get("contact", "").strip()
            raw_email = request.form.get("email", "").strip()
            # Store empty email as NULL so SQLite UNIQUE allows multiple members without email
            email = raw_email if raw_email else None

            if not name or len(name) < 2:
                flash("Member name must be at least 2 characters.", "danger")
            elif age is None or age < 14 or age > 90:
                flash("Member age must be between 14 and 90.", "danger")
            elif gender not in ("Male", "Female", "Other"):
                flash("Please select a valid gender option.", "danger")
            elif not re.fullmatch(r"\d{10}", contact):
                flash("Contact number must be exactly 10 digits.", "danger")
            else:
                try:
                    c.execute("""
                        INSERT INTO members (name, age, gender, contact_number, email, registration_date, status)
                        VALUES (?, ?, ?, ?, ?, date('now'), 'Active')
                    """, (name, age, gender, contact, email))
                    conn.commit()
                    flash(f"Member '{name}' registered successfully!", "success")
                except sqlite3.IntegrityError:
                    flash("Contact number or Email already exists in the database.", "warning")
                except Exception as exc:
                    flash(f"Error registering member: {exc}", "danger")

            return redirect(url_for("members"))

        search_query = request.args.get("search", "").strip()
        if search_query:
            members_list = c.execute("""
                SELECT * FROM members
                WHERE name LIKE ? OR contact_number LIKE ?
                ORDER BY member_id DESC
            """, (f"%{search_query}%", f"%{search_query}%")).fetchall()
        else:
            members_list = c.execute("SELECT * FROM members ORDER BY member_id DESC").fetchall()
    finally:
        conn.close()

    return render_template("members.html", members=members_list, search_query=search_query)


# -------------------------------------------------------------
# 3. Plans & Subscriptions
# -------------------------------------------------------------
@app.route("/plans", methods=["GET", "POST"])
def plans():
    conn = get_db()
    try:
        c = conn.cursor()

        if request.method == "POST":
            action = request.form.get("action")

            if action == "subscribe":
                member_id = request.form.get("member_id", type=int)
                plan_id = request.form.get("plan_id", type=int)

                member = c.execute(
                    "SELECT member_id FROM members WHERE member_id = ?", (member_id,)
                ).fetchone()
                plan = c.execute(
                    "SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)
                ).fetchone()

                if member and plan:
                    c.execute("""
                        INSERT INTO member_subscriptions (member_id, plan_id, start_date, expiry_date, amount_paid, payment_status)
                        VALUES (?, ?, date('now'), date('now', '+' || ? || ' months'), ?, 'Paid')
                    """, (member_id, plan_id, plan["duration_months"], plan["fee"]))
                    conn.commit()
                    flash("Subscription successfully registered!", "success")
                else:
                    flash("Invalid Member or Plan selected.", "danger")

            elif action == "renew":
                sub_id = request.form.get("subscription_id", type=int)
                plan_id = request.form.get("plan_id", type=int)

                sub = c.execute(
                    "SELECT * FROM member_subscriptions WHERE subscription_id = ?", (sub_id,)
                ).fetchone()
                plan = c.execute(
                    "SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)
                ).fetchone()

                if sub and plan:
                    # Extend from current expiry date if still active, otherwise start today
                    today_str = date.today().isoformat()
                    base_date = sub["expiry_date"] if sub["expiry_date"] >= today_str else today_str
                    c.execute("""
                        INSERT INTO member_subscriptions (member_id, plan_id, start_date, expiry_date, amount_paid, payment_status)
                        VALUES (?, ?, ?, date(?, '+' || ? || ' months'), ?, 'Paid')
                    """, (
                        sub["member_id"],
                        plan_id,
                        base_date,
                        base_date,
                        plan["duration_months"],
                        plan["fee"],
                    ))
                    conn.commit()
                    flash("Membership renewed successfully!", "success")
                else:
                    flash("Invalid subscription or renewal plan selected.", "danger")

            return redirect(url_for("plans"))

        plans_list = c.execute("SELECT * FROM membership_plans ORDER BY plan_id ASC").fetchall()
        subs_list = c.execute(
            "SELECT * FROM vw_active_memberships ORDER BY subscription_id DESC"
        ).fetchall()
        members_list = c.execute(
            "SELECT member_id, name FROM members WHERE status = 'Active' ORDER BY name ASC"
        ).fetchall()
    finally:
        conn.close()

    return render_template(
        "plans.html",
        plans=plans_list,
        subscriptions=subs_list,
        members=members_list,
    )


# -------------------------------------------------------------
# 4. Attendance Desk
# -------------------------------------------------------------
@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    conn = get_db()
    try:
        c = conn.cursor()

        if request.method == "POST":
            action = request.form.get("action")

            if action == "checkin":
                member_id = request.form.get("member_id", type=int)
                workout_type = request.form.get("workout_type", "General Workout").strip() or "General Workout"

                member = c.execute(
                    "SELECT member_id FROM members WHERE member_id = ?", (member_id,)
                ).fetchone()

                if not member:
                    flash("Please select a valid member to check in.", "danger")
                else:
                    open_checkin = c.execute("""
                        SELECT attendance_id FROM attendance
                        WHERE member_id = ? AND attendance_date = date('now') AND check_out_time IS NULL
                    """, (member_id,)).fetchone()

                    if open_checkin:
                        flash("This member already has an active check-in today!", "warning")
                    else:
                        c.execute("""
                            INSERT INTO attendance (member_id, attendance_date, check_in_time, workout_type)
                            VALUES (?, date('now'), time('now', 'localtime'), ?)
                        """, (member_id, workout_type))
                        conn.commit()
                        flash("Check-in logged successfully!", "success")

            elif action == "checkout":
                attendance_id = request.form.get("attendance_id", type=int)
                if not attendance_id:
                    flash("Invalid attendance record ID.", "danger")
                else:
                    c.execute("""
                        UPDATE attendance
                        SET check_out_time = time('now', 'localtime')
                        WHERE attendance_id = ? AND check_out_time IS NULL
                    """, (attendance_id,))
                    if c.rowcount == 0:
                        flash("No active check-in found for that record.", "warning")
                    else:
                        conn.commit()
                        flash("Check-out recorded!", "success")

            return redirect(url_for("attendance"))

        attendance_records = c.execute("""
            SELECT a.*, m.name AS member_name
            FROM attendance a
            JOIN members m ON a.member_id = m.member_id
            ORDER BY a.attendance_date DESC, a.check_in_time DESC
            LIMIT 50
        """).fetchall()

        active_members = c.execute(
            "SELECT member_id, name FROM members WHERE status = 'Active' ORDER BY name ASC"
        ).fetchall()
    finally:
        conn.close()

    return render_template("attendance.html", records=attendance_records, members=active_members)


# -------------------------------------------------------------
# 5. Trainers & Assignments
# -------------------------------------------------------------
@app.route("/trainers", methods=["GET", "POST"])
def trainers():
    conn = get_db()
    try:
        c = conn.cursor()

        if request.method == "POST":
            member_id = request.form.get("member_id", type=int)
            trainer_id = request.form.get("trainer_id", type=int)
            goal = request.form.get("fitness_goal", "").strip()

            if not member_id or not trainer_id or len(goal) < 2:
                flash("Please select a member, a trainer, and enter a fitness goal (min 2 chars).", "danger")
            else:
                try:
                    c.execute("""
                        INSERT INTO trainer_assignments (member_id, trainer_id, assigned_date, fitness_goal, status)
                        VALUES (?, ?, date('now'), ?, 'Active')
                    """, (member_id, trainer_id, goal))
                    conn.commit()
                    flash("Trainer assigned to member successfully!", "success")
                except sqlite3.IntegrityError:
                    flash("Invalid member or trainer selected.", "danger")

            return redirect(url_for("trainers"))

        trainers_list = c.execute("SELECT * FROM trainers ORDER BY trainer_id ASC").fetchall()
        assignments = c.execute("""
            SELECT ta.*, m.name AS member_name, t.name AS trainer_name, t.specialization
            FROM trainer_assignments ta
            JOIN members m ON ta.member_id = m.member_id
            JOIN trainers t ON ta.trainer_id = t.trainer_id
            ORDER BY ta.assignment_id DESC
        """).fetchall()

        active_members = c.execute(
            "SELECT member_id, name FROM members WHERE status = 'Active' ORDER BY name ASC"
        ).fetchall()
    finally:
        conn.close()

    return render_template(
        "trainers.html",
        trainers=trainers_list,
        assignments=assignments,
        members=active_members,
    )


# -------------------------------------------------------------
# 6. Analytics & Reports
# -------------------------------------------------------------
@app.route("/analytics")
def analytics():
    conn = get_db()
    try:
        c = conn.cursor()
        revenue_by_plan = c.execute("SELECT * FROM vw_revenue_by_plan").fetchall()
        trainer_workload = c.execute("SELECT * FROM vw_trainer_workload").fetchall()
        expiring_soon = c.execute("SELECT * FROM vw_expiring_soon").fetchall()
    finally:
        conn.close()

    return render_template(
        "analytics.html",
        revenue_by_plan=revenue_by_plan,
        trainer_workload=trainer_workload,
        expiring_soon=expiring_soon,
    )


# -------------------------------------------------------------
# API Route for Chart.js in Dashboard
# -------------------------------------------------------------
@app.route("/api/chart-data")
def chart_data():
    conn = get_db()
    try:
        c = conn.cursor()

        workouts = c.execute(
            "SELECT workout_type, COUNT(*) AS count FROM attendance GROUP BY workout_type ORDER BY workout_type"
        ).fetchall()
        workout_labels = [w["workout_type"] for w in workouts]
        workout_counts = [w["count"] for w in workouts]

        rev_plans = c.execute(
            "SELECT plan_name, total_revenue, total_subscriptions FROM vw_revenue_by_plan ORDER BY plan_id"
        ).fetchall()
        plan_names = [p["plan_name"] for p in rev_plans]
        plan_revenues = [float(p["total_revenue"]) for p in rev_plans]
        plan_subs = [int(p["total_subscriptions"]) for p in rev_plans]
    finally:
        conn.close()

    return jsonify({
        "workout_labels": workout_labels,
        "workout_counts": workout_counts,
        "plan_names": plan_names,
        "plan_revenues": plan_revenues,
        "plan_subs": plan_subs,
    })


# -------------------------------------------------------------
# Error Handlers
# -------------------------------------------------------------
@app.errorhandler(404)
def not_found(error):
    flash("The requested page was not found.", "warning")
    return redirect(url_for("dashboard"))


@app.errorhandler(500)
def internal_error(error):
    return (
        "<div style='font-family:sans-serif;text-align:center;padding:3rem'>"
        "<h2>Something went wrong</h2>"
        "<p>Please return to the dashboard and try again.</p>"
        "<a href='/'>Go to Dashboard</a></div>",
        500,
    )


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    lan_ip = get_local_ip()

    print("=" * 70)
    print("Starting FitZone Gym Management Web Application...")
    print("Scenario 27: Gym Membership Management & Fitness Activity Analysis System")
    print("Student: V. Dharshan | Reg No: 732925ITR027 | Class: 25IT3A")
    print(f"Laptop Access URL : http://127.0.0.1:{port}")
    print(f"Mobile / Wi-Fi URL: http://{lan_ip}:{port}")
    print("=" * 70)
    app.run(host=host, port=port, debug=debug)
