import re
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, date
from functools import wraps
import os
from flask import jsonify
from sqlalchemy import or_



app = Flask(__name__)

# ====================
# APP CONFIG
# ====================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///recruitment.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads/cvs'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

db = SQLAlchemy(app)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ====================
# DATABASE MODELS
# ====================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    user_type = db.Column(db.String(20), nullable=False)  # jobseeker, hr, admin
    full_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    jobseeker = db.relationship('JobSeeker', backref='user', uselist=False)
    applications = db.relationship('Application', backref='user', lazy=True)

    # HR relationship
    hr_jobs = db.relationship('Job', backref='hr_user', lazy=True, foreign_keys='Job.hr_user_id')


class JobSeeker(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    phone = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)

    gender = db.Column(db.String(20))  # Male, Female
    nationality = db.Column(db.String(50))

    governorate = db.Column(db.String(100))  # Oman state
    address = db.Column(db.Text)

    education_level = db.Column(db.String(50))
    major = db.Column(db.String(100))
    gpa = db.Column(db.Float)
    university = db.Column(db.String(100))

    years_experience = db.Column(db.Integer)  # 0 = Fresh Graduate
    working_status = db.Column(db.String(20))  # Working, Not Working

    current_job = db.Column(db.String(100))

    current_salary = db.Column(db.Float)
    expected_salary = db.Column(db.Float)

    cv_file_path = db.Column(db.String(200))
    cv_analysis_score = db.Column(db.Integer)  # 0-100

    profile_complete = db.Column(db.Boolean, default=False)


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    # HR owner
    hr_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    title = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    location = db.Column(db.String(100))
    employment_type = db.Column(db.String(50))
    experience_level = db.Column(db.String(50))
    salary_min = db.Column(db.Integer)
    salary_max = db.Column(db.Integer)

    description = db.Column(db.Text)
    responsibilities = db.Column(db.Text)
    required_qualifications = db.Column(db.Text)
    preferred_qualifications = db.Column(db.Text)
    benefits = db.Column(db.Text)

    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    deadline = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)

    # HR Job Posting Requirements
    req_gender = db.Column(db.String(20))        # Both, Male, Female
    req_governorate = db.Column(db.String(100))  # Oman Governorate
    req_education = db.Column(db.String(50))     # High School, Diploma, Bachelor, Master, PhD
    req_major = db.Column(db.String(100))        # Field of study
    req_gpa_min = db.Column(db.Float)            # Minimum GPA (>=)
    req_experience_min = db.Column(db.Integer)   # Minimum years exp (>=), but 0 means fresh grad only

    applications = db.relationship('Application', backref='job', lazy=True)


class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    status = db.Column(db.String(20), default='pending')  # pending, reviewing, accepted, rejected
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    cv_score = db.Column(db.Integer)
    notes = db.Column(db.Text)

    # Prevent applying twice to same job (recommended)
    __table_args__ = (db.UniqueConstraint('job_id', 'user_id', name='uq_job_user'),)

# ====================
# HELPERS
# ====================

def calculate_age(birth_date):
    today = date.today()
    return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))


def analyze_cv(jobseeker):
    score = 0

    if jobseeker.date_of_birth:
        age = calculate_age(jobseeker.date_of_birth)
        if 22 <= age <= 35:
            score += 40
        elif 20 <= age < 22 or 35 < age <= 40:
            score += 20

    if jobseeker.gpa is not None:
        if jobseeker.gpa >= 3.5:
            score += 30
        elif jobseeker.gpa >= 3.0:
            score += 20
        elif jobseeker.gpa >= 2.5:
            score += 10

    if jobseeker.years_experience is not None:
        if jobseeker.years_experience >= 3:
            score += 20
        elif jobseeker.years_experience >= 1:
            score += 10

    if jobseeker.education_level:
        if jobseeker.education_level in ['Master', 'PhD']:
            score += 10
        elif jobseeker.education_level == 'Bachelor':
            score += 5

    return min(score, 100)


