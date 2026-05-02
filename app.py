from flask import Flask, render_template, request, redirect, session
import sqlite3

app = Flask(__name__)
app.secret_key = "secret123"

# ---------- DATABASE ----------
def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Students table
    cur.execute('''
    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT,
        password TEXT
    )
    ''')

    # Complaints table (with priority)
    cur.execute('''
    CREATE TABLE IF NOT EXISTS complaints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_email TEXT,
        complaint TEXT,
        category TEXT,
        status TEXT,
        priority TEXT
    )
    ''')

    # 🔥 FIX: Add priority column if missing (prevents error)
    try:
        cur.execute("ALTER TABLE complaints ADD COLUMN priority TEXT DEFAULT 'Medium'")
    except:
        pass  # column already exists

    # Default users
    cur.execute("INSERT OR IGNORE INTO students (id, email, password) VALUES (1, 'student@hostel.com', '1234')")
    cur.execute("INSERT OR IGNORE INTO students (id, email, password) VALUES (2, 'nia@hostel.com', 'nia1234')")

    conn.commit()
    conn.close()

init_db()

# ---------- MACHINE LEARNING MODEL ----------
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

# Load training data
data = pd.read_csv("complaints_dataset.csv")

# Train ML model
model = Pipeline([
    ('vectorizer', TfidfVectorizer()),
    ('classifier', MultinomialNB())
])

model.fit(data['text'], data['category'])

# Predict category
def detect_category(text):
    prediction = model.predict([text])
    return prediction[0]

# ---------- STUDENT LOGIN ----------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        if not email.endswith("@hostel.com"):
            return "Access Denied!"

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE email=? AND password=?", (email, password))
        user = cur.fetchone()
        conn.close()

        if user:
            session["user"] = email
            return redirect("/dashboard")
        else:
            return "Invalid Login"

    return render_template("login.html")

# ---------- DASHBOARD ----------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM complaints WHERE student_email=?", (session["user"],))
    data = cur.fetchall()
    conn.close()

    return render_template("dashboard.html", data=data)

# ---------- COMPLAINT ----------
@app.route("/complaint", methods=["GET", "POST"])
def complaint():
    if "user" not in session:
        return redirect("/")

    if request.method == "POST":
        text = request.form["complaint"]
        priority = request.form["priority"]

        if not text.strip():
            return "Complaint cannot be empty"

        category = detect_category(text)

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO complaints (student_email, complaint, category, status, priority)
        VALUES (?, ?, ?, ?, ?)
        """, (session["user"], text, category, "Pending", priority))
        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("complaint.html")

# ---------- ADMIN LOGIN ----------
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form["password"] == "admin123":
            session["admin"] = True
            return redirect("/admin_dashboard")
        else:
            return "Wrong Password"

    return render_template("admin_login.html")

# ---------- ADMIN DASHBOARD ----------
@app.route("/admin_dashboard")
def admin_dashboard():
    if "admin" not in session:
        return redirect("/admin_login")

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # 🔥 SORT BY PRIORITY
    cur.execute("""
    SELECT * FROM complaints
    ORDER BY 
        CASE priority
            WHEN 'High' THEN 1
            WHEN 'Medium' THEN 2
            WHEN 'Low' THEN 3
        END
    """)

    data = cur.fetchall()
    conn.close()

    return render_template("admin.html", data=data)

# ---------- UPDATE STATUS ----------
@app.route("/update/<int:id>")
def update_status(id):
    if "admin" not in session:
        return redirect("/admin_login")

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("UPDATE complaints SET status='Solved' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/admin_dashboard")

# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/admin_logout")
def admin_logout():
    session.clear()
    return redirect("/admin_login")

# ---------- RUN ----------
import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)