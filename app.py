import os
import sqlite3

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, g
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "change-this-development-secret"
)

os.makedirs("instance", exist_ok=True)
DATABASE = os.path.join("instance", "study_buddy.db")


# DATABASE CONNECTION
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# CREATE DATABASE TABLES
def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            completed INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    db.commit()


# HOME PAGE
@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return render_template("index.html")


# REGISTER
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            flash("Please fill all the fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        db = get_db()

        try:
            db.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            db.commit()
            flash("Registration successful! Please log in.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.")

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# STUDENT DASHBOARD
@app.route("/dashboard")
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    db = get_db()

    tasks = db.execute("""
        SELECT * FROM tasks
        WHERE user_id = ?
        ORDER BY
            CASE WHEN due_date IS NULL OR due_date = '' THEN 1 ELSE 0 END,
            due_date ASC,
            id DESC
    """, (session["user_id"],)).fetchall()

    total = len(tasks)
    completed = sum(task["completed"] for task in tasks)
    pending = total - completed

    return render_template(
        "dashboard.html",
        tasks=tasks,
        total=total,
        completed=completed,
        pending=pending
    )


# ADD NEW TASK
@app.route("/add_task", methods=["POST"])
def add_task():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    title = request.form["title"].strip()
    subject = request.form["subject"].strip()
    description = request.form.get("description", "").strip()
    due_date = request.form.get("due_date", "")

    if not title or not subject:
        flash("Task title and subject are required.")
        return redirect(url_for("dashboard"))

    db = get_db()
    db.execute("""
        INSERT INTO tasks
        (user_id, title, subject, description, due_date)
        VALUES (?, ?, ?, ?, ?)
    """, (session["user_id"], title, subject, description, due_date))

    db.commit()
    flash("Task added successfully!")
    return redirect(url_for("dashboard"))


# EDIT TASK
@app.route("/edit_task/<int:task_id>", methods=["GET", "POST"])
def edit_task(task_id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    db = get_db()
    task = db.execute("""
        SELECT * FROM tasks
        WHERE id = ? AND user_id = ?
    """, (task_id, session["user_id"])).fetchone()

    if task is None:
        flash("Task not found.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        title = request.form["title"].strip()
        subject = request.form["subject"].strip()
        description = request.form.get("description", "").strip()
        due_date = request.form.get("due_date", "")

        if not title or not subject:
            flash("Title and subject are required.")
            return redirect(url_for("edit_task", task_id=task_id))

        db.execute("""
            UPDATE tasks
            SET title = ?, subject = ?, description = ?, due_date = ?
            WHERE id = ? AND user_id = ?
        """, (
            title, subject, description, due_date,
            task_id, session["user_id"]
        ))

        db.commit()
        flash("Task updated successfully!")
        return redirect(url_for("dashboard"))

    return render_template("edit.html", task=task)


# MARK TASK COMPLETE OR PENDING
@app.route("/toggle_task/<int:task_id>", methods=["POST"])
def toggle_task(task_id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    db = get_db()
    db.execute("""
        UPDATE tasks
        SET completed = CASE WHEN completed = 0 THEN 1 ELSE 0 END
        WHERE id = ? AND user_id = ?
    """, (task_id, session["user_id"]))

    db.commit()
    return redirect(url_for("dashboard"))


# DELETE TASK
@app.route("/delete_task/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    db = get_db()
    db.execute("""
        DELETE FROM tasks
        WHERE id = ? AND user_id = ?
    """, (task_id, session["user_id"]))

    db.commit()
    flash("Task deleted.")
    return redirect(url_for("dashboard"))


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    with app.app_context():
        init_db()

    app.run(debug=True)