def login_required(user_type=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if user_type and session.get('user_type') != user_type:
                return redirect(url_for('login'))
            return fn(*args, **kwargs)
        return wrapper
    return decorator

# ====================
# ROUTES
# ====================

@app.route('/')
def home():
    jobs = Job.query.filter_by(is_active=True).order_by(Job.posted_date.desc()).limit(6).all()
    return render_template('index.html', jobs=jobs)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')

        user = User.query.filter_by(email=email, user_type=user_type).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['user_type'] = user.user_type
            session['user_name'] = user.full_name
            flash('Login successful!', 'success')

            if user_type == 'jobseeker':
                return redirect(url_for('jobseeker_dashboard'))
            elif user_type == 'hr':
                return redirect(url_for('hr_dashboard'))
            elif user_type == 'admin':
                return redirect(url_for('admin_dashboard'))

        flash('Invalid email or password', 'danger')

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        dob = request.form.get('date_of_birth')

        gender = request.form.get('gender')
        nationality = request.form.get('nationality')

        governorate = request.form.get('governorate')
        address = request.form.get('address')

        education = request.form.get('education_level')
        major = request.form.get('major')
        gpa = request.form.get('gpa')
        university = request.form.get('university')

        experience = request.form.get('years_experience')
        working_status = request.form.get('working_status')
        current_job = request.form.get('current_job')

        current_salary = request.form.get('current_salary')
        expected_salary = request.form.get('expected_salary')

        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))

        user = User(
            email=email,
            password_hash=generate_password_hash(password),
            user_type='jobseeker',
            full_name=full_name
        )
        db.session.add(user)
        db.session.flush()

        jobseeker = JobSeeker(
            user_id=user.id,
            phone=phone,
            date_of_birth=datetime.strptime(dob, '%Y-%m-%d').date() if dob else None,
            gender=gender,
            nationality=nationality,
            governorate=governorate,
            address=address,
            education_level=education,
            major=major,
            gpa=float(gpa) if gpa else None,
            university=university,
            years_experience=int(experience) if experience else 0,
            working_status=working_status,
            current_job=current_job,
            current_salary=float(current_salary) if current_salary else None,
            expected_salary=float(expected_salary) if expected_salary else None,
            profile_complete=True
        )
        db.session.add(jobseeker)
        db.session.commit()

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('home'))


@app.route('/jobs/<int:job_id>')
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    similar_jobs = Job.query.filter(
        Job.category == job.category,
        Job.id != job_id,
        Job.is_active == True
    ).limit(3).all()
    return render_template('job_detail.html', job=job, similar_jobs=similar_jobs)


@app.route('/apply/<int:job_id>', methods=['GET', 'POST'])
@login_required('jobseeker')
def apply_job(job_id):
    job = Job.query.get_or_404(job_id)
    user = User.query.get(session['user_id'])

    # allow multiple jobs, but not same job twice
    existing_application = Application.query.filter_by(job_id=job_id, user_id=user.id).first()
    if existing_application:
        flash('You have already applied for this job', 'info')
        return redirect(url_for('jobseeker_dashboard'))

    if request.method == 'POST':
        cv_file = request.files.get('cv')
        cv_path = None

        if cv_file and cv_file.filename:
            filename = secure_filename(f"{user.id}_{datetime.now().timestamp()}_{cv_file.filename}")
            cv_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            cv_file.save(cv_path)
            user.jobseeker.cv_file_path = cv_path

        cv_score = analyze_cv(user.jobseeker)
        user.jobseeker.cv_analysis_score = cv_score

        application = Application(
            job_id=job_id,
            user_id=user.id,
            cv_score=cv_score,
            status='pending',
            notes=request.form.get('notes')
        )

        db.session.add(application)
        db.session.commit()

        flash(f'Application submitted successfully! Your CV score: {cv_score}/100', 'success')
        return redirect(url_for('jobseeker_dashboard'))

    return render_template('apply.html', job=job)


# ==================== JOB SEEKER DASHBOARD ====================

