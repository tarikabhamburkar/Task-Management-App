
from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import date

app = Flask(__name__)
app.secret_key = "task_manager_development_secret_key"

DATABASE = "tasks.db"


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# =====================================
# CREATE DATABASE TABLES
# =====================================

def create_table():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            status TEXT DEFAULT 'Pending'
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(tasks)"
        ).fetchall()
    ]

    if "user_id" not in columns:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN user_id INTEGER"
        )

    if "priority" not in columns:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'Medium'"
        )

    if "due_date" not in columns:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN due_date TEXT"
        )

    conn.commit()
    conn.close()


# =====================================
# INITIALIZE DATABASE FOR RENDER
# =====================================

# This runs when Gunicorn imports the application.
create_table()


# =====================================
# REGISTER
# =====================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter both username and password.")
            return redirect("/register")

        if len(password) < 6:
            flash("Password must contain at least 6 characters.")
            return redirect("/register")

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        try:

            cursor = conn.execute(
                """
                INSERT INTO users (username, password)
                VALUES (?, ?)
                """,
                (username, hashed_password)
            )

            user_id = cursor.lastrowid

            conn.execute(
                """
                UPDATE tasks
                SET user_id = ?
                WHERE user_id IS NULL
                """,
                (user_id,)
            )

            conn.commit()

            session.clear()
            session["user_id"] = user_id
            session["username"] = username

            return redirect("/")

        except sqlite3.IntegrityError:

            flash("Username already exists. Please choose another.")

        finally:
            conn.close()

    return render_template("register.html")


# =====================================
# LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()

        user = conn.execute(
            """
            SELECT * FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect("/")

        flash("Invalid username or password.")

    return render_template("login.html")


# =====================================
# DASHBOARD, SEARCH, FILTER AND SORT
# =====================================

@app.route("/")
def home():

    if "user_id" not in session:
        return redirect("/login")

    filter_status = request.args.get("status", "All")
    search_query = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "newest")

    if sort_by not in ["newest", "priority", "due_date"]:
        sort_by = "newest"

    conn = get_db_connection()

    sql = """
        SELECT * FROM tasks
        WHERE user_id = ?
    """

    params = [session["user_id"]]

    # Status filter

    if filter_status in ["Pending", "Completed"]:

        sql += " AND status = ?"
        params.append(filter_status)

    else:

        filter_status = "All"

    # Search tasks

    if search_query:

        sql += " AND title LIKE ?"
        params.append(f"%{search_query}%")

    # Sort tasks

    if sort_by == "priority":

        sql += """
            ORDER BY
            CASE priority
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'Low' THEN 3
                ELSE 4
            END,
            id DESC
        """

    elif sort_by == "due_date":

        sql += """
            ORDER BY
            CASE
                WHEN due_date IS NULL OR due_date = '' THEN 1
                ELSE 0
            END,
            due_date ASC,
            id DESC
        """

    else:

        sql += " ORDER BY id DESC"

    tasks = conn.execute(sql, params).fetchall()

    # Dashboard statistics

    all_tasks = conn.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ?
        """,
        (session["user_id"],)
    ).fetchall()

    total_tasks = len(all_tasks)

    completed_tasks = sum(
        1 for task in all_tasks
        if task["status"] == "Completed"
    )

    pending_tasks = total_tasks - completed_tasks

    if total_tasks > 0:

        progress_percentage = round(
            (completed_tasks / total_tasks) * 100
        )

    else:

        progress_percentage = 0

    # =====================================
    # UPCOMING AND OVERDUE TASK CALCULATIONS
    # =====================================

    today = date.today().isoformat()

    upcoming_tasks = conn.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ?
        AND status = 'Pending'
        AND due_date IS NOT NULL
        AND due_date != ''
        AND due_date >= ?
        ORDER BY due_date ASC
        """,
        (session["user_id"], today)
    ).fetchall()

    overdue_tasks = conn.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ?
        AND status = 'Pending'
        AND due_date IS NOT NULL
        AND due_date != ''
        AND due_date < ?
        ORDER BY due_date ASC
        """,
        (session["user_id"], today)
    ).fetchall()

    upcoming_count = len(upcoming_tasks)
    overdue_count = len(overdue_tasks)

    conn.close()

    return render_template(
        "index.html",
        tasks=tasks,
        username=session["username"],
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=pending_tasks,
        filter_status=filter_status,
        progress_percentage=progress_percentage,
        search_query=search_query,
        sort_by=sort_by,
        upcoming_tasks=upcoming_tasks,
        overdue_tasks=overdue_tasks,
        upcoming_count=upcoming_count,
        overdue_count=overdue_count,
        today=today
    )


# =====================================
# ADD TASK
# =====================================

@app.route("/add", methods=["POST"])
def add_task():

    if "user_id" not in session:
        return redirect("/login")

    task_name = request.form.get("task", "").strip()
    priority = request.form.get("priority", "Medium")
    due_date = request.form.get("due_date", "").strip()

    if priority not in ["Low", "Medium", "High"]:
        priority = "Medium"

    if task_name:

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO tasks
            (title, status, user_id, priority, due_date)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                task_name,
                "Pending",
                session["user_id"],
                priority,
                due_date or None
            )
        )

        conn.commit()
        conn.close()

        flash("Task added successfully!")

    else:

        flash("Please enter a task name.")

    return redirect("/")


# =====================================
# EDIT TASK
# =====================================

@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit_task(task_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    task = conn.execute(
        """
        SELECT * FROM tasks
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    ).fetchone()

    if task is None:

        conn.close()
        flash("Task not found.")
        return redirect("/")

    if request.method == "POST":

        new_title = request.form.get("title", "").strip()
        new_priority = request.form.get("priority", "Medium")
        new_due_date = request.form.get("due_date", "").strip()

        if not new_title:

            conn.close()
            flash("Task name cannot be empty.")
            return redirect(f"/edit/{task_id}")

        if new_priority not in ["Low", "Medium", "High"]:
            new_priority = "Medium"

        conn.execute(
            """
            UPDATE tasks
            SET title = ?, priority = ?, due_date = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                new_title,
                new_priority,
                new_due_date or None,
                task_id,
                session["user_id"]
            )
        )

        conn.commit()
        conn.close()

        flash("Task updated successfully!")

        return redirect("/")

    conn.close()

    return render_template(
        "edit_task.html",
        task=task
    )


# =====================================
# UPDATE TASK (BACKWARD COMPATIBILITY)
# =====================================

@app.route("/update/<int:task_id>", methods=["POST"])
def update_task(task_id):

    if "user_id" not in session:
        return redirect("/login")

    new_title = request.form.get("title", "").strip()

    if new_title:

        conn = get_db_connection()

        conn.execute(
            """
            UPDATE tasks
            SET title = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_title, task_id, session["user_id"])
        )

        conn.commit()
        conn.close()

    return redirect("/")


# =====================================
# DELETE TASK
# =====================================

@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    conn.execute(
        """
        DELETE FROM tasks
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Task deleted successfully!")

    return redirect("/")


# =====================================
# COMPLETE TASK
# =====================================

@app.route("/complete/<int:task_id>", methods=["POST"])
def complete_task(task_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    conn.execute(
        """
        UPDATE tasks
        SET status = 'Completed'
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Task completed successfully!")

    return redirect("/")


# =====================================
# LOGOUT
# =====================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":
    app.run(debug=True)
