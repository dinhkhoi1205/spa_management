from flask import render_template, request, url_for, redirect, flash
import math
import dao
import admin  # Import admin to register Flask-Admin routes
from flask_bcrypt import Bcrypt
from flask_login import login_manager, login_user, LoginManager, login_required, logout_user, current_user
from __init__ import app
from __init__ import db
from models import User, Discount, UserRole, Appointment, Employee, AppointmentStatus, Service, ServiceRecord, Invoice
from datetime import datetime, date, time
from types import SimpleNamespace


# initialize bcrypt
bcrypt = Bcrypt(app)

# Loggin session
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@app.route('/')
def index():
    cate_id = request.args.get('cate_id')
    page = int(request.args.get('page', 1))
    services = dao.load_service(cate_id=cate_id, page=page)
    total = dao.count_services(cate_id=cate_id) 
    page_size = app.config['PAGE_SIZE']
    pages = max(1, math.ceil(total / page_size)) 

    categories = dao.load_categories()
    current_category = None
    if cate_id:
        try:
            cid = int(cate_id)
            current_category = next((c for c in categories if c.id == cid), None)
        except ValueError:
            pass

    return render_template(
        'home.html',            
        services=services,
        cate_id=cate_id,
        pages=pages,
        current_page=page,
        current_category=current_category
    )

@app.route('/service/<int:service_id>')
def service_detail(service_id):
    service = dao.get_service_by_id(service_id)
    return render_template('service-details.html', service=service)

@app.route('/book/<int:service_id>', methods=['GET', 'POST'])
@login_required
def book_service(service_id):
    service = dao.get_service_by_id(service_id)
    if not service:
        flash('Service not found.', 'error')
        return redirect(url_for('index'))

    submitted = False
    booking_data = None

    if request.method == 'POST':
        fullname = request.form.get('fullname', '').strip()
        phone = request.form.get('phone', '').strip()
        date_str = request.form.get('date', '').strip()
        time_str = request.form.get('time', '').strip()
        notes = (request.form.get('notes') or '').strip() or None

        if not fullname or not phone:
            flash('Full name and phone number are required.', 'error')
        elif not date_str or not time_str:
            flash('Date and time are required.', 'error')
        else:
            customer_id = current_user.id if current_user.is_authenticated else None
            created_by = current_user.username if current_user.is_authenticated else 'Guest'
            
            success, appointment, error_msg = dao.create_customer_appointment(
                service_id=service_id,
                fullname=fullname,
                phone=phone,
                date_str=date_str,
                time_str=time_str,
                notes=notes,
                customer_id=customer_id,
                created_by=created_by
            )
            
            if success:
                submitted = True
                booking_data = SimpleNamespace(
                    fullname=fullname,
                    phone=phone,
                    date=date_str,
                    time=time_str,
                    notes=notes
                )
            else:
                flash(error_msg, 'error')

    return render_template(
        'appointment-form.html',
        service=service,
        submitted=submitted,
        booking_data=booking_data
    )

@app.context_processor
def common_data():
    categories = dao.load_categories()
    return {'categories': categories}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))

        user = User.query.filter_by(username=username).first()
        if not user or not bcrypt.check_password_hash(user.password, password):
            return render_template("auth/login.html", error="Invalid username or password")

        login_user(user, remember=remember)
        
        # Redirect based on role
        if user.role == UserRole.ADMIN:
            return redirect('/admin')
        elif user.role == UserRole.RECEPTIONIST:
            return redirect(url_for('receptionist'))
        elif user.role == UserRole.TECHNICIAN:
            return redirect(url_for('technician'))
        elif user.role == UserRole.CASHIER:
            return redirect(url_for('cashier'))
        return redirect(url_for('index'))

    return render_template("auth/login.html")

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if not username or not password:
            return render_template("auth/register.html", error="Username and password are required")

        if password != confirm_password:
            return render_template("auth/register.html", error="Passwords do not match")

        # check if username already exists
        existing = User.query.filter_by(username=username).first()
        if existing:
            return render_template("auth/register.html", error="Username already taken")

        # hash password and create user
        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(
            username=username,
            password=password_hash
        )
        db.session.add(user)
        db.session.commit()

        return redirect(url_for('login'))

    return render_template("auth/register.html")

