from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db, role_required
from models import Vehicle, FaultReport, RepairRecord, InspectionRecord
from datetime import datetime

fault = Blueprint('fault', __name__)

@fault.route('/')
@login_required
def list():
    status = request.args.get('status', '')
    severity = request.args.get('severity', '')
    
    query = FaultReport.query
    
    if status:
        query = query.filter_by(status=status)
    
    if severity:
        query = query.filter_by(severity=severity)
    
    if current_user.role == 'driver':
        query = query.filter_by(user_id=current_user.id)
    
    faults = query.order_by(FaultReport.report_time.desc()).all()
    
    status_counts = {
        'pending': FaultReport.query.filter_by(status='pending').count(),
        'processing': FaultReport.query.filter_by(status='processing').count(),
        'resolved': FaultReport.query.filter_by(status='resolved').count(),
        'closed': FaultReport.query.filter_by(status='closed').count(),
    }
    
    return render_template('fault/list.html',
                          faults=faults,
                          status=status,
                          severity=severity,
                          status_counts=status_counts)

@fault.route('/<int:fault_id>')
@login_required
def detail(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    repair_records = fault_report.repair_records.order_by(RepairRecord.repair_time).all()
    
    return render_template('fault/detail.html',
                          fault=fault_report,
                          repair_records=repair_records)

@fault.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        vehicle_id = request.form.get('vehicle_id', type=int)
        fault_location = request.form.get('fault_location', '').strip()
        fault_description = request.form.get('fault_description', '').strip()
        severity = request.form.get('severity', 'medium')
        
        if not vehicle_id or not fault_location or not fault_description:
            flash('请填写必填项', 'danger')
            return redirect(url_for('fault.create'))
        
        vehicle = Vehicle.query.get(vehicle_id)
        if not vehicle:
            flash('未找到对应的车辆', 'danger')
            return redirect(url_for('fault.create'))
        
        fault_report = FaultReport(
            vehicle_id=vehicle_id,
            user_id=current_user.id,
            report_time=datetime.now(),
            fault_location=fault_location,
            fault_description=fault_description,
            severity=severity,
            status='pending'
        )
        
        db.session.add(fault_report)
        db.session.commit()
        
        flash('故障上报成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_report.id))
    
    vehicles = Vehicle.query.filter_by(status='active').order_by(Vehicle.plate_number).all()
    return render_template('fault/form.html', fault=None, vehicles=vehicles)

@fault.route('/<int:fault_id>/process', methods=['POST'])
@login_required
def process(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    if fault_report.status == 'closed':
        flash('该故障已结案，无法处理', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    action = request.form.get('action', '')
    
    if action == 'start':
        fault_report.status = 'processing'
        flash('已开始处理此故障', 'success')
    elif action == 'close':
        if fault_report.repair_records.count() == 0:
            flash('该故障没有维修记录，无法结案', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'closed'
        flash('故障已结案', 'success')
    elif action == 'reopen':
        fault_report.status = 'processing'
        flash('故障已重新打开', 'success')
    
    db.session.commit()
    return redirect(url_for('fault.detail', fault_id=fault_id))

@fault.route('/<int:fault_id>/repair', methods=['GET', 'POST'])
@login_required
@role_required('inspector')
def repair(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    if fault_report.status == 'closed':
        flash('该故障已结案，无法添加维修记录', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    if request.method == 'POST':
        repair_description = request.form.get('repair_description', '').strip()
        parts_used = request.form.get('parts_used', '').strip()
        cost = request.form.get('cost', 0, type=float)
        repair_status = request.form.get('repair_status', 'completed')
        
        if not repair_description:
            flash('请填写维修描述', 'danger')
            return redirect(url_for('fault.repair', fault_id=fault_id))
        
        repair_record = RepairRecord(
            fault_report_id=fault_id,
            user_id=current_user.id,
            repair_time=datetime.now(),
            repair_description=repair_description,
            parts_used=parts_used,
            cost=cost,
            repair_status=repair_status
        )
        
        db.session.add(repair_record)
        
        if repair_status == 'completed':
            fault_report.status = 'resolved'
        
        db.session.commit()
        
        flash('维修记录添加成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    return render_template('fault/repair_form.html', fault=fault_report)

@fault.route('/from_inspection/<int:detail_id>', methods=['GET', 'POST'])
@login_required
def from_inspection(detail_id):
    detail = InspectionDetail.query.get_or_404(detail_id)
    
    if detail.status != 'abnormal':
        flash('只有异常项目才能上报故障', 'danger')
        return redirect(url_for('check.record_detail', record_id=detail.record_id))
    
    if request.method == 'POST':
        fault_location = request.form.get('fault_location', '').strip()
        fault_description = request.form.get('fault_description', '').strip()
        severity = request.form.get('severity', 'medium')
        
        if not fault_location:
            fault_location = detail.item.name
        
        if not fault_description:
            fault_description = f'{detail.item.name}: {detail.remarks or "点检发现异常"}'
        
        fault_report = FaultReport(
            vehicle_id=detail.record.vehicle_id,
            user_id=current_user.id,
            report_time=datetime.now(),
            fault_location=fault_location,
            fault_description=fault_description,
            severity=severity,
            status='pending'
        )
        
        db.session.add(fault_report)
        db.session.commit()
        
        flash('故障上报成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_report.id))
    
    return render_template('fault/from_inspection.html',
                          detail=detail,
                          vehicle=detail.record.vehicle)
