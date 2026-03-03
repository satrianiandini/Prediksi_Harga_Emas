import os
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import json

from models import db, User, PredictionHistory
from predictor import predict_next_days, get_last_date, predict_one_step_for_admin
from realtime import get_gold_realtime_idr   


BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)

app.secret_key = "emas123"

app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://postgres:Leni_sutarni13@localhost/prediksi_emas"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

with app.app_context():
    db.create_all()

    admin_email = "admin123@admin.com"
    admin_user = User.query.filter_by(email=admin_email).first()

    if not admin_user:
        new_admin = User(
            username="Admin",
            email=admin_email,
            password=generate_password_hash("admin123"),
            role="admin",
        )
        db.session.add(new_admin)
        db.session.commit()
        print("Admin default ditambahkan.")


def load_gold_csv():
    csv_path = os.path.join(BASE_DIR, "GAU_IDR Historical Data.csv")

    try:
        df = pd.read_csv(csv_path)
    except Exception:
        return [], []

    if "Price" in df.columns and "Close" not in df.columns:
        df.rename(columns={"Price": "Close"}, inplace=True)

    df = df[["Date", "Close"]].copy()

    df["Close"] = (
        df["Close"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.replace(".", "", regex=False)
    )
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    df = df.dropna(subset=["Date", "Close"])
    df = df.sort_values("Date").tail(20)

    dates = df["Date"].dt.strftime("%d-%m-%Y").tolist()
    values = df["Close"].tolist()

    return dates, values


@app.route("/")
def index():
    return render_template("index.html", logged_in=("user_id" in session))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        confirm = request.form["confirm"]

        if password != confirm:
            flash("Password tidak sama!")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Email sudah terdaftar!")
            return redirect(url_for("login"))

        hashed_pw = generate_password_hash(password)
        new_user = User(username=username, email=email, password=hashed_pw)

        db.session.add(new_user)
        db.session.commit()

        flash("Registrasi berhasil!")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.user_id
            session["username"] = user.username
            session["role"] = user.role

            if user.role == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))

        flash("Email atau password salah!")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah logout.")
    return redirect(url_for("index"))

@app.route("/admin/dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect(url_for("dashboard"))

    total_users = User.query.filter(User.role != "admin").count()

    total_preds = (
        PredictionHistory.query
        .join(User)
        .filter(User.role == "user")
        .count()
    )

    gold_dates, gold_values = load_gold_csv()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_preds=total_preds,
        gold_dates=gold_dates,
        gold_values=gold_values,
    )

@app.route("/api/gold/realtime")
def gold_realtime_api():
    data = get_gold_realtime_idr()
    if data is None:
        return {"error": "Data not available"}, 500
    return data


@app.route("/grafik_prediksi")
def grafik_prediksi():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    dates, actual, predicted, mse, mae, mape = predict_one_step_for_admin()

    return render_template(
        "grafik_prediksi.html",
        dates=list(dates),
        actual=list(actual),
        predicted=list(predicted),
        mse=f"{mse:,.2f}",
        mae=f"{mae:,.2f}",
        mape=f"{mape:.2f}",
    )

@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    last_date = get_last_date()

    history_db = (
        PredictionHistory.query
        .filter_by(user_id=session["user_id"])
        .order_by(PredictionHistory.id.desc())
        .all()
    )

    history = []
    for h in history_db:
        parsed = json.loads(h.result)
        history.append({
            "id": h.id,
            "date_predicted": h.date_predicted,
            "days": h.days,
            "pred_dates": parsed.get("dates", []),
            "pred_values": parsed.get("values", []),
        })

    if request.method == "POST":
        days = int(request.form["days"])

        preds, pred_dates = predict_next_days(days)

        preds_clean = [float(x) for x in preds]

        new_hist = PredictionHistory(
            user_id=session["user_id"],
            days=days,
            result=json.dumps({
                "dates": pred_dates,
                "values": preds_clean,
            }),
        )

        db.session.add(new_hist)
        db.session.commit()

        session["predicted"] = preds_clean
        session["predicted_dates"] = pred_dates

        return redirect(url_for("dashboard"))

    return render_template(
        "dashboard.html",
        last_date=last_date,
        predicted=session.get("predicted"),
        predicted_dates=session.get("predicted_dates"),
        history=history,
    )

@app.route("/delete_history/<int:history_id>")
def delete_history(history_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    record = PredictionHistory.query.get(history_id)

    if record and record.user_id == session["user_id"]:
        db.session.delete(record)
        db.session.commit()

    return redirect(url_for("dashboard"))


@app.route("/kelola_pengguna")
def kelola_pengguna():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    users = User.query.filter(User.role != "admin").all()

    pengguna_list = []
    for u in users:
        total_preds = PredictionHistory.query.filter_by(user_id=u.user_id).count()
        pengguna_list.append({
            "name": u.username,
            "email": u.email,
            "date_reg": u.date_registered.strftime("%d-%m-%Y") if getattr(u, "date_registered", None) else "-",
            "jumlah": total_preds,
            "id": u.user_id,
        })

    return render_template("kelola_pengguna.html", users=pengguna_list)


@app.route("/hapus_pengguna/<int:user_id>")
def hapus_pengguna(user_id):
    if session.get("role") != "admin":
        return redirect(url_for("dashboard"))

    user = User.query.get(user_id)

    if not user:
        return redirect(url_for("kelola_pengguna"))

    if user.role == "admin":
        flash("Admin tidak boleh dihapus!")
        return redirect(url_for("kelola_pengguna"))

    PredictionHistory.query.filter_by(user_id=user_id).delete()
    db.session.delete(user)
    db.session.commit()

    flash("Pengguna berhasil dihapus!")
    return redirect(url_for("kelola_pengguna"))


if __name__ == "__main__":
    app.run(debug=True)