@app.route('/jobseeker/dashboard')
@login_required('jobseeker')
def jobseeker_dashboard():
    user = User.query.get(session['user_id'])
    applications = Application.query.filter_by(user_id=user.id).order_by(Application.applied_at.desc()).all()
    return render_template('jobseeker_dashboard.html', user=user, applications=applications)


@app.route('/jobseeker/profile/update', methods=['POST'])
@login_required('jobseeker')
def jobseeker_profile_update():
    user = User.query.get(session['user_id'])
    js = user.jobseeker

    # NOT allowed: email / password / gender
    user.full_name = request.form.get('full_name', user.full_name)

    js.phone = request.form.get('phone', js.phone)

    dob = request.form.get('date_of_birth')
    js.date_of_birth = datetime.strptime(dob, '%Y-%m-%d').date() if dob else js.date_of_birth

    js.nationality = request.form.get('nationality', js.nationality)
    js.governorate = request.form.get('governorate', js.governorate)
    js.address = request.form.get('address', js.address)

    js.education_level = request.form.get('education_level', js.education_level)
    js.major = request.form.get('major', js.major)

    gpa = request.form.get('gpa')
    js.gpa = float(gpa) if gpa else None

    js.university = request.form.get('university', js.university)

    exp = request.form.get('years_experience')
    js.years_experience = int(exp) if exp else js.years_experience

    js.working_status = request.form.get('working_status', js.working_status)
    js.current_job = request.form.get('current_job', js.current_job)

    cs = request.form.get('current_salary')
    es = request.form.get('expected_salary')
    js.current_salary = float(cs) if cs else None
    js.expected_salary = float(es) if es else None

    db.session.commit()
    flash("Profile updated successfully!", "success")
    return redirect(url_for('jobseeker_dashboard'))


# ==================== HR DASHBOARD ====================

@app.route('/hr/dashboard')
@login_required('hr')
def hr_dashboard():
    hr_id = session['user_id']

    applications = (
        Application.query
        .join(Job, Application.job_id == Job.id)
        .filter(Job.hr_user_id == hr_id)
        .order_by(Application.applied_at.desc())
        .all()
    )

    total_applications = len(applications)
    accepted_applications = sum(1 for a in applications if a.status == 'accepted')
    pending_applications = sum(1 for a in applications if a.status == 'pending')

    return render_template(
        'hr_dashboard.html',
        applications=applications,
        total_applications=total_applications,
        pending_applications=pending_applications,
        accepted_applications=accepted_applications
    )


@app.route('/hr/jobs', methods=['GET'])
@login_required('hr')
def hr_jobs():
    hr_id = session['user_id']
    jobs = Job.query.filter_by(hr_user_id=hr_id).order_by(Job.posted_date.desc()).all()
    return render_template('hr_jobs.html', jobs=jobs)


@app.route('/hr/jobs/create', methods=['POST'])
@login_required('hr')
def hr_jobs_create():
    hr_id = session['user_id']

    req_gpa_min = request.form.get('req_gpa_min')
    req_experience_min = request.form.get('req_experience_min')

    job = Job(
        hr_user_id=hr_id,
        title=request.form.get('title'),
        location=request.form.get('location'),
        description=request.form.get('description'),
        category=request.form.get('category', 'General'),

        req_gender=request.form.get('req_gender'),
        req_governorate=request.form.get('req_governorate'),
        req_education=request.form.get('req_education'),
        req_major=request.form.get('req_major'),
        req_gpa_min=float(req_gpa_min) if req_gpa_min else None,
        req_experience_min=int(req_experience_min) if req_experience_min not in (None, "") else None
    )

    db.session.add(job)
    db.session.commit()
    flash('Job posted successfully!', 'success')
    return redirect(url_for('hr_jobs'))





