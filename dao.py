from __init__ import app, db
from models import Category, Service, Appointment, AppointmentStatus, Employee, ServiceRecord, Invoice, InvoiceItem, VAT, Discount
from datetime import datetime

def load_categories():
    return Category.query.all()

def count_services(cate_id=None):
    query = Service.query
    if cate_id:
        query = query.filter(Service.cate_id.__eq__(int(cate_id)))
    return query.count()

def load_service(cate_id = None, page=None):
    query = Service.query

    if cate_id:
        query = query.filter(Service.cate_id.__eq__(int(cate_id)))
    if page:
        page_size = app.config['PAGE_SIZE']
        offset = (int(page) - 1) * page_size
        query = query.slice(offset, offset + page_size)
        
    return query.all()

def get_service_by_id(service_id):
    return Service.query.get(service_id)

def count_appointments(status=None):
    """Count total appointments, optionally filtered by status"""
    query = Appointment.query
    if status:
        query = query.filter(Appointment.status == status)
    return query.count()

def load_Appointment(status=None, page=None):
    query = Appointment.query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
    if status:
        query = query.filter(Appointment.status == status)
    if page:
        page_size = app.config['PAGE_SIZE']
        offset = (int(page) - 1) * page_size
        query = query.slice(offset, offset + page_size)
    return query.all()

def count_confirmed_appointments():
    """Count appointments with CONFIRMED status"""
    return Appointment.query.filter(
        Appointment.status == AppointmentStatus.CONFIRMED
    ).count()

def load_confirmed_appointments(page=None):
    """Load appointments with CONFIRMED status, ordered by date and time"""
    query = Appointment.query.filter(
        Appointment.status == AppointmentStatus.CONFIRMED
    ).order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
    if page:
        page_size = app.config['PAGE_SIZE']
        offset = (int(page) - 1) * page_size
        query = query.slice(offset, offset + page_size)
    return query.all()

def create_customer_appointment(service_id, fullname, phone, date_str, time_str, notes=None, customer_id=None, created_by='Guest'):
    """
    Create an appointment for a customer booking a service.
    Returns (success: bool, appointment: Appointment or None, error_message: str or None)
    """
    try:
        # Validate service exists
        service = Service.query.get(service_id)
        if not service:
            return False, None, 'Service not found.'
        
        # Parse date and time
        appointment_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        appointment_time = datetime.strptime(time_str, '%H:%M').time()
        
        # Get first available active employee
        employee = Employee.query.filter_by(is_active=True).first()
        if not employee:
            return False, None, 'No employee available at the moment.'
        
        # Create appointment
        appointment = Appointment(
            customer_id=customer_id,
            customer_name=fullname,
            customer_phone=phone,
            service_id=service.id,
            employee_id=employee.id,
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            notes=notes,
            created_by=created_by
        )
        
        db.session.add(appointment)
        db.session.commit()
        return True, appointment, None
        
    except ValueError:
        return False, None, 'Invalid date or time format.'
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to create customer appointment: %s", exc)
        return False, None, 'Failed to book appointment. Please try again.'

def create_receptionist_appointment(customer_name, customer_phone, service_id, appointment_date, appointment_time, 
                                    status_str=None, employee_id=None, notes=None, created_by=None):
    """
    Create an appointment by receptionist.
    Returns (success: bool, appointment: Appointment or None, error_message: str or None)
    """
    try:
        # Validate service exists
        service = Service.query.get(int(service_id))
        if not service:
            return False, None, 'Service not found.'
        
        # Get status from enum
        try:
            status = AppointmentStatus[status_str] if status_str else AppointmentStatus.PENDING
        except (KeyError, ValueError):
            status = AppointmentStatus.PENDING
        
        # If employee is provided, validate it
        if employee_id:
            employee = Employee.query.get(int(employee_id))
            if not employee:
                return False, None, 'Employee not found.'
            if not employee.is_active:
                return False, None, 'Employee is not active.'
            
            # Check max bookings for employee on this date
            bookings_count = Appointment.query.filter(
                Appointment.employee_id == employee.id,
                Appointment.appointment_date == appointment_date,
                Appointment.status != AppointmentStatus.CANCELLED
            ).count()
            
            if bookings_count >= employee.max_bookings_per_day:
                return False, None, f'Employee {employee.name} has reached the maximum bookings ({employee.max_bookings_per_day}) for {appointment_date}. Please select another employee.'
            
            # Create appointment with employee
            appointment = Appointment(
                customer_id=None,
                customer_name=customer_name,
                customer_phone=customer_phone,
                service_id=service.id,
                employee_id=employee.id,
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                status=status,
                notes=notes,
                created_by=created_by
            )
        else:
            # Create appointment without employee (can be assigned later)
            appointment = Appointment(
                customer_id=None,
                customer_name=customer_name,
                customer_phone=customer_phone,
                service_id=service.id,
                employee_id=None,
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                status=status,
                notes=notes,
                created_by=created_by
            )
        
        db.session.add(appointment)
        db.session.commit()
        return True, appointment, None
        
    except ValueError:
        return False, None, 'Invalid date or time format. Use YYYY-MM-DD for date and HH:MM for time.'
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to create receptionist appointment: %s", exc)
        return False, None, 'Failed to create appointment. Please try again.'

