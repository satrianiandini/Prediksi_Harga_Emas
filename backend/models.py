from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100))
    email = db.Column(db.String(100))
    password = db.Column(db.String(200))
    role = db.Column(db.String(20), default="user")

 
    date_registered = db.Column(db.DateTime, default=datetime.utcnow)

    histories = db.relationship(
        "PredictionHistory",
        backref="owner",
        cascade="all, delete",
        lazy=True
    )


class PredictionHistory(db.Model):
    __tablename__ = "prediction_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    date_predicted = db.Column(db.DateTime, default=datetime.utcnow)
    days = db.Column(db.Integer)


    result = db.Column(db.Text)  
