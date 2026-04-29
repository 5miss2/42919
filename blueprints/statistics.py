from flask import Blueprint, render_template, request
from flask_login import login_required, current_user
from extensions import db
from models import Vehicle, InspectionRecord, InspectionDetail, FaultReport, InspectionItem, User
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_
import json

statistics = Blueprint('statistics', __name__)

@statistics.route('/')
@login_required
def index():
    return render_template('statistics/index.html')

@statistics.route('/inspection')
@login_required
def inspection_stats():
    today = datetime.now().date()
    
    if current_user.role == 'admin':
        vehicles = Vehicle.query.all()
    else:
        vehicles = Vehicle.query.filter_by(status='active').all()
    
    total_vehicles = len(vehicles)
    
    overdue_count = 0
    warning_count = 0
    normal_count = 0
    
    for v in vehicles:
        if v.next_inspection_date:
            days_until = (v.next_inspection_date - today).days
            if days_until < 0:
                overdue_count += 1
            elif days_until <= 3:
                warning_count += 1
            else:
                normal_count += 1
        else:
            normal_count += 1
    
    this_month_start = today.replace(day=1)
    next_month_start = (this_month_start + timedelta(days=32)).replace(day=1)
    
    monthly_inspections = db.session.query(
        func.strftime('%Y-%m-%d', InspectionRecord.inspection_date).label('date'),
        func.count(InspectionRecord.id).label('count')
    ).filter(
        and_(
            InspectionRecord.inspection_date >= this_month_start,
            InspectionRecord.inspection_date < next_month_start
        )
    ).group_by(
        func.strftime('%Y-%m-%d', InspectionRecord.inspection_date)
    ).all()
    
    date_counts = {}
    for d in monthly_inspections:
        date_counts[d.date] = d.count
    
    chart_data = []
    current = this_month_start
    while current < next_month_start:
        date_str = current.strftime('%Y-%m-%d')
        chart_data.append({
            'date': date_str,
            'count': date_counts.get(date_str, 0)
        })
        current += timedelta(days=1)
    
    status_stats = db.session.query(
        InspectionRecord.overall_status,
        func.count(InspectionRecord.id).label('count')
    ).filter(
        InspectionRecord.inspection_date >= this_month_start
    ).group_by(InspectionRecord.overall_status).all()
    
    status_data = {
        'labels': [],
        'data': []
    }
    for s in status_stats:
        status_label = '正常' if s.overall_status == 'normal' else \
                       '异常' if s.overall_status == 'abnormal' else \
                       '部分异常'
        status_data['labels'].append(status_label)
        status_data['data'].append(s.count)
    
    item_stats = db.session.query(
        InspectionItem.name,
        func.count(InspectionDetail.id).label('total'),
        func.sum(func.case([(InspectionDetail.status == 'abnormal', 1)], else_=0)).label('abnormal')
    ).join(InspectionDetail).filter(
        InspectionRecord.inspection_date >= this_month_start
    ).group_by(InspectionItem.id).all()
    
    item_ranking = sorted(item_stats, key=lambda x: x.abnormal or 0, reverse=True)[:10]
    
    return render_template('statistics/inspection.html',
                          total_vehicles=total_vehicles,
                          overdue_count=overdue_count,
                          warning_count=warning_count,
                          normal_count=normal_count,
                          chart_data=json.dumps(chart_data),
                          status_data=json.dumps(status_data),
                          item_ranking=item_ranking)

@statistics.route('/fault')
@login_required
def fault_stats():
    today = datetime.now().date()
    this_month_start = today.replace(day=1)
    
    query = FaultReport.query
    if current_user.role == 'driver':
        query = query.filter_by(user_id=current_user.id)
    
    total_faults = query.count()
    
    status_counts = {
        'pending': query.filter_by(status='pending').count(),
        'processing': query.filter_by(status='processing').count(),
        'resolved': query.filter_by(status='resolved').count(),
        'closed': query.filter_by(status='closed').count(),
    }
    
    severity_counts = db.session.query(
        FaultReport.severity,
        func.count(FaultReport.id).label('count')
    ).group_by(FaultReport.severity).all()
    
    severity_data = {
        'labels': [],
        'data': []
    }
    for s in severity_counts:
        severity_label = '高' if s.severity == 'high' else \
                        '中' if s.severity == 'medium' else '低'
        severity_data['labels'].append(severity_label)
        severity_data['data'].append(s.count)
    
    monthly_faults = db.session.query(
        func.strftime('%Y-%m', FaultReport.report_time).label('month'),
        func.count(FaultReport.id).label('count')
    ).filter(
        FaultReport.report_time >= (today - timedelta(days=180))
    ).group_by(
        func.strftime('%Y-%m', FaultReport.report_time)
    ).order_by('month').all()
    
    monthly_data = {
        'labels': [m.month for m in monthly_faults],
        'data': [m.count for m in monthly_faults]
    }
    
    vehicle_faults = db.session.query(
        Vehicle.plate_number,
        func.count(FaultReport.id).label('count')
    ).join(FaultReport).group_by(Vehicle.id).order_by(
        func.count(FaultReport.id).desc()
    ).limit(10).all()
    
    location_faults = db.session.query(
        FaultReport.fault_location,
        func.count(FaultReport.id).label('count')
    ).group_by(FaultReport.fault_location).order_by(
        func.count(FaultReport.id).desc()
    ).limit(10).all()
    
    return render_template('statistics/fault.html',
                          total_faults=total_faults,
                          status_counts=status_counts,
                          severity_data=json.dumps(severity_data),
                          monthly_data=json.dumps(monthly_data),
                          vehicle_faults=vehicle_faults,
                          location_faults=location_faults)

@statistics.route('/performance')
@login_required
def performance_stats():
    today = datetime.now().date()
    this_month_start = today.replace(day=1)
    
    inspector_stats = db.session.query(
        User.real_name,
        User.username,
        func.count(InspectionRecord.id).label('inspection_count'),
        func.count(FaultReport.id).label('fault_count')
    ).outerjoin(InspectionRecord, User.id == InspectionRecord.user_id).outerjoin(
        FaultReport, and_(User.id == FaultReport.user_id, 
                          FaultReport.report_time >= this_month_start)
    ).filter(
        or_(User.role == 'inspector', User.role == 'admin')
    ).group_by(User.id).all()
    
    inspection_efficiency = []
    for stat in inspector_stats:
        if stat.inspection_count > 0:
            efficiency = {
                'name': stat.real_name,
                'inspections': stat.inspection_count,
                'faults': stat.fault_count or 0
            }
            inspection_efficiency.append(efficiency)
    
    return render_template('statistics/performance.html',
                          inspector_stats=inspection_efficiency)