def assign_employee_to_appointment(appointment_id, employee_id, created_by=None):
    """
    Assign an employee to an appointment and confirm it.
    Returns (success: bool, error_message: str or None)
    """
    try:
        appointment = Appointment.query.get(appointment_id)
        employee = Employee.query.get(employee_id)
        
        if not appointment:
            return False, 'Appointment not found.'
        if not employee:
            return False, 'Employee not found.'
        if not employee.is_active:
            return False, 'Employee is not active.'
        
        # Check if employee has reached max bookings for the appointment date
        bookings_count = Appointment.query.filter(
            Appointment.employee_id == employee.id,
            Appointment.appointment_date == appointment.appointment_date,
            Appointment.status != AppointmentStatus.CANCELLED,
            Appointment.id != appointment.id  # Exclude current appointment
        ).count()
        
        if bookings_count >= employee.max_bookings_per_day:
            return False, f'Employee {employee.name} has reached the maximum bookings ({employee.max_bookings_per_day}) for {appointment.appointment_date}. Please select another employee.'
        
        # Assign employee and confirm appointment
        appointment.employee_id = employee.id
        appointment.status = AppointmentStatus.CONFIRMED
        if created_by:
            appointment.created_by = created_by
        
        db.session.commit()
        return True, None
        
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to assign employee: %s", exc)
        return False, 'Failed to assign employee. Please try again.'

def update_appointment_status(appointment_id, status_str, created_by=None):
    """
    Update the status of an appointment.
    Returns (success: bool, error_message: str or None)
    """
    try:
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return False, 'Appointment not found.'
        
        status = AppointmentStatus[status_str]
        appointment.status = status
        if created_by:
            appointment.created_by = created_by
        
        db.session.commit()
        return True, None
        
    except (KeyError, ValueError):
        return False, 'Invalid status selected.'
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to update status: %s", exc)
        return False, 'Failed to update status. Please try again.'

def create_service_record(appointment_id, actual_duration=None, price=None, notes=None, customer_feedback=None):
    """
    Create a service record for a confirmed appointment.
    Returns (success: bool, service_record: ServiceRecord or None, error_message: str or None)
    """
    try:
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return False, None, 'Appointment not found.'
        
        if appointment.status != AppointmentStatus.CONFIRMED:
            return False, None, 'Only confirmed appointments can have service records created.'
        
        # Check if service record already exists
        if appointment.service_record:
            return False, None, 'Service record already exists for this appointment.'
        
        # Use service price if price not provided
        final_price = float(price) if price else appointment.service.price
        
        # Create service record
        service_record = ServiceRecord(
            appointment_id=appointment.id,
            service_id=appointment.service_id,
            actual_duration=int(actual_duration) if actual_duration else None,
            price=final_price,
            notes=notes,
            customer_feedback=customer_feedback
        )
        
        db.session.add(service_record)
        
        # Update appointment status to COMPLETED
        appointment.status = AppointmentStatus.COMPLETED
        
        db.session.commit()
        return True, service_record, None
        
    except ValueError:
        return False, None, 'Invalid duration or price format. Please enter numeric values.'
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to create service record: %s", exc)
        return False, None, 'Failed to create service record. Please try again.'

def count_completed_appointments():
    """Count appointments with COMPLETED status that have service records and customer_id, and haven't been invoiced yet"""
    from sqlalchemy import not_
    
    # Get list of appointment IDs that already have invoices
    invoiced_appointment_ids = db.session.query(InvoiceItem.appointment_id).filter(
        InvoiceItem.appointment_id != None
    ).distinct().all()
    invoiced_ids = [row[0] for row in invoiced_appointment_ids]
    
    query = Appointment.query.filter(
        Appointment.status == AppointmentStatus.COMPLETED
    ).filter(
        Appointment.service_record != None
    ).filter(
        Appointment.customer_id != None
    )
    
    # Exclude appointments that already have invoices
    if invoiced_ids:
        query = query.filter(~Appointment.id.in_(invoiced_ids))
    
    return query.count()

def load_completed_appointments(page=None):
    """Load appointments with COMPLETED status that have service records and customer_id, and haven't been invoiced yet, ordered by date and time"""
    from sqlalchemy import not_
    
    # Get list of appointment IDs that already have invoices
    invoiced_appointment_ids = db.session.query(InvoiceItem.appointment_id).filter(
        InvoiceItem.appointment_id != None
    ).distinct().all()
    invoiced_ids = [row[0] for row in invoiced_appointment_ids]
    
    query = Appointment.query.filter(
        Appointment.status == AppointmentStatus.COMPLETED
    ).filter(
        Appointment.service_record != None
    ).filter(
        Appointment.customer_id != None
    )
    
    # Exclude appointments that already have invoices
    if invoiced_ids:
        query = query.filter(~Appointment.id.in_(invoiced_ids))
    
    query = query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
    
    if page:
        page_size = app.config['PAGE_SIZE']
        offset = (int(page) - 1) * page_size
        query = query.slice(offset, offset + page_size)
    
    return query.all()

