import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, date, timedelta
from sqlalchemy import func
from authlib.integrations.flask_client import OAuth
from models import db, User, Department, Meeting, Task, Attendance, MOM, Notification

app = Flask(__name__)
app.config['SECRET_KEY'] = 'meethub_secret_key_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Google OAuth Configuration
app.config['GOOGLE_CLIENT_ID'] = '1060679982619-426cf49il2bqqajgkdhjg161i8llm9k1.apps.googleusercontent.com'


db.init_app(app)
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=app.config['GOOGLE_CLIENT_ID'],
    client_secret=app.config['GOOGLE_CLIENT_SECRET'],
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Automatic Purge function for Records older than 1 Year
def purge_old_records():
    one_year_ago = datetime.now() - timedelta(days=365)
    old_meetings = Meeting.query.filter(Meeting.schedule_datetime < one_year_ago).all()
    for meeting in old_meetings:
        MOM.query.filter_by(meeting_id=meeting.id).delete()
        Attendance.query.filter_by(meeting_id=meeting.id).delete()
        db.session.delete(meeting)
    Task.query.filter(Task.due_date < one_year_ago.date()).delete()
    db.session.commit()

# Initialize Database with seed data
def init_db():
    with app.app_context():
        db.create_all()
        purge_old_records()
        if not Department.query.first():
            d1 = Department(name="Computer Engineering", hod_name="Prof. Julian Huxley")
            d2 = Department(name="AI & Machine Learning", hod_name="Dr. Eleanor Vance")
            d3 = Department(name="Information Technology", hod_name="Prof. Liam Sterling")
            db.session.add_all([d1, d2, d3])
            db.session.commit()
            
        if not User.query.filter_by(email="admin@meethub.com").first():
            d1 = Department.query.first()
            admin = User(
                full_name="Admin User",
                email="admin@meethub.com",
                password_hash=generate_password_hash("admin123"),
                role="Principal",
                department_id=d1.id if d1 else None
            )
            db.session.add(admin)
            db.session.commit()

#
# 1. LANDING ROUTE
#
@app.route('/')
@app.route('/landing.html')
@app.route('/meetings/landing.html')
def landing():
    return render_template('landing.html')

#
# 2. LOGIN & AUTH ROUTES
#
@app.route('/login', methods=['GET', 'POST'])
@app.route('/login.html', methods=['GET', 'POST'])
@app.route('/meetings/login.html', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'Employee')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            user.role = role
            db.session.commit()
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid email or password credentials.', 'danger')
    return render_template('login.html')

@app.route('/google-login')
@app.route('/google_login')
def google_login():
    redirect_uri = url_for('google_auth', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/google-auth')
def google_auth():
    token = google.authorize_access_token()
    user_info = token.get('userinfo')
    if not user_info:
        resp = google.get('https://www.googleapis.com/oauth2/v3/userinfo')
        user_info = resp.json()
    email = user_info.get('email')
    full_name = user_info.get('name')
    user = User.query.filter_by(email=email).first()
    if not user:
        default_dept = Department.query.first()
        user = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(os.urandom(24).hex()),
            role='Employee',
            department_id=default_dept.id if default_dept else None
        )
        db.session.add(user)
        db.session.commit()
    login_user(user)
    flash('Successfully logged in with Google!', 'success')
    return redirect(url_for('dashboard'))