@app.route('/hr/applications')
@login_required('hr')
def hr_applications():
    hr_id = session['user_id']

    jobs = Job.query.filter_by(hr_user_id=hr_id).order_by(Job.posted_date.desc()).all()
    job_id = request.args.get('job_id', type=int)

    selected_job = None
    applicants = []

    gender = request.args.get('gender', default=None, type=str)
    gpa_min = request.args.get('gpa_min', default=None, type=str)
    exp_min = request.args.get('exp_min', default=None, type=str)

    nationality_list = request.args.getlist('nationality')
    education_list = request.args.getlist('education')
    major_list = request.args.getlist('major')

    filters = {
        "gender": gender,
        "gpa_min": gpa_min,
        "exp_min": exp_min,
        "nationality": nationality_list,
        "education": education_list,
        "major": major_list,
    }

    if job_id:
        selected_job = Job.query.filter_by(id=job_id, hr_user_id=hr_id).first_or_404()

        q = (
            Application.query
            .filter(Application.job_id == job_id)
            .join(User, Application.user_id == User.id)
            .join(JobSeeker, JobSeeker.user_id == User.id)
        )

        if gender and gender != "Both":
            q = q.filter(JobSeeker.gender == gender)

        if nationality_list:
            q = q.filter(JobSeeker.nationality.in_(nationality_list))

        if education_list:
            q = q.filter(JobSeeker.education_level.in_(education_list))

        if major_list:
            q = q.filter(JobSeeker.major.in_(major_list))

        if gpa_min:
            try:
                gpa_val = float(gpa_min)
                q = q.filter(JobSeeker.gpa.isnot(None))
                q = q.filter(JobSeeker.gpa >= gpa_val)
            except ValueError:
                pass

        if exp_min not in (None, ""):
            try:
                exp_val = int(exp_min)
                if exp_val == 0:
                    q = q.filter(JobSeeker.years_experience == 0)
                else:
                    q = q.filter(JobSeeker.years_experience >= exp_val)
            except ValueError:
                pass

        applicants = q.order_by(Application.applied_at.desc()).all()

    job_counts = dict(
        db.session.query(Application.job_id, db.func.count(Application.id))
        .join(Job, Application.job_id == Job.id)
        .filter(Job.hr_user_id == hr_id)
        .group_by(Application.job_id)
        .all()
    )
    for j in jobs:
        j.app_count = job_counts.get(j.id, 0)

    return render_template(
        'hr_applications.html',
        jobs=jobs,
        selected_job=selected_job,
        applicants=applicants,
        filters=filters
    )
    
    
    
@app.route('/hr/jobs/edit/<int:job_id>', methods=['GET', 'POST'])
@login_required('hr')
def hr_edit_job(job_id):
    hr_id = session['user_id']

    job = Job.query.filter_by(id=job_id, hr_user_id=hr_id).first_or_404()

    if request.method == 'POST':
        # Basic fields
        job.title = request.form.get('title')
        job.location = request.form.get('location')
        job.description = request.form.get('description')

        # Requirements (Filters)
        job.req_gender = request.form.get('req_gender')
        job.req_governorate = request.form.get('req_governorate')
        job.req_education = request.form.get('req_education')
        job.req_major = request.form.get('req_major')

        # GPA (can be empty => None)
        gpa_min = request.form.get('req_gpa_min')
        job.req_gpa_min = float(gpa_min) if gpa_min else None

        # Experience (can be empty => None, "0" => 0)
        exp_min = request.form.get('req_experience_min')
        job.req_experience_min = int(exp_min) if exp_min != "" and exp_min is not None else None

        db.session.commit()
        flash("Job updated successfully!", "success")
        return redirect(url_for('hr_jobs'))

    return render_template('hr_edit_job.html', job=job)


# ==================== hr for delete DASHBOARD ====================


@app.route('/hr/jobs/delete/<int:job_id>', methods=['GET'])
@login_required('hr')
def hr_delete_job(job_id):
    hr_id = session['user_id']
    job = Job.query.get_or_404(job_id)

    if job.hr_user_id != hr_id:
        flash("Not authorized to delete this job.", "danger")
        return redirect(url_for('hr_jobs'))

    db.session.delete(job)
    db.session.commit()
    flash("Job deleted successfully.", "success")
    return redirect(url_for('hr_jobs'))


# ==================== hr for update DASHBOARD ====================