def get_vat_settings():
    """Get current VAT percentage, create default if not exists"""
    vat = VAT.query.first()
    if not vat:
        vat = VAT(percentage=10.0)
        db.session.add(vat)
        db.session.commit()
    return vat

def get_discount_settings():
    """Get current Discount max percentage, create default if not exists"""
    discount = Discount.query.first()
    if not discount:
        discount = Discount(max_percentage=20.0)
        db.session.add(discount)
        db.session.commit()
    return discount

def generate_invoice_number():
    """Generate unique invoice number"""
    from datetime import datetime
    prefix = "INV"
    date_str = datetime.now().strftime("%Y%m%d")
    last_invoice = Invoice.query.filter(Invoice.invoice_number.like(f"{prefix}{date_str}%")).order_by(Invoice.invoice_number.desc()).first()
    
    if last_invoice:
        try:
            last_num = int(last_invoice.invoice_number[-4:])
            new_num = last_num + 1
        except ValueError:
            new_num = 1
    else:
        new_num = 1
    
    return f"{prefix}{date_str}{new_num:04d}"

def create_invoice_from_appointment(appointment_id, vat_percentage=None, discount_percentage=None, discount_amount=None, payment_method=None, created_by=None):
    """
    Create an invoice from a completed appointment.
    Returns (success: bool, invoice: Invoice or None, error_message: str or None)
    """
    try:
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return False, None, 'Appointment not found.'
        
        if appointment.status != AppointmentStatus.COMPLETED:
            return False, None, 'Only completed appointments can be invoiced.'
        
        if not appointment.service_record:
            return False, None, 'Service record not found for this appointment. Cannot create invoice.'
        
        # Check if invoice already exists for this appointment
        # (We can check via service_record if needed, but for now we'll allow multiple invoices)
        
        # Get VAT and Discount settings
        vat_settings = get_vat_settings()
        discount_settings = get_discount_settings()
        
        # Use provided VAT or default
        final_vat_percentage = float(vat_percentage) if vat_percentage is not None else vat_settings.percentage
        
        # Get service price from service record
        service_price = appointment.service_record.price
        
        # Calculate discount
        final_discount_amount = 0.0
        if discount_percentage is not None:
            discount_pct = float(discount_percentage)
            # Ensure discount doesn't exceed max
            if discount_pct > discount_settings.max_percentage:
                discount_pct = discount_settings.max_percentage
            final_discount_amount = service_price * (discount_pct / 100.0)
        elif discount_amount is not None:
            final_discount_amount = float(discount_amount)
            # Ensure discount doesn't exceed max percentage
            max_discount = service_price * (discount_settings.max_percentage / 100.0)
            if final_discount_amount > max_discount:
                final_discount_amount = max_discount
        
        # Calculate subtotal (after discount)
        subtotal = service_price - final_discount_amount
        
        # Calculate VAT amount
        vat_amount = subtotal * (final_vat_percentage / 100.0)
        
        # Calculate total
        total_amount = subtotal + vat_amount
        
        # Get customer_id (should already be validated by load_completed_appointments)
        customer_id = appointment.customer_id
        if not customer_id:
            return False, None, 'Appointment must have a registered customer to create invoice.'
        
        # Generate invoice number
        invoice_number = generate_invoice_number()
        
        # Create invoice
        invoice = Invoice(
            customer_id=customer_id,
            invoice_number=invoice_number,
            subtotal=subtotal,
            vat_percentage=final_vat_percentage,
            vat_amount=vat_amount,
            discount_amount=final_discount_amount,
            total_amount=total_amount,
            payment_method=payment_method,
            created_by=created_by
        )
        
        db.session.add(invoice)
        db.session.flush()  # Get invoice.id
        
        # Create invoice item
        discount_pct_for_item = (final_discount_amount / service_price * 100.0) if service_price > 0 else 0.0
        invoice_item = InvoiceItem(
            invoice_id=invoice.id,
            appointment_id=appointment.id,
            service_id=appointment.service_id,
            service_name=appointment.service.name,
            price=service_price,
            discount_percentage=discount_pct_for_item,
            discount_amount=final_discount_amount,
            amount=subtotal
        )
        
        db.session.add(invoice_item)
        db.session.commit()
        
        return True, invoice, None
        
    except ValueError as e:
        return False, None, f'Invalid numeric value: {str(e)}'
    except Exception as exc:
        db.session.rollback()
        app.logger.exception("Failed to create invoice: %s", exc)
        return False, None, 'Failed to create invoice. Please try again.'