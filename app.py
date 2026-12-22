from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import secrets

from config import Config
from database.db import db

app = Flask(__name__)
app.config.from_object(Config)

# NOTE: SQLALCHEMY_DATABASE_URI, SECRET_KEY, and SQLALCHEMY_TRACK_MODIFICATIONS
# all come from config.py now (with a safe absolute path to database/database.db).
# Do NOT re-set SQLALCHEMY_DATABASE_URI here again — that was causing path issues.

db.init_app(app)

# Import models AFTER db.init_app so tables register on the same db instance
from models.student import Student
from models.internship import Internship
from ml.allocation import run_allocation, reset_allocation

with app.app_context():
    db.create_all()  # creates tables if they don't already exist


@app.route('/')
def index():
    total_students = Student.query.filter_by(role='student').count()
    total_internships = Internship.query.count()
    allocated_count = Student.query.filter_by(role='student', is_allocated=True).count()

    if total_students > 0:
        match_rate = round((allocated_count / total_students) * 100)
    else:
        match_rate = 0

    return render_template(
        'index.html',
        total_students=total_students,
        total_internships=total_internships,
        match_rate=match_rate,
    )


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        institute = request.form.get('institute', '').strip()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        # Registration always creates a student account.
        # Admin accounts must be created separately (e.g. directly
        # in the database, or via a future admin-only creation flow), never
        # through public self-registration.
        role = 'student'
        agree = request.form.get('agree')

        name = f"{first_name} {last_name}".strip()

        # Basic validation — mirrors what the form's JS already checks,
        # but this is the version that actually matters since JS can be bypassed.
        if not first_name or not last_name or not email or not password:
            flash('First name, last name, email, and password are required.')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match.')
            return redirect(url_for('register'))

        if len(password) < 8:
            flash('Password must be at least 8 characters.')
            return redirect(url_for('register'))

        if not agree:
            flash('You must agree to the terms of use.')
            return redirect(url_for('register'))

        if Student.query.filter_by(email=email).first():
            flash('An account with this email already exists.')
            return redirect(url_for('register'))

        # Generate a simple sequential student_id like STU001, STU002...
        last_student = Student.query.order_by(Student.id.desc()).first()
        next_num = (last_student.id + 1) if last_student else 1
        student_id = f"STU{next_num:03d}"

        # NOTE: branch, cgpa, skills, interests, preferred_location are NOT
        # collected by this form yet — they default to empty/0 here.
        # TODO: build a "complete your profile" step after first login
        # so matching.py has real data to work with.
        new_student = Student(
            student_id=student_id,
            name=name,
            email=email,
            phone=phone,
            institute=institute,
            role=role,
            branch=None,
            cgpa=None,
            skills='',
            interests='',
            preferred_location=None,
            experience_months=0,
        )
        new_student.set_password(password)

        db.session.add(new_student)
        db.session.commit()

        flash('Registration successful. Please log in.')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        student = Student.query.filter_by(email=email).first()
        if student and student.check_password(password):
            session['student_id'] = student.id
            flash(f'Welcome back, {student.name}!')

            # Redirect based on the role stored in the DB, not the form's
            # role toggle — trusting the submitted role would let anyone
            # claim to be an admin just by clicking the toggle.
            if student.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('student_dashboard'))

        flash('Invalid email or password.')
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('student_id', None)
    flash('You have been logged out.')
    return redirect(url_for('login'))


@app.route('/forgot-password')
def forgot_password():
    return render_template('forgot_password.html')


@app.route('/student/dashboard')
def student_dashboard():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    student = Student.query.get(session['student_id'])
    if not student:
        session.pop('student_id', None)
        flash('Session expired. Please log in again.')
        return redirect(url_for('login'))

    return render_template('student_dashboard.html', student=student)