@app.route('/hr/application/<int:app_id>/update', methods=['POST'])
@login_required('hr')
def update_application(app_id):
    hr_id = session['user_id']
    application = Application.query.get_or_404(app_id)
    job = Job.query.get(application.job_id)

    if not job or job.hr_user_id != hr_id:
        flash("Not authorized to update this application.", "danger")
        return redirect(url_for('hr_dashboard'))

    new_status = request.form.get('status')
    if not new_status:
        flash("Status is required.", "danger")
        return redirect(url_for('hr_applications', job_id=application.job_id))

    application.status = new_status
    application.notes = request.form.get('notes')

    db.session.commit()
    flash(f'Application status updated to {application.status}', 'success')
    return redirect(url_for('hr_applications', job_id=application.job_id))



# ==================== ADMIN DASHBOARD ====================

@app.route('/admin/dashboard')
@login_required('admin')
def admin_dashboard():
    total_users = User.query.count()
    total_jobs = Job.query.count()
    total_applications = Application.query.count()
    active_jobs = Job.query.filter_by(is_active=True).count()
    jobs = Job.query.order_by(Job.posted_date.desc()).all()
    return render_template(
        'admin_dashboard.html',
        total_users=total_users,
        total_jobs=total_jobs,
        total_applications=total_applications,
        active_jobs=active_jobs,
        jobs=jobs
    )


# ==================== ADMIN JOBS (ADD / LIST / EDIT / DELETE) ====================

@app.route('/admin/job/add', methods=['GET', 'POST'])
@login_required('admin')
def add_job():
    if request.method == 'POST':
        hr_user = User.query.filter_by(user_type='hr').first()
        if not hr_user:
            flash("No HR user exists to own this job. Create HR user first.", "danger")
            return redirect(url_for('admin_dashboard'))

        job = Job(
            hr_user_id=hr_user.id,
            title=request.form.get('title'),
            category=request.form.get('category'),
            location=request.form.get('location'),
            employment_type=request.form.get('employment_type'),
            experience_level=request.form.get('experience_level'),
            salary_min=int(request.form.get('salary_min')) if request.form.get('salary_min') else None,
            salary_max=int(request.form.get('salary_max')) if request.form.get('salary_max') else None,
            description=request.form.get('description'),
            responsibilities=request.form.get('responsibilities'),
            required_qualifications=request.form.get('required_qualifications'),
            preferred_qualifications=request.form.get('preferred_qualifications'),
            benefits=request.form.get('benefits'),
            deadline=datetime.strptime(request.form.get('deadline'), '%Y-%m-%d').date()
            if request.form.get('deadline') else None
        )

        db.session.add(job)
        db.session.commit()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('add_job.html')


@app.route('/admin/jobs')
@login_required('admin')
def admin_jobs():
    jobs = Job.query.order_by(Job.posted_date.desc()).all()
    return render_template('admin_jobs.html', jobs=jobs)


@app.route('/admin/job/<int:job_id>/edit', methods=['GET', 'POST'])
@login_required('admin')
def admin_edit_job(job_id):
    job = Job.query.get_or_404(job_id)

    if request.method == 'POST':
        # Basic fields
        job.title = request.form.get('title')
        job.location = request.form.get('location')
        job.description = request.form.get('description')
        job.category = request.form.get('category', job.category)

        # Requirements (Filters)
        job.req_gender = request.form.get('req_gender')
        job.req_governorate = request.form.get('req_governorate')
        job.req_education = request.form.get('req_education')
        job.req_major = request.form.get('req_major')

        # GPA (empty => None)
        gpa_min = request.form.get('req_gpa_min')
        job.req_gpa_min = float(gpa_min) if gpa_min else None

        # Experience (empty => None, 0 => Fresh Graduate only)
        exp_min = request.form.get('req_experience_min')
        job.req_experience_min = int(exp_min) if exp_min not in (None, "") else None

        db.session.commit()
        flash("Job updated successfully!", "success")
        return redirect(url_for('admin_jobs'))  # ✅ correct redirect to jobs list

    return render_template('admin_edit_job.html', job=job)


