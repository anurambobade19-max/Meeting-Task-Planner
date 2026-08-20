from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

# -------------------------------------------------------------
# Module 1: Department Management Model
# -------------------------------------------------------------
class Department(db.Model):
    __tablename__ = 'departments'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    hod_name = db.Column(db.String(100), nullable=False)
    
    users = db.relationship('User', backref='department_rel', lazy=True)
    meetings = db.relationship('Meeting', backref='department_rel', lazy=True)
    tasks = db.relationship('Task', backref='department_rel', lazy=True)

# -------------------------------------------------------------
# Module 2: User & Profile Management Model
# -------------------------------------------------------------
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='Employee') # Employee, HOD, Principal
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=True)
    avatar_url = db.Column(db.String(255), default='https://cdn-icons-png.flaticon.com/512/3135/3135715.png')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    organized_meetings = db.relationship('Meeting', backref='organizer', lazy=True)
    assigned_tasks = db.relationship('Task', foreign_keys='Task.assigned_to_id', backref='assignee', lazy=True)
    attendances = db.relationship('Attendance', backref='user', lazy=True)

# -------------------------------------------------------------
# Module 3 & 4: Meeting Scheduling & Rescheduling Models
# -------------------------------------------------------------
class Meeting(db.Model):
    __tablename__ = 'meetings'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    schedule_datetime = db.Column(db.DateTime, nullable=False)
    duration = db.Column(db.String(50), default='1 hour')
    location = db.Column(db.String(200), nullable=False)
    agenda = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default='Upcoming') # Upcoming, Completed, Adjourned, Rescheduled
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    organizer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    moms = db.relationship('MOM', backref='meeting', lazy=True, uselist=False)
    attendances = db.relationship('Attendance', backref='meeting', lazy=True, cascade="all, delete-orphan")

# -------------------------------------------------------------
# Module 5 & 6: Attendance & Minutes of Meeting (MoM)
# -------------------------------------------------------------
class Attendance(db.Model):
    __tablename__ = 'attendances'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    join_time = db.Column(db.String(50), default='--')
    status = db.Column(db.String(20), default='Absent') # Present, Late, Absent

class MOM(db.Model):
    __tablename__ = 'moms'
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey('meetings.id'), nullable=False)
    discussions = db.Column(db.Text, nullable=True)
    decisions = db.Column(db.Text, nullable=True)
    attachment_filename = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(50), default='Pending Approval') # Pending Approval, Approved
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# -------------------------------------------------------------
# Module 7, 8 & 9: Tasks, Task Assignment & Updates
# -------------------------------------------------------------
class Task(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=False)
    priority = db.Column(db.String(20), default='Medium') # High, Medium, Low
    status = db.Column(db.String(20), default='Pending') # Pending, In Progress, Completed
    
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# -------------------------------------------------------------
# Module 10, 11 & 12: Previous Meetings, Analytics & Reports
# -------------------------------------------------------------
class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)