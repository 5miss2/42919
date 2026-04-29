from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import Vehicle, InspectionItem, InspectionRecord, InspectionDetail
from datetime import datetime, timedelta

check = Blueprint('check', __name__)

@check.route('/')
@login_required
def index():
    return render_template('check/index.html')

@check.route('/scan', methods=['GET', 'POST'])
@login_required
def scan():
    if request.method == 'POST':
        qr_data = request.form.get('qr_data', '').strip()
        
        if qr_data.startswith('VEHICLE:'):
            parts = qr_data.split(':')
            if len(parts) >= 3:
                vehicle_id = parts[1]
                plate_number = parts[2]
                
                vehicle = Vehicle.query.filter_by(id=vehicle_id, plate_number=plate_number).first()
                
                if vehicle:
                    return redirect(url_for('check.select_items', vehicle_id=vehicle.id))
        
        vehicle = Vehicle.query.filter_by(plate_number=qr_data.upper()).first()
        if vehicle:
            return redirect(url_for('check.select_items', vehicle_id=vehicle.id))
        
        vehicle = Vehicle.query.filter_by(vin=qr_data.upper()).first()
        if vehicle:
            return redirect(url_for('check.select_items', vehicle_id=vehicle.id))
        
        flash('未找到对应的车辆信息', 'danger')
        return redirect(url_for('check.scan'))
    
    return render_template('check/scan.html')

@check.route('/vehicle/<int:vehicle_id>/select')
@login_required
def select_items(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    
    items = InspectionItem.query.filter_by(is_active=True).order_by(
        InspectionItem.sort_order, InspectionItem.id
    ).all()
    
    categories = {}
    for item in items:
        cat = item.category or '其他'
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(item)
    
    return render_template('check/select_items.html', 
                          vehicle=vehicle, 
                          categories=categories)

@check.route('/vehicle/<int:vehicle_id>/start', methods=['POST'])
@login_required
def start_check(vehicle_id):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    
    selected_item_ids = request.form.getlist('item_ids')
    
    if not selected_item_ids:
        flash('请至少选择一个点检项目', 'danger')
        return redirect(url_for('check.select_items', vehicle_id=vehicle.id))
    
    record = InspectionRecord(
        vehicle_id=vehicle.id,
        user_id=current_user.id,
        inspection_date=datetime.now()
    )
    db.session.add(record)
    db.session.commit()
    
    return redirect(url_for('check.check_items', record_id=record.id))

@check.route('/record/<int:record_id>')
@login_required
def check_items(record_id):
    record = InspectionRecord.query.get_or_404(record_id)
    vehicle = record.vehicle
    
    checked_details = {d.item_id: d for d in record.details.all()}
    
    all_items = InspectionItem.query.filter_by(is_active=True).order_by(
        InspectionItem.sort_order, InspectionItem.id
    ).all()
    
    categories = {}
    for item in all_items:
        cat = item.category or '其他'
        if cat not in categories:
            categories[cat] = []
        
        item.checked = item.id in checked_details
        if item.id in checked_details:
            item.check_result = checked_details[item.id]
        
        categories[cat].append(item)
    
    total_count = len(all_items)
    checked_count = len(checked_details)
    
    return render_template('check/check_items.html',
                          record=record,
                          vehicle=vehicle,
                          categories=categories,
                          total_count=total_count,
                          checked_count=checked_count)

@check.route('/record/<int:record_id>/item/<int:item_id>', methods=['GET', 'POST'])
@login_required
def check_item(record_id, item_id):
    record = InspectionRecord.query.get_or_404(record_id)
    item = InspectionItem.query.get_or_404(item_id)
    vehicle = record.vehicle
    
    existing_detail = InspectionDetail.query.filter_by(
        record_id=record_id, item_id=item_id
    ).first()
    
    if request.method == 'POST':
        status = request.form.get('status', '')
        remarks = request.form.get('remarks', '').strip()
        
        if status not in ['normal', 'abnormal', 'na']:
            flash('请选择点检结果', 'danger')
            return redirect(url_for('check.check_item', record_id=record_id, item_id=item_id))
        
        if existing_detail:
            existing_detail.status = status
            existing_detail.remarks = remarks
        else:
            detail = InspectionDetail(
                record_id=record_id,
                item_id=item_id,
                status=status,
                remarks=remarks
            )
            db.session.add(detail)
        
        db.session.commit()
        
        flash(f'{item.name} 点检完成', 'success')
        return redirect(url_for('check.check_items', record_id=record_id))
    
    return render_template('check/check_item.html',
                          record=record,
                          item=item,
                          vehicle=vehicle,
                          existing_detail=existing_detail)

@check.route('/record/<int:record_id>/complete', methods=['POST'])
@login_required
def complete_check(record_id):
    record = InspectionRecord.query.get_or_404(record_id)
    
    mileage = request.form.get('mileage', record.vehicle.mileage, type=float)
    remarks = request.form.get('remarks', '').strip()
    overall_status = request.form.get('overall_status', 'normal')
    
    record.mileage = mileage
    record.remarks = remarks
    record.overall_status = overall_status
    
    vehicle = record.vehicle
    vehicle.last_inspection_date = datetime.now().date()
    vehicle.mileage = mileage
    vehicle.next_inspection_date = datetime.now().date() + timedelta(days=30)
    
    db.session.commit()
    
    flash('点检记录已完成', 'success')
    return redirect(url_for('check.record_detail', record_id=record.id))

@check.route('/record/<int:record_id>')
@login_required
def record_detail(record_id):
    record = InspectionRecord.query.get_or_404(record_id)
    
    details = record.details.order_by(
        InspectionDetail.created_at
    ).all()
    
    categories = {}
    for d in details:
        item = d.item
        cat = item.category or '其他'
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(d)
    
    has_abnormal = any(d.status == 'abnormal' for d in details)
    
    return render_template('check/record_detail.html',
                          record=record,
                          categories=categories,
                          has_abnormal=has_abnormal)

@check.route('/history')
@login_required
def history():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = InspectionRecord.query
    
    if current_user.role == 'driver':
        query = query.filter_by(user_id=current_user.id)
    
    records = query.order_by(
        InspectionRecord.inspection_date.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('check/history.html', records=records)

@check.route('/api/vehicles')
@login_required
def api_vehicles():
    search = request.args.get('term', '').upper()
    
    vehicles = Vehicle.query.filter(
        Vehicle.plate_number.contains(search)
    ).limit(10).all()
    
    results = []
    for v in vehicles:
        results.append({
            'id': v.id,
            'plate_number': v.plate_number,
            'vin': v.vin,
            'model': v.model,
            'label': f'{v.plate_number} ({v.model})',
            'value': v.plate_number
        })
    
    return jsonify(results)