@app.route('/admin/jobs/delete/<int:job_id>')
@login_required('admin')
def admin_delete_job(job_id):
    job = Job.query.get_or_404(job_id)

    # delete applications first (avoid FK errors)
    Application.query.filter_by(job_id=job.id).delete()

    db.session.delete(job)
    db.session.commit()

    flash("Job deleted successfully!", "success")
    return redirect(url_for('admin_jobs'))  # ✅ correct redirect to jobs list


# ==================== ADMIN USERS (LIST / EDIT / DELETE) ====================

@app.route('/admin/users')
@login_required('admin')
def admin_users():
    users = User.query.order_by(User.created_at.desc()).all()
    for u in users:
        print(u.id, u.email, u.user_type)  # ✅ see real values in terminal
    return render_template('admin_users.html', users=users)


@app.route('/admin/users/delete/<int:user_id>')
@login_required('admin')
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)

    # delete related jobseeker profile
    if user.jobseeker:
        db.session.delete(user.jobseeker)

    # delete related applications
    Application.query.filter_by(user_id=user.id).delete()

    db.session.delete(user)
    db.session.commit()

    flash("User deleted successfully!", "success")
    return redirect(url_for('admin_users'))


@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required('admin')
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)

    # Ensure jobseeker profile exists
    if user.user_type == 'jobseeker' and not user.jobseeker:
        js = JobSeeker(user_id=user.id, profile_complete=False)
        db.session.add(js)
        db.session.commit()

    if request.method == 'POST':
        # User table
        user.full_name = request.form.get('full_name', user.full_name)
        user.email = request.form.get('email', user.email)

        # lock user_type
        user.user_type = 'jobseeker'

        # JobSeeker table
        js = user.jobseeker
        js.phone = request.form.get('phone', js.phone)

        dob = request.form.get('date_of_birth')
        js.date_of_birth = datetime.strptime(dob, '%Y-%m-%d').date() if dob else js.date_of_birth

        js.gender = request.form.get('gender', js.gender)
        js.nationality = request.form.get('nationality', js.nationality)
        js.governorate = request.form.get('governorate', js.governorate)
        js.address = request.form.get('address', js.address)

        js.education_level = request.form.get('education_level', js.education_level)
        js.major = request.form.get('major', js.major)

        gpa = request.form.get('gpa')
        js.gpa = float(gpa) if gpa not in (None, '', ' ') else None

        js.university = request.form.get('university', js.university)

        exp = request.form.get('years_experience')
        js.years_experience = int(exp) if exp not in (None, '', ' ') else js.years_experience

        js.working_status = request.form.get('working_status', js.working_status)
        js.current_job = request.form.get('current_job', js.current_job)

        if js.working_status == 'Yes':
            cs = request.form.get('current_salary')
            es = request.form.get('expected_salary')
            js.current_salary = float(cs) if cs not in (None, '', ' ') else None
            js.expected_salary = float(es) if es not in (None, '', ' ') else None
        else:
            js.current_salary = None
            js.expected_salary = None

        db.session.commit()
        flash("Jobseeker updated successfully!", "success")
        return redirect(url_for('admin_users'))

    return render_template('admin_edit_user.html', user=user)







# ====================
# CHATBOT UI PAGE
# ====================

@app.route('/chatbot', methods=['GET'])
def chatbot_page():
    return render_template('chatbot.html')

# ====================
# CHATBOT API (JSON)
# ====================

