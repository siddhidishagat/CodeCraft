from datetime import datetime
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # client/developer
    bio = db.Column(db.Text, default="")
    skills = db.Column(db.String(500), default="")
    experience = db.Column(db.String(30), default="Newcomer")
    hourly_rate = db.Column(db.Float, default=0)
    portfolio = db.Column(db.String(500), default="")
    achievements = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    developer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    title = db.Column(db.String(180), nullable=False)
    project_type = db.Column(db.String(80), nullable=False)
    original_request = db.Column(db.Text, nullable=False)
    translated_request = db.Column(db.Text, default="")
    analysis_json = db.Column(db.Text, default="{}")
    brief_text = db.Column(db.Text, default="")
    completeness = db.Column(db.Integer, default=0)
    budget = db.Column(db.String(100), default="")
    deadline = db.Column(db.String(100), default="")
    status = db.Column(db.String(40), default="Open")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    client = db.relationship("User", foreign_keys=[client_id], backref="client_projects")
    developer = db.relationship("User", foreign_keys=[developer_id], backref="developer_projects")

class Proposal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    developer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    cost = db.Column(db.Float, nullable=False)
    timeline = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project", backref="proposals")
    developer = db.relationship("User")

class Milestone(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Pending")
    due_date = db.Column(db.String(30), default="")
    project = db.relationship("Project", backref="milestones")

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sender = db.relationship("User")
    project = db.relationship("Project", backref="messages")

class ScopeChange(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    requested_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project", backref="scope_changes")

class TransactionProof(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    filename = db.Column(db.String(255), nullable=True, default="")
    status = db.Column(db.String(30), default="Unverified")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project", backref="transaction_proofs")


class CrossQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    question_index = db.Column(db.Integer, nullable=False, default=0)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project", backref="cross_questions")
