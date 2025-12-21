from flask import redirect, url_for, flash, jsonify
from flask_admin.base import Bootstrap4Theme
from flask_login import current_user, logout_user
from flask_admin import Admin, AdminIndexView, BaseView, expose
from models import Category, Service, User, Employee, Discount, UserRole, VAT, Invoice, InvoiceItem, Appointment, ServiceRecord, AppointmentStatus
from __init__ import app, db
from wtforms import SelectField, validators
from flask_admin.contrib.sqla import ModelView
from flask_admin.form import rules
from sqlalchemy import func, extract
from datetime import datetime, timedelta
from collections import defaultdict

# Custom AdminIndexView to restrict access to admin only
class SecureAdminIndexView(AdminIndexView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.ADMIN
    
    def inaccessible_callback(self, name, **kwargs):
        flash('Access denied. Admin role required.', 'error')
        return redirect(url_for('index'))
    
    @expose("/")
    def index(self):
        # Send admins straight to the dashboard instead of the default index
        return redirect(url_for('dashboard.index'))

# Base ModelView with admin-only access
class SecureModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.ADMIN
    
    def inaccessible_callback(self, name, **kwargs):
        flash('Access denied. Admin role required.', 'error')
        return redirect(url_for('index'))

class CategoryView(SecureModelView):
    column_list = ["id","name", "services"]
    column_searchable_list = ["name"]
    column_filters = ["name"]
    create_modal = True
    edit_modal = True
    can_view_details = True

class ServiceView(SecureModelView):
    column_list = ["id", "name", "category", "price", "duration", "description"]
    column_searchable_list = ["name", "description"]
    column_filters = ["name", "price", "cate_id"]
    column_labels = {
        'cate_id': 'Category',
        'name': 'Service Name',
        'price': 'Price',
        'duration': 'Duration',
        'description': 'Description',
        'image': 'Image URL'
    }
    form_columns = ["name", "description", "image", "price", "duration", "cate_id"]
    create_modal = True
    edit_modal = True
    can_view_details = True

class EmployeeView(SecureModelView):
    column_list = ["id", "name", "is_active", "max_bookings_per_day"]
    column_searchable_list = ["name"]
    column_filters = ["is_active"]
    column_labels = {
        'name': 'Employee Name',
        'is_active': 'Active',
        'max_bookings_per_day': 'Daily Booking Limit'
    }
    form_columns = ["name", "is_active", "max_bookings_per_day"]
    create_modal = True
    edit_modal = True
    can_view_details = True

class UserView(SecureModelView):
    column_list = ["id", "username", "role", "is_active", "created_at"]
    column_searchable_list = ["username"]
    column_filters = ["role", "is_active"]
    column_labels = {
        'username': 'Username',
        'role': 'Role',
        'is_active': 'Active',
        'created_at': 'Created At'
    }
    form_columns = ["username", "role", "is_active", "avatar"]
    form_args = {
        'role': {
            'choices': [(role.name, role.value) for role in UserRole]
        }
    }
    create_modal = True
    edit_modal = True
    can_view_details = True
    # Exclude password from form (password should be changed separately)
    form_excluded_columns = ['password', 'appointments', 'invoices', 'created_at', 'updated_at']

class VATView(SecureModelView):
    column_list = ["id", "percentage", "created_at", "updated_at"]
    column_labels = {
        'percentage': 'VAT Percentage (%)',
        'created_at': 'Created At',
        'updated_at': 'Updated At'
    }
    form_columns = ["percentage"]
    can_create = False  # Only one VAT record should exist
    can_delete = False
    can_view_details = True
    edit_modal = True
    # Ensure only one VAT record exists
    def on_model_change(self, form, model, is_created):
        if is_created:
            # If creating, check if one already exists
            existing = VAT.query.first()
            if existing:
                raise Exception("Only one VAT record can exist. Please edit the existing one.")

class DiscountView(SecureModelView):
    column_list = ["id", "max_percentage", "created_at", "updated_at"]
    column_labels = {
        'max_percentage': 'Maximum Discount Percentage (%)',
        'created_at': 'Created At',
        'updated_at': 'Updated At'
    }
    form_columns = ["max_percentage"]
    can_create = False  # Only one Discount record should exist
    can_delete = False
    can_view_details = True
    edit_modal = True
    # Ensure only one Discount record exists
    def on_model_change(self, form, model, is_created):
        if is_created:
            # If creating, check if one already exists
            existing = Discount.query.first()
            if existing:
                raise Exception("Only one Discount record can exist. Please edit the existing one.")

class AppointmentView(SecureModelView):
    column_list = ["id", "customer_name", "customer_phone", "service", "employee", "appointment_date", "appointment_time", "status", "created_at"]
    column_searchable_list = ["customer_name", "customer_phone"]
    column_filters = ["status", "appointment_date", "service_id", "employee_id"]
    column_labels = {
        'customer_id': 'Customer',
        'customer_name': 'Customer Name',
        'customer_phone': 'Phone',
        'service_id': 'Service',
        'service': 'Service',
        'employee_id': 'Employee',
        'employee': 'Employee',
        'appointment_date': 'Date',
        'appointment_time': 'Time',
        'status': 'Status',
        'notes': 'Notes',
        'created_by': 'Created By',
        'created_at': 'Created At'
    }
    form_columns = ["customer_id", "customer_name", "customer_phone", "service_id", "employee_id", "appointment_date", "appointment_time", "status", "notes", "created_by"]
    form_args = {
        'status': {
            'choices': [(status.name, status.value) for status in AppointmentStatus]
        }
    }
    create_modal = True
    edit_modal = True
    can_view_details = True

class ServiceRecordView(SecureModelView):
    column_list = ["id", "appointment", "service", "actual_duration", "price", "completed_at", "created_at"]
    column_searchable_list = ["notes", "customer_feedback"]
    column_filters = ["service_id", "appointment_id", "completed_at"]
    column_labels = {
        'appointment_id': 'Appointment',
        'appointment': 'Appointment',
        'service_id': 'Service',
        'service': 'Service',
        'actual_duration': 'Duration (minutes)',
        'notes': 'Notes',
        'customer_feedback': 'Customer Feedback',
        'price': 'Price',
        'completed_at': 'Completed At',
        'created_at': 'Created At'
    }
    form_columns = ["appointment_id", "service_id", "actual_duration", "notes", "customer_feedback", "price", "completed_at"]
    create_modal = True
    edit_modal = True
    can_view_details = True
    
    def on_model_change(self, form, model, is_created):
        """Validate actual_duration when creating or editing service records"""
        if model.actual_duration is not None:
            if model.actual_duration < 15 or model.actual_duration > 120:
                raise Exception('Actual duration must be between 15 and 120 minutes.')

class InvoiceView(SecureModelView):
    column_list = ["id", "invoice_number", "customer", "subtotal", "vat_percentage", "vat_amount", "discount_amount", "total_amount", "payment_method", "created_at"]
    column_searchable_list = ["invoice_number"]
    column_filters = ["customer_id", "payment_method", "created_at"]
    column_labels = {
        'customer_id': 'Customer',
        'customer': 'Customer Name',
        'invoice_number': 'Invoice Number',
        'subtotal': 'Subtotal',
        'vat_percentage': 'VAT %',
        'vat_amount': 'VAT Amount',
        'discount_amount': 'Discount',
        'total_amount': 'Total',
        'payment_method': 'Payment Method',
        'created_by': 'Created By',
        'created_at': 'Created At'
    }
    form_columns = ["customer_id", "invoice_number", "subtotal", "vat_percentage", "vat_amount", "discount_amount", "total_amount", "payment_method", "created_by"]
    create_modal = True
    edit_modal = True
    can_view_details = True
    
    @staticmethod
    def _format_customer(view, context, model, name):
        """Format customer to show username instead of object representation"""
        if model.customer:
            return model.customer.username
        return "N/A"
    
    column_formatters = {
        'customer': _format_customer
    }

class InvoiceItemView(SecureModelView):
    column_list = ["id", "invoice", "service", "service_name", "price", "discount_percentage", "discount_amount", "amount"]
    column_searchable_list = ["service_name"]
    column_filters = ["invoice_id", "service_id"]
    column_labels = {
        'invoice_id': 'Invoice',
        'invoice': 'Invoice',
        'service_id': 'Service',
        'service': 'Service',
        'service_name': 'Service Name',
        'price': 'Price',
        'discount_percentage': 'Discount %',
        'discount_amount': 'Discount Amount',
        'amount': 'Amount'
    }
    form_columns = ["invoice_id", "service_id", "service_name", "price", "discount_percentage", "discount_amount", "amount"]
    create_modal = True
    edit_modal = True
    can_view_details = True

class LogoutView(BaseView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.ADMIN
    
    def inaccessible_callback(self, name, **kwargs):
        flash('Access denied. Admin role required.', 'error')
        return redirect(url_for('index'))
    
    @expose("/")
    def index(self):
        logout_user()
        return redirect("/login")

class DashboardView(BaseView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.ADMIN
    
    def inaccessible_callback(self, name, **kwargs):
        flash('Access denied. Admin role required.', 'error')
        return redirect(url_for('index'))
    
    @expose("/")
    def index(self):
        return self.render('auth/admin.html')

# API endpoint for chart data
@app.route('/admin/api/chart-data')
def get_chart_data():
    """API endpoint to get revenue and service frequency data by month"""
    if not current_user.is_authenticated or current_user.role != UserRole.ADMIN:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Get all invoices grouped by month
    invoices = Invoice.query.order_by(Invoice.created_at).all()
    
    # Initialize data structures
    revenue_by_month = {}
    service_frequency_by_month = {}
    
    # Process invoices
    for invoice in invoices:
        # Extract year and month from created_at
        month_key = invoice.created_at.strftime('%Y-%m')
        month_label = invoice.created_at.strftime('%b %Y')
        
        # Add revenue
        if month_key not in revenue_by_month:
            revenue_by_month[month_key] = {
                'label': month_label,
                'revenue': 0
            }
        revenue_by_month[month_key]['revenue'] += invoice.total_amount
        
        # Count services from invoice items and track service names
        if month_key not in service_frequency_by_month:
            service_frequency_by_month[month_key] = {
                'label': month_label,
                'count': 0,
                'services': {}  # Dictionary to track service names and their counts
            }
        
        for item in invoice.invoice_items:
            service_frequency_by_month[month_key]['count'] += 1
            # Track service name and its frequency
            service_name = item.service_name
            if service_name not in service_frequency_by_month[month_key]['services']:
                service_frequency_by_month[month_key]['services'][service_name] = 0
            service_frequency_by_month[month_key]['services'][service_name] += 1
    
    # Convert to sorted lists for chart - combine all months from both dictionaries
    all_months = set(revenue_by_month.keys()) | set(service_frequency_by_month.keys())
    sorted_months = sorted(all_months)
    
    revenue_labels = []
    revenue_data = []
    service_labels = []
    service_data = []
    
    for month_key in sorted_months:
        # Get label from either dictionary
        month_label = None
        if month_key in revenue_by_month:
            month_label = revenue_by_month[month_key]['label']
        elif month_key in service_frequency_by_month:
            month_label = service_frequency_by_month[month_key]['label']
        
        # Add revenue data
        if month_key in revenue_by_month:
            revenue_labels.append(month_label)
            revenue_data.append(float(revenue_by_month[month_key]['revenue']))
        else:
            revenue_labels.append(month_label)
            revenue_data.append(0.0)
        
        # Add service frequency data
        if month_key in service_frequency_by_month:
            service_labels.append(month_label)
            service_data.append(service_frequency_by_month[month_key]['count'])
        else:
            service_labels.append(month_label)
            service_data.append(0)
    
    # Prepare service details by month for display
    service_details_by_month = {}
    for month_key in sorted_months:
        if month_key in service_frequency_by_month:
            month_data = service_frequency_by_month[month_key]
            month_label = month_data['label']
            service_details_by_month[month_label] = month_data['services']
    
    return jsonify({
        'revenue': {
            'labels': revenue_labels,
            'data': revenue_data
        },
        'service_frequency': {
            'labels': service_labels,
            'data': service_data
        },
        'service_details': service_details_by_month
    })

admin = Admin(app=app, name="Spa-Management", theme=Bootstrap4Theme(), index_view=SecureAdminIndexView())    
admin.add_view(DashboardView(name='Dashboard', endpoint='dashboard'))
admin.add_view(CategoryView(Category, db.session, name='Categories'))
admin.add_view(ServiceView(Service, db.session, name='Services'))
admin.add_view(EmployeeView(Employee, db.session, name='Employees'))
admin.add_view(UserView(User, db.session, name='Users'))
admin.add_view(AppointmentView(Appointment, db.session, name='Appointments'))
admin.add_view(ServiceRecordView(ServiceRecord, db.session, name='Service Records'))
admin.add_view(InvoiceView(Invoice, db.session, name='Invoices'))
admin.add_view(InvoiceItemView(InvoiceItem, db.session, name='Invoice Items'))
admin.add_view(VATView(VAT, db.session, name='VAT Settings'))
admin.add_view(DiscountView(Discount, db.session, name='Discount Settings'))
admin.add_view(LogoutView(name="Log out"))