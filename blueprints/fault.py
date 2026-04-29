from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from app import role_required
from models import (Vehicle, FaultReport, RepairRecord, InspectionRecord, 
                     InspectionDetail, FaultStatusHistory, FaultFollowUp, User)
from datetime import datetime, date
from sqlalchemy import or_, and_, func

fault = Blueprint('fault', __name__)

COMMON_FAULT_LOCATIONS = [
    '刹车系统', '轮胎', '灯光系统', '机油', '冷却液', 
    '玻璃水', '雨刷器', '灭火器', '转向系统', '悬挂系统',
    '发动机', '变速箱', '空调系统', '电瓶', '发电机',
    '启动机', '离合器', '传动轴', '差速器', '底盘'
]

FAULT_CATEGORIES = [
    ('mechanical', '机械故障'),
    ('electrical', '电气故障'),
    ('electronic', '电子故障'),
    ('tire', '轮胎故障'),
    ('brake', '刹车故障'),
    ('lighting', '灯光故障'),
    ('oil', '油液故障'),
    ('cooling', '冷却系统故障'),
    ('other', '其他故障')
]

def create_status_history(fault_report, new_status, remarks=None):
    history = FaultStatusHistory(
        fault_report_id=fault_report.id,
        user_id=current_user.id,
        old_status=fault_report.status,
        new_status=new_status,
        remarks=remarks
    )
    db.session.add(history)
    db.session.flush()

def get_inspectors():
    return User.query.filter(
        or_(User.role == 'inspector', User.role == 'admin'),
        User.is_active == True
    ).order_by(User.real_name).all()

def get_status_counts():
    return {
        'pending': FaultReport.query.filter_by(status='pending').count(),
        'assigned': FaultReport.query.filter_by(status='assigned').count(),
        'processing': FaultReport.query.filter_by(status='processing').count(),
        'resolved': FaultReport.query.filter_by(status='resolved').count(),
        'accepted': FaultReport.query.filter_by(status='accepted').count(),
        'closed': FaultReport.query.filter_by(status='closed').count(),
    }