@app.route('/chatbot/message', methods=['POST'])
def chatbot_message():
    try:
        data = request.get_json(silent=True) or {}
        msg = (data.get('message') or '').strip().lower()

        if not msg:
            return jsonify({"reply": "Hi 👋 Tell me what jobs you want. Example: IT jobs, HR jobs, Finance jobs.", "jobs": []})

        q = Job.query.filter(Job.is_active == True)

        if any(k in msg for k in ["it", "tech", "software", "developer", "programmer", "web", "data", "cloud"]):
            q = q.filter(or_(
                Job.title.ilike('%it%'),
                Job.title.ilike('%software%'),
                Job.title.ilike('%developer%'),
                Job.title.ilike('%data%'),
                Job.title.ilike('%cloud%'),
                Job.category.ilike('%engineering%'),
                Job.category.ilike('%technology%')
            ))
            reply = "✅ Here are IT-related jobs:"
        elif any(k in msg for k in ["hr", "human resource", "recruit", "talent"]):
            q = q.filter(or_(
                Job.title.ilike('%hr%'),
                Job.title.ilike('%human%'),
                Job.title.ilike('%recruit%'),
                Job.category.ilike('%human%'),
                Job.category.ilike('%resources%')
            ))
            reply = "✅ Here are HR-related jobs:"
        elif any(k in msg for k in ["finance", "account", "accounting", "auditor", "bank"]):
            q = q.filter(or_(
                Job.title.ilike('%finance%'),
                Job.title.ilike('%account%'),
                Job.title.ilike('%audit%'),
                Job.category.ilike('%finance%'),
                Job.category.ilike('%account%')
            ))
            reply = "✅ Here are Finance-related jobs:"
        else:
            q = q.filter(or_(
                Job.title.ilike(f'%{msg}%'),
                Job.category.ilike(f'%{msg}%'),
                Job.location.ilike(f'%{msg}%')
            ))
            reply = f"✅ Search results for: {msg}"

        jobs = q.order_by(Job.posted_date.desc()).limit(6).all()

        if not jobs:
            return jsonify({"reply": "❌ No matching jobs found.", "jobs": []})

        return jsonify({
            "reply": reply,
            "jobs": [{"id": j.id, "title": j.title, "location": j.location or "—", "category": j.category or "—"} for j in jobs]
        })

    except Exception as e:
        return jsonify({"reply": f"❌ Chatbot error: {str(e)}", "jobs": []}), 500




# ====================
# INITIALIZATION
# ====================

def init_db():
    with app.app_context():
        db.create_all()

        if not User.query.filter_by(email='admin@alsarouj.com').first():
            admin = User(
                email='admin@alsarouj.com',
                password_hash=generate_password_hash('admin123'),
                user_type='admin',
                full_name='Admin User'
            )
            db.session.add(admin)

        hr = User.query.filter_by(email='hr@alsarouj.com').first()
        if not hr:
            hr = User(
                email='hr@alsarouj.com',
                password_hash=generate_password_hash('hr123'),
                user_type='hr',
                full_name='HR Manager'
            )
            db.session.add(hr)
            db.session.flush()

        if Job.query.count() == 0:
            jobs_data = [
                {
                    'hr_user_id': hr.id,
                    'title': 'Software Engineer',
                    'category': 'Engineering',
                    'location': 'Muscat, Oman',
                    'employment_type': 'Full-time',
                    'experience_level': 'Mid-level',
                    'salary_min': 800,
                    'salary_max': 1200,
                    'description': 'Contribute to developing internal systems using the latest technologies.',
                    'deadline': date(2025, 1, 30),
                    'req_gender': 'Both',
                    'req_governorate': 'Muscat',
                    'req_education': 'Bachelor',
                    'req_major': 'Engineering',
                    'req_gpa_min': 2.5,
                    'req_experience_min': 1,
                },
                {
                    'hr_user_id': hr.id,
                    'title': 'HR Specialist',
                    'category': 'Human Resources',
                    'location': 'Muscat, Oman',
                    'employment_type': 'Full-time',
                    'experience_level': 'Entry-level',
                    'salary_min': 600,
                    'salary_max': 900,
                    'description': 'Manage recruitment processes and follow up with candidates.',
                    'deadline': date(2025, 2, 15),
                    'req_gender': 'Both',
                    'req_governorate': 'Muscat',
                    'req_education': 'Bachelor',
                    'req_major': 'Business/Management',
                    'req_gpa_min': 2.5,
                    'req_experience_min': 0,
                }
            ]
            for jd in jobs_data:
                db.session.add(Job(**jd))

        db.session.commit()
        print("Database initialized!")


if __name__ == '__main__':
    # IMPORTANT: If you changed columns (like hr_user_id), delete old recruitment.db and rerun.
    init_db()
    app.run(debug=True)
