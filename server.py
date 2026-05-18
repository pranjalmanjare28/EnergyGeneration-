from flask import Flask, render_template, request, redirect, session, jsonify, send_file
import mysql.connector
import pandas as pd

app = Flask(__name__)
app.secret_key = "secure_local_key"

# ================= DATABASE =================
DB = {
    "host": "localhost",
    "user": "root",
    "password": "root",
    "database": "iot_steps"
}

def get_db():
    return mysql.connector.connect(**DB)

def is_admin():
    return session.get("role") == "admin"

# ================= AUTH =================
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        cur.execute(
            "SELECT username, role FROM users WHERE username=%s AND password=%s",
            (request.form["username"], request.form["password"])
        )
        user = cur.fetchone()
        cur.close()
        db.close()

        if user:
            session.clear()
            session["user"] = user[0]
            session["role"] = user[1]
            return redirect("/")

        # ❌ Invalid login → show error on same page
        error = "Invalid username or password"

    return render_template("login.html", error=error)


@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute(
                "INSERT INTO users (username,password,role) VALUES (%s,%s,'user')",
                (request.form["username"], request.form["password"])
            )
            db.commit()
        except:
            return "User already exists"
        cur.close(); db.close()
        return redirect("/login")
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ================= ROUTING =================
@app.route("/")
def home():
    if "user" not in session:
        return redirect("/login")
    if is_admin():
        return redirect("/admin")
    return render_template("dashboard.html")

# ================= ADMIN =================
@app.route("/admin")
def admin():
    if not is_admin():
        return redirect("/login")

    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT id,username,role FROM users")
    users = cur.fetchall()
    cur.execute("SELECT * FROM devices")
    devices = cur.fetchall()
    cur.close(); db.close()

    return render_template("admin.html", users=users, devices=devices)

@app.route("/admin/add-device", methods=["POST"])
def add_device():
    if not is_admin():
        return redirect("/login")

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        INSERT INTO devices (device_id,device_name,location,installed_date)
        VALUES (%s,%s,%s,%s)
    """,(
        request.form["device_id"],
        request.form["device_name"],
        request.form["location"],
        request.form["installed_date"]
    ))
    db.commit()
    cur.close(); db.close()
    return redirect("/admin")

@app.route("/admin/delete-user/<int:user_id>")
def delete_user(user_id):
    if not is_admin():
        return redirect("/login")

    db = get_db()
    cur = db.cursor()
    cur.execute("DELETE FROM users WHERE id=%s AND role!='admin'", (user_id,))
    db.commit()
    cur.close(); db.close()
    return redirect("/admin")

@app.route("/admin/delete-device/<int:id>")
def delete_device(id):
    if not is_admin():
        return redirect("/login")

    db = get_db()
    cur = db.cursor()
    cur.execute("DELETE FROM devices WHERE id=%s",(id,))
    db.commit()
    cur.close(); db.close()
    return redirect("/admin")

# ================= DEVICE RESET =================
@app.route("/admin/reset-device", methods=["POST"])
def reset_device():
    if not is_admin():
        return jsonify({"error":"Unauthorized"}),403

    device_id = request.json.get("device_id")
    password  = request.json.get("password")

    if password != "RESET@123":
        return jsonify({"error":"Invalid password"}),401

    db = get_db()
    cur = db.cursor()
    cur.execute("DELETE FROM steps WHERE device_id=%s",(device_id,))
    db.commit()
    cur.close(); db.close()

    return jsonify({"status":"Device reset successful"})

# ================= DEVICE LIST =================
@app.route("/devices-list")
def devices_list():
    if "user" not in session:
        return jsonify({"error":"unauthorized"}),401

    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT device_id FROM devices")
    devices = [d[0] for d in cur.fetchall()]
    cur.close(); db.close()

    return jsonify(devices)

# ================= LATEST DATA =================
@app.route("/latest")
def latest():
    if "user" not in session:
        return jsonify({"error":"unauthorized"}),401

    device_id = request.args.get("device_id")
    if not device_id:
        return jsonify({"error":"device_id required"}),400

    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT SUM(steps) FROM steps WHERE device_id=%s",(device_id,))
    total_steps = int(cur.fetchone()[0] or 0)

    cur.execute(
        "SELECT time FROM steps WHERE device_id=%s ORDER BY time DESC LIMIT 1",
        (device_id,)
    )
    row = cur.fetchone()
    last_time = str(row[0]) if row else "N/A"

    cur.close(); db.close()

    voltage = round(total_steps * 0.02, 2)
    current = 0.01
    power   = round(voltage * current, 3)

    return jsonify({
        "device_id": device_id,
        "steps": total_steps,
        "voltage": voltage,
        "current": current,
        "power": power,
        "time": last_time
    })

# ================= GRAPH DATA =================
@app.route("/graph-data")
def graph_data():
    if "user" not in session:
        return jsonify({"error":"unauthorized"}),401

    device_id = request.args.get("device_id")
    if not device_id:
        return jsonify({"error":"device_id required"}),400

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT time, steps
        FROM steps
        WHERE device_id=%s
        ORDER BY time DESC
        LIMIT 50
    """,(device_id,))
    rows = cur.fetchall()
    cur.close(); db.close()

    rows.reverse()

    return jsonify({
        "time": [str(r[0]) for r in rows],
        "steps": [r[1] for r in rows]
    })

# ================= EXPORT =================
@app.route("/export/excel")
def export_excel():
    if "user" not in session:
        return redirect("/login")

    device_id = request.args.get("device_id")
    db = get_db()
    df = pd.read_sql(
        "SELECT time,steps FROM steps WHERE device_id=%s",
        db, params=[device_id]
    )
    db.close()

    file = f"steps_{device_id}.xlsx"
    df.to_excel(file,index=False)
    return send_file(file,as_attachment=True)

# ================= ESP32 UPDATE =================
@app.route("/update", methods=["POST"])
def update():
    data = request.get_json(force=True)
    steps = int(data.get("steps",0))
    device_id = data.get("device_id","ESP32")

    db = get_db()
    cur = db.cursor()
    cur.execute(
        "INSERT INTO steps (device_id,steps) VALUES (%s,%s)",
        (device_id,steps)
    )
    db.commit()
    cur.close(); db.close()

    print(f"📥 DATA | Device={device_id} | Steps={steps}")
    return jsonify({"status":"ok"})

# ================= START =================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