@fault.route('/')
@login_required
def list():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    status = request.args.get('status', '')
    severity = request.args.get('severity', '')
    category = request.args.get('category', '')
    source = request.args.get('source', '')
    search = request.args.get('search', '').strip()
    vehicle_id = request.args.get('vehicle_id', 0, type=int)
    assigned_to_id = request.args.get('assigned_to_id', 0, type=int)
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    query = FaultReport.query
    
    if current_user.role == 'driver':
        query = query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    if severity:
        query = query.filter_by(severity=severity)
    
    if category:
        query = query.filter_by(fault_category=category)
    
    if source:
        query = query.filter_by(source=source)
    
    if vehicle_id:
        query = query.filter_by(vehicle_id=vehicle_id)
    
    if assigned_to_id:
        query = query.filter_by(assigned_to_id=assigned_to_id)
    
    if search:
        query = query.join(Vehicle).filter(
            or_(
                FaultReport.fault_location.contains(search),
                FaultReport.fault_description.contains(search),
                Vehicle.plate_number.contains(search)
            )
        )
    
    if date_from:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(FaultReport.report_time >= from_date)
        except ValueError:
            pass
    
    if date_to:
        try:
            to_date = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(FaultReport.report_time < to_date)
        except ValueError:
            pass
    
    faults = query.order_by(FaultReport.report_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    status_counts = get_status_counts()
    
    vehicles = Vehicle.query.order_by(Vehicle.plate_number).all()
    inspectors = get_inspectors()
    
    return render_template('fault/list.html',
                          faults=faults,
                          status=status,
                          severity=severity,
                          category=category,
                          source=source,
                          search=search,
                          vehicle_id=vehicle_id,
                          assigned_to_id=assigned_to_id,
                          date_from=date_from,
                          date_to=date_to,
                          status_counts=status_counts,
                          vehicles=vehicles,
                          inspectors=inspectors,
                          FAULT_CATEGORIES=FAULT_CATEGORIES,
                          COMMON_FAULT_LOCATIONS=COMMON_FAULT_LOCATIONS)

@fault.route('/<int:fault_id>')
@login_required
def detail(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    repair_records = fault_report.repair_records.order_by(RepairRecord.repair_time).all()
    status_history = fault_report.status_history.order_by(FaultStatusHistory.created_at).all()
    follow_ups = fault_report.follow_ups.order_by(FaultFollowUp.created_at).all()
    
    inspectors = get_inspectors()
    
    return render_template('fault/detail.html',
                          fault=fault_report,
                          repair_records=repair_records,
                          status_history=status_history,
                          follow_ups=follow_ups,
                          inspectors=inspectors)

@fault.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        vehicle_id = request.form.get('vehicle_id', type=int)
        fault_location = request.form.get('fault_location', '').strip()
        fault_category = request.form.get('fault_category', '')
        fault_description = request.form.get('fault_description', '').strip()
        severity = request.form.get('severity', 'medium')
        expected_fix_date_str = request.form.get('expected_fix_date', '')
        
        if not vehicle_id or not fault_location or not fault_description:
            flash('请填写必填项', 'danger')
            return redirect(url_for('fault.create'))
        
        vehicle = Vehicle.query.get(vehicle_id)
        if not vehicle:
            flash('未找到对应的车辆', 'danger')
            return redirect(url_for('fault.create'))
        
        source = 'driver' if current_user.role == 'driver' else 'manual'
        
        fault_report = FaultReport(
            vehicle_id=vehicle_id,
            user_id=current_user.id,
            report_time=datetime.now(),
            fault_location=fault_location,
            fault_category=fault_category or None,
            fault_description=fault_description,
            severity=severity,
            source=source,
            status='pending'
        )
        
        if expected_fix_date_str:
            try:
                fault_report.expected_fix_date = datetime.strptime(expected_fix_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        db.session.add(fault_report)
        db.session.flush()
        
        create_status_history(fault_report, 'pending', '故障创建')
        
        db.session.commit()
        
        flash('故障上报成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_report.id))
    
    vehicles = Vehicle.query.filter_by(status='active').order_by(Vehicle.plate_number).all()
    return render_template('fault/form.html', 
                          fault=None, 
                          vehicles=vehicles,
                          FAULT_CATEGORIES=FAULT_CATEGORIES,
                          COMMON_FAULT_LOCATIONS=COMMON_FAULT_LOCATIONS)

@fault.route('/<int:fault_id>/assign', methods=['POST'])
@login_required
@role_required('inspector')
def assign(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    if fault_report.status not in ['pending', 'rejected']:
        flash('该故障状态不允许分派', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    assigned_to_id = request.form.get('assigned_to_id', type=int)
    remarks = request.form.get('remarks', '').strip()
    
    if not assigned_to_id:
        flash('请选择处理人', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    assigned_user = User.query.get(assigned_to_id)
    if not assigned_user or assigned_user.role not in ['admin', 'inspector']:
        flash('无效的处理人', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    old_status = fault_report.status
    fault_report.assigned_to_id = assigned_to_id
    fault_report.status = 'assigned'
    
    create_status_history(fault_report, 'assigned', remarks or f'分派给 {assigned_user.real_name}')
    
    db.session.commit()
    
    flash(f'故障已分派给 {assigned_user.real_name}', 'success')
    return redirect(url_for('fault.detail', fault_id=fault_id))

@fault.route('/<int:fault_id>/process', methods=['POST'])
@login_required
def process(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    action = request.form.get('action', '')
    remarks = request.form.get('remarks', '').strip()
    
    if action == 'start':
        if not fault_report.can_start_process(current_user):
            flash('您没有权限开始处理此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'processing'
        create_status_history(fault_report, 'processing', remarks or '开始处理')
        
    elif action == 'resolve':
        if not fault_report.can_resolve(current_user):
            flash('您没有权限解决此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'resolved'
        fault_report.actual_fix_date = date.today()
        create_status_history(fault_report, 'resolved', remarks or '故障已解决')
        
    elif action == 'accept':
        if not fault_report.can_accept(current_user):
            flash('您没有权限验收此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        acceptance_remarks = request.form.get('acceptance_remarks', '').strip()
        fault_report.status = 'accepted'
        fault_report.accepted_by_id = current_user.id
        fault_report.accepted_at = datetime.now()
        fault_report.acceptance_remarks = acceptance_remarks
        
        create_status_history(fault_report, 'accepted', acceptance_remarks or '验收通过')
        
    elif action == 'close':
        if not fault_report.can_close(current_user):
            flash('您没有权限结案此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        if fault_report.repair_records.count() == 0:
            flash('该故障没有维修记录，建议先添加维修记录', 'warning')
        
        fault_report.status = 'closed'
        create_status_history(fault_report, 'closed', remarks or '结案')
        
    elif action == 'reopen':
        if not fault_report.can_reopen(current_user):
            flash('您没有权限重新打开此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'processing'
        create_status_history(fault_report, 'processing', remarks or '重新打开')
        
    elif action == 'reject':
        if current_user.role not in ['admin', 'inspector']:
            flash('您没有权限驳回此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        if fault_report.status != 'pending':
            flash('只能驳回待处理的故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        if not remarks:
            flash('驳回请填写原因', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'rejected'
        create_status_history(fault_report, 'rejected', remarks)
        
    elif action == 'cancel':
        if current_user.role != 'admin' and fault_report.user_id != current_user.id:
            flash('您没有权限取消此故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        if fault_report.status not in ['draft', 'pending']:
            flash('只能取消草稿或待处理的故障', 'danger')
            return redirect(url_for('fault.detail', fault_id=fault_id))
        
        fault_report.status = 'cancelled'
        create_status_history(fault_report, 'cancelled', remarks or '取消')
    
    db.session.commit()
    
    flash('操作成功', 'success')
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
        labor_hours = request.form.get('labor_hours', 0, type=float)
        technician = request.form.get('technician', '').strip()
        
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
            repair_status=repair_status,
            labor_hours=labor_hours,
            technician=technician
        )
        
        db.session.add(repair_record)
        
        if repair_status == 'completed' and fault_report.status != 'resolved':
            pass
        
        db.session.commit()
        
        flash('维修记录添加成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    return render_template('fault/repair_form.html', fault=fault_report)

@fault.route('/<int:fault_id>/followup', methods=['POST'])
@login_required
def add_followup(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    if fault_report.status == 'closed':
        flash('该故障已结案，无法添加跟进', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    content = request.form.get('content', '').strip()
    follow_up_type = request.form.get('follow_up_type', 'comment')
    
    if not content:
        flash('请填写跟进内容', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    follow_up = FaultFollowUp(
        fault_report_id=fault_id,
        user_id=current_user.id,
        content=content,
        follow_up_type=follow_up_type
    )
    
    db.session.add(follow_up)
    db.session.commit()
    
    flash('跟进添加成功', 'success')
    return redirect(url_for('fault.detail', fault_id=fault_id))

@fault.route('/from_inspection/<int:detail_id>', methods=['GET', 'POST'])
@login_required
def from_inspection(detail_id):
    detail = InspectionDetail.query.get_or_404(detail_id)
    
    if detail.status != 'abnormal':
        flash('只有异常项目才能上报故障', 'danger')
        return redirect(url_for('check.record_detail', record_id=detail.record_id))
    
    if request.method == 'POST':
        fault_location = request.form.get('fault_location', '').strip()
        fault_category = request.form.get('fault_category', '')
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
            fault_category=fault_category or None,
            fault_description=fault_description,
            severity=severity,
            source='inspection',
            status='pending'
        )
        
        db.session.add(fault_report)
        db.session.flush()
        
        create_status_history(fault_report, 'pending', f'从点检记录上报 - {detail.item.name}')
        
        db.session.commit()
        
        flash('故障上报成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_report.id))
    
    return render_template('fault/from_inspection.html',
                          detail=detail,
                          vehicle=detail.record.vehicle,
                          FAULT_CATEGORIES=FAULT_CATEGORIES)

@fault.route('/<int:fault_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(fault_id):
    fault_report = FaultReport.query.get_or_404(fault_id)
    
    if fault_report.status not in ['pending', 'draft']:
        flash('该故障已处理，无法编辑', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    if current_user.role != 'admin' and fault_report.user_id != current_user.id:
        flash('您没有权限编辑此故障', 'danger')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    if request.method == 'POST':
        fault_location = request.form.get('fault_location', '').strip()
        fault_category = request.form.get('fault_category', '')
        fault_description = request.form.get('fault_description', '').strip()
        severity = request.form.get('severity', 'medium')
        expected_fix_date_str = request.form.get('expected_fix_date', '')
        
        if not fault_location or not fault_description:
            flash('请填写必填项', 'danger')
            return redirect(url_for('fault.edit', fault_id=fault_id))
        
        fault_report.fault_location = fault_location
        fault_report.fault_category = fault_category or None
        fault_report.fault_description = fault_description
        fault_report.severity = severity
        
        if expected_fix_date_str:
            try:
                fault_report.expected_fix_date = datetime.strptime(expected_fix_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        db.session.commit()
        
        flash('故障信息更新成功', 'success')
        return redirect(url_for('fault.detail', fault_id=fault_id))
    
    vehicles = Vehicle.query.order_by(Vehicle.plate_number).all()
    return render_template('fault/form.html', 
                          fault=fault_report, 
                          vehicles=vehicles,
                          FAULT_CATEGORIES=FAULT_CATEGORIES,
                          COMMON_FAULT_LOCATIONS=COMMON_FAULT_LOCATIONS)
