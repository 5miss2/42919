from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import Vehicle, InspectionRecord, FaultReport, InspectionItem
from datetime import datetime, timedelta
from sqlalchemy import func, desc

main = Blueprint('main', __name__)

@main.route('/')
@login_required
def index():
    return redirect(url_for('main.dashboard'))

@main.route('/dashboard')
@login_required
def dashboard():
    total_vehicles = Vehicle.query.count()
    
    active_vehicles = Vehicle.query.filter_by(status='active').count()
    maintenance_vehicles = Vehicle.query.filter_by(status='maintenance').count()
    
    today = datetime.now().date()
    today_inspections = InspectionRecord.query.filter(
        func.date(InspectionRecord.inspection_date) == today
    ).count()
    
    overdue_vehicles = Vehicle.query.filter(
        Vehicle.next_inspection_date < today,
        Vehicle.status == 'active'
    ).count()
    
    warning_vehicles = Vehicle.query.filter(
        Vehicle.next_inspection_date >= today,
        Vehicle.next_inspection_date <= today + timedelta(days=3),
        Vehicle.status == 'active'
    ).count()
    
    pending_faults = FaultReport.query.filter_by(status='pending').count()
    processing_faults = FaultReport.query.filter_by(status='processing').count()
    
    recent_inspections = InspectionRecord.query.order_by(
        desc(InspectionRecord.inspection_date)
    ).limit(10).all()
    
    recent_faults = FaultReport.query.order_by(
        desc(FaultReport.report_time)
    ).limit(5).all()
    
    inspection_status_stats = db.session.query(
        InspectionRecord.overall_status,
        func.count(InspectionRecord.id).label('count')
    ).group_by(InspectionRecord.overall_status).all()
    
    fault_severity_stats = db.session.query(
        FaultReport.severity,
        func.count(FaultReport.id).label('count')
    ).group_by(FaultReport.severity).all()
    
    return render_template('dashboard.html',
                          total_vehicles=total_vehicles,
                          active_vehicles=active_vehicles,
                          maintenance_vehicles=maintenance_vehicles,
                          today_inspections=today_inspections,
                          overdue_vehicles=overdue_vehicles,
                          warning_vehicles=warning_vehicles,
                          pending_faults=pending_faults,
                          processing_faults=processing_faults,
                          recent_inspections=recent_inspections,
                          recent_faults=recent_faults,
                          inspection_status_stats=inspection_status_stats,
                          fault_severity_stats=fault_severity_stats)