@app.route('/profile/complete', methods=['GET', 'POST'])
def complete_profile():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    student = Student.query.get(session['student_id'])
    if not student:
        session.pop('student_id', None)
        flash('Session expired. Please log in again.')
        return redirect(url_for('login'))

    if request.method == 'POST':
        branch = request.form.get('branch', '').strip()
        cgpa = request.form.get('cgpa', '').strip()
        skills = request.form.get('skills', '').strip()
        interests = request.form.get('interests', '').strip()
        preferred_location = request.form.get('preferred_location', '').strip()
        experience_months = request.form.get('experience_months', '0').strip()

        if not branch or not cgpa or not skills or not preferred_location:
            flash('Branch, CGPA, skills, and preferred location are required.')
            return redirect(url_for('complete_profile'))

        try:
            cgpa_value = float(cgpa)
            if not (0 <= cgpa_value <= 10):
                raise ValueError
        except ValueError:
            flash('CGPA must be a number between 0 and 10.')
            return redirect(url_for('complete_profile'))

        student.branch = branch
        student.cgpa = cgpa_value
        # Accept comma-separated input from the form, store as ';'-separated
        # to match the CSV format used elsewhere in the project.
        student.skills = skills.replace(',', ';')
        student.interests = interests.replace(',', ';') if interests else ''
        student.preferred_location = preferred_location
        student.experience_months = int(experience_months) if experience_months.isdigit() else 0

        db.session.commit()

        flash('Profile updated successfully.')
        return redirect(url_for('student_dashboard'))

    return render_template('complete_profile.html', student=student)


@app.route('/admin/dashboard')
def admin_dashboard():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    current_user = Student.query.get(session['student_id'])
    if not current_user or current_user.role != 'admin':
        flash('You do not have access to that page.')
        return redirect(url_for('student_dashboard'))

    all_students = Student.query.filter_by(role='student').all()
    all_internships = Internship.query.all()
    return render_template(
        'admin_dashboard.html',
        students=all_students,
        internships=all_internships,
    )


@app.route('/admin/run-allocation', methods=['POST'])
def run_allocation_route():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    current_user = Student.query.get(session['student_id'])
    if not current_user or current_user.role != 'admin':
        flash('You do not have access to do that.')
        return redirect(url_for('student_dashboard'))

    results = run_allocation()
    flash(f'Allocation complete. {len(results)} student(s) matched to internships.')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/reset-allocation', methods=['POST'])
def reset_allocation_route():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    current_user = Student.query.get(session['student_id'])
    if not current_user or current_user.role != 'admin':
        flash('You do not have access to do that.')
        return redirect(url_for('student_dashboard'))

    reset_allocation()
    flash('Previous allocation results have been cleared.')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/reset-password/<int:student_id>', methods=['POST'])
def admin_reset_password(student_id):
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    current_user = Student.query.get(session['student_id'])
    if not current_user or current_user.role != 'admin':
        flash('You do not have access to do that.')
        return redirect(url_for('student_dashboard'))

    target_student = Student.query.get_or_404(student_id)

    # Generates a short temporary password the admin can read off-screen
    # and share with the student directly (e.g. in person, or via a
    # separate trusted channel) — since there's no email system to send it.
    temp_password = secrets.token_urlsafe(6)
    target_student.set_password(temp_password)
    db.session.commit()

    flash(f'Password for {target_student.name} ({target_student.email}) reset to: {temp_password}')
    return redirect(url_for('admin_dashboard'))


@app.route('/internships')
def internships():
    all_internships = Internship.query.all()
    return render_template('internships.html', internships=all_internships)


@app.route('/internships/<internship_id>')
def internship_details(internship_id):
    internship = Internship.query.filter_by(internship_id=internship_id).first_or_404()
    return render_template('internship_details.html', internship=internship)


@app.route('/allocation-results')
def allocation_results():
    if 'student_id' not in session:
        flash('Please log in first.')
        return redirect(url_for('login'))

    allocated_students = Student.query.filter_by(is_allocated=True, role='student').all()

    # Pair each student with their matched internship object so the
    # template doesn't need to do its own lookups.
    results = []
    for student in allocated_students:
        internship = Internship.query.filter_by(
            internship_id=student.allocated_internship_id
        ).first()
        results.append({"student": student, "internship": internship})

    return render_template('allocation_results.html', results=results)


if __name__ == '__main__':
    app.run(debug=True)