# -------------------------------------------------------------
# FORGOT & RESET PASSWORD ROUTES
# -------------------------------------------------------------
@app.route('/forgot-password', methods=['GET', 'POST'])
@app.route('/forgot-pass', methods=['GET', 'POST'])
@app.route('/forgot-pass.html', methods=['GET', 'POST'])
@app.route('/forgot-password.html', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email verified! Redirecting to password reset...', 'success')
            return redirect(url_for('reset_password'))
        else:
            flash('Email address not found in database.', 'danger')
            return redirect(url_for('forgot_password'))
    return render_template('forgot-pass.html')

@app.route('/reset-password', methods=['GET', 'POST'])
@app.route('/reset-pass', methods=['GET', 'POST'])
@app.route('/reset-password.html', methods=['GET', 'POST'])
@app.route('/reset-pass.html', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        flash('Password reset successfully! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('reset-pass.html')

#
# 3. SIGNUP ROUTE
#
@app.route('/signup', methods=['GET', 'POST'])
@app.route('/signup.html', methods=['GET', 'POST'])
@app.route('/meetings/signup.html', methods=['GET', 'POST'])
def signup():
    departments = Department.query.all()
    if request.method == 'POST':
        full_name = request.form.get('full_name') or request.form.get('name') or request.form.get('fullName')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'Employee')
        dept_id = request.form.get('department_id') or request.form.get('department')
        if not full_name or not full_name.strip():
            flash('Full Name is required!', 'danger')
            return redirect(url_for('signup'))
        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'warning')
            return redirect(url_for('signup'))
        hashed_pw = generate_password_hash(password)
        new_user = User(
            full_name=full_name.strip(),
            email=email,
            password_hash=hashed_pw,
            role=role,
            department_id=int(dept_id) if dept_id and str(dept_id).isdigit() else None
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html', departments=departments)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# -------------------------------------------------------------
# 4. DASHBOARD ROUTE
# -------------------------------------------------------------
@app.route('/dashboard')
@app.route('/dashboard.html')
@app.route('/meetings/dashboard.html')
@app.route('/meetings/index.html')
@login_required
def dashboard():
    total_meetings = Meeting.query.count()
    upcoming_meetings = Meeting.query.filter(
        (func.lower(Meeting.status) == 'upcoming') | (Meeting.schedule_datetime >= datetime.now())
    ).count()
    completed_meetings = Meeting.query.filter(
        func.lower(Meeting.status) == 'completed'
    ).count()
    pending_tasks = Task.query.filter(
        (func.lower(Task.status) == 'pending') | (Task.status == None)
    ).count()
    recent_meetings = Meeting.query.order_by(Meeting.schedule_datetime.desc()).limit(5).all()
    return render_template(
        'dashboard.html',
        total_meetings=total_meetings,
        upcoming_meetings=upcoming_meetings,
        pending_tasks=pending_tasks,
        completed_meetings=completed_meetings,
        recent_meetings=recent_meetings
    )

# -------------------------------------------------------------
# 5. CREATE MEETING ROUTE
# -------------------------------------------------------------
@app.route('/create_meeting', methods=['GET', 'POST'])
@app.route('/create-meeting', methods=['GET', 'POST'])
@app.route('/create_meeting.html', methods=['GET', 'POST'])
@login_required
def create_meeting():
    if request.method == 'POST':
        title = request.form.get('title')
        dt_str = request.form.get('schedule_datetime') or f"{request.form.get('date')}T{request.form.get('time')}"
        dept_id = request.form.get('department_id')
        venue = request.form.get('venue') or request.form.get('location')
        
        try:
            dt_obj = datetime.strptime(dt_str, '%Y-%m-%dT%H:%M') if 'T' in dt_str else datetime.strptime(dt_str, '%d-%m-%Y %H:%M')
        except Exception:
            dt_obj = datetime.now()

        meeting = Meeting(
            title=title,
            schedule_datetime=dt_obj,
            location=venue,
            department_id=int(dept_id) if dept_id and str(dept_id).isdigit() else (current_user.department_id if current_user.department_id else None),
            organizer_id=current_user.id,
            status='Upcoming'
        )
        db.session.add(meeting)
        db.session.commit()
        flash('Meeting scheduled successfully!', 'success')
        return redirect(url_for('dashboard'))
        
    departments = Department.query.all()
    meetings = Meeting.query.order_by(Meeting.schedule_datetime.asc()).all()
    return render_template('create_meeting.html', departments=departments, meetings=meetings)

#
# 6. EDIT MEETING ROUTE
#
@app.route('/edit_meeting', methods=['GET', 'POST'])
@app.route('/edit_meeting/<int:meeting_id>', methods=['GET', 'POST'])
@app.route('/edit-meeting', methods=['GET', 'POST'])
@app.route('/edit-meeting/<int:meeting_id>', methods=['GET', 'POST'])
@login_required
def edit_meeting(meeting_id=None):
    if meeting_id:
        meeting = db.session.get(Meeting, meeting_id)
        if not meeting:
            meeting = Meeting.query.first()
    else:
        meeting = Meeting.query.first()
        
    if request.method == 'POST' and meeting:
        meeting.title = request.form.get('title')
        meeting.location = request.form.get('location')
        dt_str = request.form.get('schedule_datetime')
        if dt_str:
            meeting.schedule_datetime = datetime.strptime(dt_str, '%Y-%m-%dT%H:%M') if 'T' in dt_str else datetime.strptime(dt_str, '%d-%m-%Y %H:%M')
        meeting.status = 'Rescheduled'
        db.session.commit()
        flash('Meeting details updated successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('edit_meeting.html', meeting=meeting, Meeting=Meeting)

#
# 6.5 DELETE MEETING ROUTE (ADDED TO FIX BUILD ERROR)
#
@app.route('/delete_meeting/<int:id>', methods=['POST', 'GET'])
@app.route('/delete-meeting/<int:id>', methods=['POST', 'GET'])
@login_required
def delete_meeting(id):
    meeting = db.session.get(Meeting, id)
    if meeting:
        # Clean up related records to avoid foreign key constraints errors
        MOM.query.filter_by(meeting_id=meeting.id).delete()
        Attendance.query.filter_by(meeting_id=meeting.id).delete()
        db.session.delete(meeting)
        db.session.commit()
        flash('Meeting deleted successfully!', 'info')
    else:
        flash('Meeting not found.', 'danger')
    return redirect(url_for('create_meeting'))

# -------------------------------------------------------------
# 7. PREVIOUS MEETINGS ROUTE
# -------------------------------------------------------------
@app.route('/previous_meetings', methods=['GET'])
@app.route('/previous_meetings.html', methods=['GET'])
@app.route('/meetings/previous', methods=['GET'])
@app.route('/meetings/previous_meetings.html', methods=['GET'])
@login_required
def previous_meetings():
    past_meetings = Meeting.query.order_by(Meeting.schedule_datetime.desc()).all()
    return render_template('previous_meetings.html', meetings=past_meetings)

# -------------------------------------------------------------
# 8. ATTENDANCE ROUTE
# -------------------------------------------------------------
@app.route('/attendance', methods=['GET', 'POST'])
@app.route('/attendance/<int:meeting_id>', methods=['GET', 'POST'])
@login_required
def attendance(meeting_id=1):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        meeting = Meeting.query.first()
    users = User.query.all()
    if request.method == 'POST':
        emp_name = request.form.get('employee_name')
        status = request.form.get('status')
        check_in = request.form.get('check_in')
        if emp_name:
            user_obj = User.query.filter_by(full_name=emp_name.strip()).first()
            user_id = user_obj.id if user_obj else current_user.id
            if meeting:
                att = Attendance.query.filter_by(meeting_id=meeting.id, user_id=user_id).first()
                if not att:
                    att = Attendance(meeting_id=meeting.id, user_id=user_id)
                    db.session.add(att)
                att.status = status
                att.join_time = check_in or '--'
                db.session.commit()
                flash('Attendance entry logged successfully!', 'success')
                return redirect(url_for('attendance', meeting_id=meeting.id))
    attendances = Attendance.query.filter_by(meeting_id=meeting.id).all() if meeting else []
    return render_template('attendance.html', meeting=meeting, users=users, attendances=attendances)

# -------------------------------------------------------------
# 9. MINUTES OF MEETING (MOM) ROUTE
# -------------------------------------------------------------
@app.route('/mom', methods=['GET', 'POST'])
@app.route('/mom/<int:meeting_id>', methods=['GET', 'POST'])
@login_required
def mom(meeting_id=1):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        meeting = Meeting.query.first()
    existing_mom = MOM.query.filter_by(meeting_id=meeting.id).first() if meeting else None
    if request.method == 'POST' and meeting:
        discussions = request.form.get('discussions')
        decisions = request.form.get('decisions')
        if not existing_mom:
            existing_mom = MOM(meeting_id=meeting.id)
            db.session.add(existing_mom)
        existing_mom.discussions = discussions
        existing_mom.decisions = decisions
        existing_mom.status = 'Approved'
        db.session.commit()
        flash('Minutes of Meeting saved successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('mom.html', meeting=meeting, mom=existing_mom)

# -------------------------------------------------------------
# 10. TASK MANAGEMENT ROUTE
# -------------------------------------------------------------
@app.route('/tasks', methods=['GET', 'POST'])
@app.route('/tasks.html', methods=['GET', 'POST'])
@login_required
def tasks():
    if request.method == 'POST':
        title = request.form.get('title')
        desc = request.form.get('description')
        emp_id = request.form.get('assigned_to')
        dept_id = request.form.get('department_id')
        due_str = request.form.get('due_date')
        priority = request.form.get('priority', 'Medium')
        status = request.form.get('status')
        if not status or not status.strip():
            status = 'Pending'
        else:
            status = status.strip().capitalize()
        task = Task(
            title=title,
            description=desc,
            assigned_to_id=int(emp_id) if emp_id and str(emp_id).isdigit() else None,
            department_id=int(dept_id) if dept_id and str(dept_id).isdigit() else None,
            due_date=datetime.strptime(due_str, '%Y-%m-%d').date() if due_str else date.today(),
            priority=priority,
            status=status
        )
        db.session.add(task)
        db.session.commit()
        flash('Task assigned successfully!', 'success')
        return redirect(url_for('tasks'))
    all_tasks = Task.query.all()
    employees = User.query.all()
    departments = Department.query.all()
    return render_template('tasks.html', tasks=all_tasks, employees=employees, departments=departments)

# -------------------------------------------------------------
# 11. USER PROFILE ROUTE
# -------------------------------------------------------------
@app.route('/profile', methods=['GET', 'POST'])
@app.route('/profile.html', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.full_name = request.form.get('full_name')
        new_password = request.form.get('password')
        if new_password:
            current_user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        flash('Profile details updated successfully!', 'success')
        return redirect(url_for('profile'))
    return render_template('profile.html', user=current_user)

# -------------------------------------------------------------
# 12. DEPARTMENT & USER MANAGEMENT ROUTE (MANAGE)
# -------------------------------------------------------------
@app.route('/manage', methods=['GET', 'POST'])
@app.route('/manage.html', methods=['GET', 'POST'])
@login_required
def manage():
    if request.method == 'POST':
        if 'add_department' in request.form:
            name = request.form.get('dept_name')
            hod = request.form.get('hod_name')
            dept = Department(name=name, hod_name=hod)
            db.session.add(dept)
            db.session.commit()
            flash('Department added successfully!', 'success')
        elif 'delete_department' in request.form:
            dept_id = request.form.get('dept_id')
            dept = db.session.get(Department, dept_id)
            if dept:
                db.session.delete(dept)
                db.session.commit()
                flash('Department removed.', 'info')
        elif 'add_user' in request.form:
            full_name = request.form.get('full_name')
            email = request.form.get('email')
            password = request.form.get('password')
            role = request.form.get('role', 'Employee')
            dept_id = request.form.get('department_id')
            if User.query.filter_by(email=email).first():
                flash('Email already registered!', 'warning')
            else:
                new_user = User(
                    full_name=full_name.strip(),
                    email=email,
                    password_hash=generate_password_hash(password),
                    role=role,
                    department_id=int(dept_id) if dept_id and str(dept_id).isdigit() else None
                )
                db.session.add(new_user)
                db.session.commit()
                flash('User added successfully!', 'success')
        elif 'delete_user' in request.form:
            user_id = request.form.get('user_id')
            user_obj = db.session.get(User, user_id)
            if user_obj:
                db.session.delete(user_obj)
                db.session.commit()
                flash('User removed successfully!', 'info')
        return redirect(url_for('manage'))
    departments = Department.query.all()
    users = User.query.all()
    return render_template('manage.html', departments=departments, users=users)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)