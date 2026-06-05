from sqlalchemy import CheckConstraint, PrimaryKeyConstraint

from extensions import db
from datetime import datetime

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone_number = db.Column(db.String(11), unique=True, nullable=False)
    first_name = db.Column(db.String(50), nullable=True)
    last_name = db.Column(db.String(50), nullable=True)
    middle_name = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(50), nullable=True)
    birthday = db.Column(db.Date, nullable=True)

class ProfilePicture(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    picture_url = db.Column(db.String(255), nullable=True)

class VerificationCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone_number = db.Column(db.String(11), unique=True, nullable=False)
    code = db.Column(db.String(4), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

class UserSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    device_name = db.Column(db.String(255), nullable=False)
    app_version = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(50), nullable=False)
    session_token = db.Column(db.String(255), unique = True, nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

class NotificationToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_session_id = db.Column(db.Integer, db.ForeignKey('user_session.id'), nullable=False)
    token = db.Column(db.String(255), nullable=False)
    last_update = db.Column(db.DateTime, nullable=False)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    client_id = db.Column(db.String(36), nullable=False, unique=True)
    name = db.Column(db.String(255), nullable=False)
    is_deleted = db.Column(db.Boolean, default=False)
    last_modified = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PaymentMethod(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    client_id = db.Column(db.String(36), nullable=False, unique=True)
    name = db.Column(db.String(255), nullable=False)
    is_deleted = db.Column(db.Boolean, default=False)
    last_modified = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Subscription(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    client_id = db.Column(db.String(36), nullable=False, unique=True)
    name = db.Column(db.String(255), nullable=False)
    icon_source = db.Column(db.String(255), nullable=False)
    background_color = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    interval = db.Column(db.Integer, nullable=False)
    period = db.Column(db.String(50), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    next_payment_date = db.Column(db.Date, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)
    payment_method_id = db.Column(db.Integer, db.ForeignKey('payment_method.id'), nullable=True)
    cancel_url = db.Column(db.String(255), nullable=True)
    is_archive = db.Column(db.Boolean, default=False)
    is_deleted = db.Column(db.Boolean, default=False)
    last_modified = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CategoryTemplate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    templates = db.relationship("Template", backref="category")

class Template(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    icon_source = db.Column(db.String(255), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category_template.id'), nullable=True)
    cancel_url = db.Column(db.String(255), nullable=True)
    plans = db.relationship("TemplatePlans", backref="template")
    is_popular = db.Column(db.Boolean, default=False)

class TemplatePlans(db.Model):
    __tablename__ = "template_plans"
    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey('template.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    interval = db.Column(db.Integer, nullable=False)
    period = db.Column(db.String(50), nullable=False)

class Family(db.Model):
    __tablename__ = "families"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class FamilyInvite(db.Model):
    __tablename__ = "family_invites"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'accepted', 'rejected')"),
    )
    id = db.Column(db.Integer, primary_key=True)
    inviter_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    invitee_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    family_id = db.Column(db.Integer, db.ForeignKey('families.id'), nullable=False)
    status = db.Column(db.String(50), nullable=False)

class FamilyMember(db.Model):
    __tablename__ = "family_members"
    __table_args__ = (
        PrimaryKeyConstraint('user_id', 'family_id'),
        CheckConstraint("role IN ('owner', 'member')")
    )
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    family_id = db.Column(db.Integer, db.ForeignKey('families.id'), nullable=False)
    role = db.Column(db.String(50), nullable=False)
