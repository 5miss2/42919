from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from app import role_required
from models import Vehicle, InspectionRecord
from datetime import datetime, timedelta

vehicle = Blueprint('vehicle', __name__)

@vehicle.route('/')
@login_required
def list():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '')
    
    query = Vehicle.query
    
    if search:
        query = query.filter(
            Vehicle.plate_number.contains(search) |
            Vehicle.vin.contains(search) |
            Vehicle.model.contains(search)
        )
    
    if status:
        query = query.filter_by(status=status)
    
    vehicles = query.order_by(Vehicle.plate_number).all()
    
    today = datetime.now().date()
    for v in vehicles:
        if v.next_inspection_date:
            days_until = (v.next_inspection_date - today).days
            if days_until < 0:
                v.inspection_status = 'overdue'
            elif days_until <= 3:
                v.inspection_status = 'warning'
            else:
                v.inspection_status = 'normal'
        else:
            v.inspection_status = 'normal'
    
    return render_template('vehicle/list.html', 
                          vehicles=vehicles, 
                          search=search,
                          status=status)

@vehicle.route('/<int:vehicle_id>')
@login_required
def detail(vehicle_id):
    v = Vehicle.query.get_or_404(vehicle_id)
    
    recent_inspections = InspectionRecord.query.filter_by(
        vehicle_id=vehicle_id
    ).order_by(InspectionRecord.inspection_date.desc()).limit(10).all()
    
    today = datetime.now().date()
    if v.next_inspection_date:
        days_until = (v.next_inspection_date - today).days
        if days_until < 0:
            v.inspection_status = 'overdue'
        elif days_until <= 3:
            v.inspection_status = 'warning'
        else:
            v.inspection_status = 'normal'
    else:
        v.inspection_status = 'normal'
    
    return render_template('vehicle/detail.html', 
                          vehicle=v, 
                          recent_inspections=recent_inspections)

@vehicle.route('/create', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def create():
    if request.method == 'POST':
        plate_number = request.form.get('plate_number', '').strip().upper()
        vin = request.form.get('vin', '').strip().upper()
        model = request.form.get('model', '').strip()
        manufacture_date_str = request.form.get('manufacture_date', '')
        mileage = request.form.get('mileage', 0, type=float)
        next_inspection_date_str = request.form.get('next_inspection_date', '')
        
        if not plate_number or not vin or not model:
            flash('请填写必填项', 'danger')
            return redirect(url_for('vehicle.create'))
        
        if Vehicle.query.filter_by(plate_number=plate_number).first():
            flash('车牌号已存在', 'danger')
            return redirect(url_for('vehicle.create'))
        
        if Vehicle.query.filter_by(vin=vin).first():
            flash('VIN码已存在', 'danger')
            return redirect(url_for('vehicle.create'))
        
        v = Vehicle(
            plate_number=plate_number,
            vin=vin,
            model=model,
            mileage=mileage
        )
        
        if manufacture_date_str:
            try:
                v.manufacture_date = datetime.strptime(manufacture_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        if next_inspection_date_str:
            try:
                v.next_inspection_date = datetime.strptime(next_inspection_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        else:
            v.next_inspection_date = datetime.now().date() + timedelta(days=30)
        
        v.generate_qr_code()
        
        db.session.add(v)
        db.session.commit()
        
        flash('车辆信息创建成功', 'success')
        return redirect(url_for('vehicle.detail', vehicle_id=v.id))
    
    return render_template('vehicle/form.html', vehicle=None)

@vehicle.route('/<int:vehicle_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit(vehicle_id):
    v = Vehicle.query.get_or_404(vehicle_id)
    
    if request.method == 'POST':
        plate_number = request.form.get('plate_number', '').strip().upper()
        model = request.form.get('model', '').strip()
        manufacture_date_str = request.form.get('manufacture_date', '')
        mileage = request.form.get('mileage', 0, type=float)
        status = request.form.get('status', 'active')
        next_inspection_date_str = request.form.get('next_inspection_date', '')
        
        existing = Vehicle.query.filter_by(plate_number=plate_number).first()
        if existing and existing.id != v.id:
            flash('车牌号已被其他车辆使用', 'danger')
            return redirect(url_for('vehicle.edit', vehicle_id=v.id))
        
        v.plate_number = plate_number
        v.model = model
        v.mileage = mileage
        v.status = status
        
        if manufacture_date_str:
            try:
                v.manufacture_date = datetime.strptime(manufacture_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        if next_inspection_date_str:
            try:
                v.next_inspection_date = datetime.strptime(next_inspection_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        db.session.commit()
        flash('车辆信息更新成功', 'success')
        return redirect(url_for('vehicle.detail', vehicle_id=v.id))
    
    return render_template('vehicle/form.html', vehicle=v)

@vehicle.route('/<int:vehicle_id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete(vehicle_id):
    v = Vehicle.query.get_or_404(vehicle_id)
    
    if v.inspection_records.count() > 0:
        flash('该车辆有关联的点检记录，无法删除', 'danger')
        return redirect(url_for('vehicle.detail', vehicle_id=v.id))
    
    db.session.delete(v)
    db.session.commit()
    flash('车辆信息删除成功', 'success')
    return redirect(url_for('vehicle.list'))

@vehicle.route('/<int:vehicle_id>/qr')
@login_required
def qr_code(vehicle_id):
    v = Vehicle.query.get_or_404(vehicle_id)
    return render_template('vehicle/qr_code.html', vehicle=v)