@app.route('/receptionist', methods=['GET', 'POST'])
@login_required
def receptionist():
    # Check if user is receptionist
    if current_user.role != UserRole.RECEPTIONIST:
        flash('Access denied. Receptionist role required.', 'error')
        return redirect(url_for('index'))
    
    # Handle POST requests (either create appointment or assign employee)
    if request.method == 'POST':
        # Check if this is a new appointment creation
        action = request.form.get('action')
        
        if action == 'create':
            # Create new appointment
            customer_name = request.form.get('customer_name', '').strip()
            customer_phone = request.form.get('customer_phone', '').strip()
            service_id = request.form.get('service_id')
            employee_id = request.form.get('employee_id') or None
            date_str = request.form.get('appointment_date', '').strip()
            time_str = request.form.get('appointment_time', '').strip()
            status_str = request.form.get('status', '').strip()
            notes = (request.form.get('notes') or '').strip() or None
            
            # Validate required fields
            if not customer_name or not customer_phone:
                flash('Full name and phone number are required.', 'error')
            elif not service_id or not date_str or not time_str:
                flash('Service, date, and time are required.', 'error')
            else:
                try:
                    appointment_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    appointment_time = datetime.strptime(time_str, '%H:%M').time()
                    
                    success, appointment, error_msg = dao.create_receptionist_appointment(
                        customer_name=customer_name,
                        customer_phone=customer_phone,
                        service_id=service_id,
                        appointment_date=appointment_date,
                        appointment_time=appointment_time,
                        status_str=status_str,
                        employee_id=employee_id,
                        notes=notes,
                        created_by=current_user.username
                    )
                    
                    if success:
                        flash(f'Appointment created successfully for {customer_name}.', 'success')
                    else:
                        flash(error_msg, 'error')
                        
                except ValueError:
                    flash('Invalid date or time format. Use YYYY-MM-DD for date and HH:MM for time.', 'error')
        
        # Handle status update
        elif action == 'update_status':
            appointment_id = request.form.get('appointment_id')
            status_str = request.form.get('status', '').strip()
            
            if appointment_id and status_str:
                success, error_msg = dao.update_appointment_status(
                    appointment_id=appointment_id,
                    status_str=status_str,
                    created_by=current_user.username
                )
                
                if success:
                    status = AppointmentStatus[status_str]
                    flash(f'Appointment status updated to {status.value}.', 'success')
                else:
                    flash(error_msg, 'error')
        
        # Handle employee assignment
        elif request.form.get('appointment_id') and request.form.get('employee_id'):
            appointment_id = request.form.get('appointment_id')
            employee_id = request.form.get('employee_id')
            
            success, error_msg = dao.assign_employee_to_appointment(
                appointment_id=appointment_id,
                employee_id=employee_id,
                created_by=current_user.username
            )
            
            if success:
                employee = Employee.query.get(employee_id)
                flash(f'Employee {employee.name} assigned successfully.', 'success')
            else:
                flash(error_msg, 'error')
    
    # Load data for template with pagination
    page = int(request.args.get('page', 1))
    appointments = dao.load_Appointment(page=page)
    total = dao.count_appointments()
    page_size = app.config['PAGE_SIZE']
    pages = max(1, math.ceil(total / page_size))
    
    employees = Employee.query.filter_by(is_active=True).all()
    services = Service.query.all()
    status_options = [(status.name, status.value) for status in AppointmentStatus]
    
    return render_template('receptionist/receptionist.html', 
                         appointments=appointments, 
                         employees=employees,
                         services=services,
                         status_options=status_options,
                         pages=pages,
                         current_page=page)

@app.route('/technician', methods=['GET', 'POST'])
@login_required
def technician():
    # Check if user is technician
    if current_user.role != UserRole.TECHNICIAN:
        flash('Access denied. Technician role required.', 'error')
        return redirect(url_for('index'))
    
    # Handle POST requests (create service record)
    if request.method == 'POST':
        appointment_id = request.form.get('appointment_id')
        actual_duration = request.form.get('actual_duration')
        price_input = request.form.get('price')
        notes = (request.form.get('notes') or '').strip() or None
        customer_feedback = (request.form.get('customer_feedback') or '').strip() or None
        
        if not appointment_id:
            flash('Appointment ID is required.', 'error')
        else:
            success, service_record, error_msg = dao.create_service_record(
                appointment_id=appointment_id,
                actual_duration=actual_duration,
                price=price_input,
                notes=notes,
                customer_feedback=customer_feedback
            )
            
            if success:
                flash('Service record created successfully. Appointment marked as completed.', 'success')
            else:
                flash(error_msg, 'error')
    
    # Load confirmed appointments for technician with pagination
    page = int(request.args.get('page', 1))
    appointments = dao.load_confirmed_appointments(page=page)
    total = dao.count_confirmed_appointments()
    page_size = app.config['PAGE_SIZE']
    pages = max(1, math.ceil(total / page_size))
    
    return render_template('technical/technician.html', 
                         appointments=appointments,
                         pages=pages,
                         current_page=page)

@app.route('/cashier', methods=['GET', 'POST'])
@login_required
def cashier():
    # Check if user is cashier
    if current_user.role != UserRole.CASHIER:
        flash('Access denied. Cashier role required.', 'error')
        return redirect(url_for('index'))
    
    # Handle POST requests (create invoice)
    if request.method == 'POST':
        appointment_id = request.form.get('appointment_id')
        vat_percentage = request.form.get('vat_percentage')
        discount_percentage = request.form.get('discount_percentage')
        discount_amount = request.form.get('discount_amount')
        payment_method = request.form.get('payment_method', '').strip() or None
        
        if not appointment_id:
            flash('Appointment ID is required.', 'error')
        else:
            # Get default VAT and Discount settings
            vat_settings = dao.get_vat_settings()
            discount_settings = dao.get_discount_settings()
            
            # Use provided VAT or None (will use default)
            vat_pct = float(vat_percentage) if vat_percentage and vat_percentage.strip() else None
            discount_pct = float(discount_percentage) if discount_percentage and discount_percentage.strip() else None
            discount_amt = float(discount_amount) if discount_amount and discount_amount.strip() else None
            
            success, invoice, error_msg = dao.create_invoice_from_appointment(
                appointment_id=appointment_id,
                vat_percentage=vat_pct,
                discount_percentage=discount_pct,
                discount_amount=discount_amt,
                payment_method=payment_method,
                created_by=current_user.username
            )
            
            if success:
                flash(f'Invoice {invoice.invoice_number} created successfully!', 'success')
            else:
                flash(error_msg, 'error')
    
    # Load completed appointments for cashier with pagination
    page = int(request.args.get('page', 1))
    appointments = dao.load_completed_appointments(page=page)
    total = dao.count_completed_appointments()
    page_size = app.config['PAGE_SIZE']
    pages = max(1, math.ceil(total / page_size))
    
    vat_settings = dao.get_vat_settings()
    discount_settings = dao.get_discount_settings()
    
    return render_template('cashier/cashier.html', 
                         appointments=appointments,
                         vat_settings=vat_settings,
                         discount_settings=discount_settings,
                         pages=pages,
                         current_page=page)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

if __name__ == '__main__':  
    app.run(debug=True)
