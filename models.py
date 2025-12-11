import json
from enum import Enum as PyEnum
from __init__ import db, app
from sqlalchemy import Column, Date, Integer, String, Text, Float, ForeignKey, Time, DateTime, Boolean, Enum
from datetime import datetime
from sqlalchemy.orm import relationship, validates
from flask_login import UserMixin

class AppointmentStatus(PyEnum):
    PENDING = "Pending"
    CONFIRMED = "Confirm"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"

class UserRole(PyEnum):
    CUSTOMER = "Customer"
    ADMIN = "Admin"
    RECEPTIONIST = "Receptionist"
    TECHNICIAN = "Technician"
    CASHIER = "Cashier"

# Base model
class Base(db.Model):
    __abstract__ = True
    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

# User model
class User(Base, UserMixin):
    __tablename__ = 'users'
    username = Column(String(50), nullable=False, unique=True)
    password = Column(String(255), nullable=False)
    avatar = Column(String(255), default="https://www.gravatar.com/avatar/?d=mp")
    role = Column(Enum(UserRole), nullable=False, default=UserRole.CUSTOMER)
    is_active = Column(Boolean, default=True, nullable=False)

    appointments = relationship('Appointment', foreign_keys='Appointment.customer_id', backref='customer', lazy=True)
    invoices = relationship('Invoice', backref='customer', lazy=True)
 
    def __str__(self):
        return f'<User {self.username} - {self.role.value}>'

# Service management model
class Category(Base):
    __tablename__ = 'categories'
    name = Column(String(255), nullable=False, unique=True)
    services = relationship('Service', backref='category', lazy=True)

    def __str__(self):
        return self.name

class Service(Base):
    __tablename__ = 'services'
    name = Column(String(255), nullable=False) 
    description = Column(Text, nullable=True)
    image = Column(String(255), nullable=True, default='https://images.unsplash.com/photo-1544161515-4ab6ce6db874?w=800')
    price = Column(Float, nullable=False)
    duration = Column(String(50), nullable=False)
    cate_id = Column(Integer, ForeignKey('categories.id'), nullable=False)
    # Relationships
    appointments = relationship('Appointment', backref='service', lazy=True)
    service_records = relationship('ServiceRecord', backref='service', lazy=True)
    invoice_items = relationship('InvoiceItem', backref='service', lazy=True)
 
    
    def __str__(self):
        return self.name

# EMPLOYEE MANAGEMENT
class Employee(Base):
    __tablename__ = 'employees'
    name = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    max_bookings_per_day = Column(Integer, default=5, nullable=False, comment="Maximum bookings per day")
    # Relationships
    appointments = db.relationship('Appointment', backref='employee', lazy=True)
    
    def __str__(self):
        return self.name
    
# APPOINTMENT MANAGEMENT (Task 1) 
class Appointment(Base):
    __tablename__ = 'appointments'
    
    customer_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    customer_name = Column(String(100), nullable=False)
    customer_phone = Column(String(15), nullable=False)
    service_id = Column(Integer, ForeignKey('services.id'), nullable=False)
    employee_id = Column(Integer, ForeignKey('employees.id'), nullable=True)
    appointment_date = Column(Date, nullable=False)
    appointment_time = Column(Time, nullable=False)
    status = Column(Enum(AppointmentStatus), default=AppointmentStatus.PENDING)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))  # Receptionist created
    
    # Relationship
    service_record = relationship('ServiceRecord', backref='appointment', uselist=False)
    
    def __repr__(self):
        return f'<Appointment {self.id} - {self.appointment_date} {self.appointment_time}>'

# SERVICE RECORD (Task 2) - Created by Technician
class ServiceRecord(Base):
    __tablename__ = 'service_records'

    appointment_id = Column(Integer, ForeignKey('appointments.id'), nullable=False)
    service_id = Column(Integer, ForeignKey('services.id'), nullable=False)
    actual_duration = Column(Integer)  
    notes = Column(Text) 
    customer_feedback = Column(Text) 
    price = Column(Float, nullable=False)
    completed_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ServiceRecord {self.id} - Appointment {self.appointment_id}>'

# INVOICE (Task 3) 
class Invoice(Base):
    __tablename__ = 'invoices'
    customer_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    invoice_number = Column(String(20), unique=True, nullable=False)
    subtotal = Column(Float, nullable=False)  
    vat_percentage = Column(Float, nullable=False)  
    vat_amount = Column(Float, nullable=False) 
    discount_amount = Column(Float, default=0)  
    total_amount = Column(Float, nullable=False)  
    payment_method = Column(String(50))  
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))  
    # Relationships
    invoice_items = relationship('InvoiceItem', backref='invoice', lazy=True, cascade='all, delete-orphan')
    
    def __str__(self):
        return f'<Invoice {self.invoice_number}>'

class InvoiceItem(Base):
    __tablename__ = 'invoice_items'
    
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=True)
    service_id = db.Column(db.Integer, db.ForeignKey('services.id'), nullable=False)
    service_name = db.Column(db.String(100), nullable=False)  
    price = db.Column(db.Float, nullable=False) 
    discount_percentage = db.Column(db.Float, default=0)  
    discount_amount = db.Column(db.Float, default=0)  
    amount = db.Column(db.Float, nullable=False) 
    
    def __str__(self):
        return f'<InvoiceItem {self.id} - {self.service_name}>'

# VAT
class VAT(Base):
    __tablename__ = 'vats'
    percentage = Column(Float, nullable=False, default=10.0)

    def __repr__(self):
        return f'<VAT {self.percentage}%>'
# DISCOUNT
class Discount(Base):
    __tablename__ = 'discounts'
    max_percentage = Column(Float, nullable=False, default=20.0)

    def __repr__(self):
        return f'<Discount max {self.max_percentage}%>'

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # if Category.query.count() == 0:
        #     c1 = Category(name='Massage Therapy')
        #     c2 = Category(name='Facial Treatments')
        #     c3 = Category(name='Body Treatments')
            
        #     db.session.add_all([c1, c2, c3])
        #     db.session.commit()

        # if Service.query.count() == 0:
        #     with open('data/service.json', encoding='utf-8') as f:
        #         services = json.load(f)
                
        #         for item in services:                  
        #             service = Service(**item)
        #             db.session.add(service)
                
        #         db.session.commit()
                # Create admin user if not exists
        # if User.query.filter_by(username='admin').first() is None:
        #     from werkzeug.security import generate_password_hash
        #     admin_user = User(
        #         username='admin',
        #         password=generate_password_hash('admin123'), 
        #         is_admin=1
        #     )
        #     db.session.add(admin_user)
        #     db.session.commit()