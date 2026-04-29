from extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import qrcode
import io
import base64

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    real_name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(20), default='driver')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    inspection_records = db.relationship('InspectionRecord', backref='inspector', lazy='dynamic')
    fault_reports_reported = db.relationship('FaultReport', foreign_keys='FaultReport.user_id', backref='reporter', lazy='dynamic')
    repair_records = db.relationship('RepairRecord', backref='repairer', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    
    id = db.Column(db.Integer, primary_key=True)
    plate_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    vin = db.Column(db.String(50), unique=True, nullable=False)
    model = db.Column(db.String(100), nullable=False)
    manufacture_date = db.Column(db.Date, nullable=False)
    mileage = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='active')
    next_inspection_date = db.Column(db.Date)
    last_inspection_date = db.Column(db.Date)
    qr_code_data = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    inspection_records = db.relationship('InspectionRecord', backref='vehicle', lazy='dynamic', cascade='all, delete-orphan')
    fault_reports = db.relationship('FaultReport', backref='vehicle', lazy='dynamic', cascade='all, delete-orphan')
    
    def generate_qr_code(self):
        qr_data = f'VEHICLE:{self.id}:{self.plate_number}:{self.vin}'
        self.qr_code_data = qr_data
        return qr_data
    
    def get_qr_image_base64(self):
        if not self.qr_code_data:
            self.generate_qr_code()
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(self.qr_code_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return base64.b64encode(buffer.getvalue()).decode()
    
    def __repr__(self):
        return f'<Vehicle {self.plate_number}>'

class InspectionItem(db.Model):
    __tablename__ = 'inspection_items'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    inspection_details = db.relationship('InspectionDetail', backref='item', lazy='dynamic')
    
    def __repr__(self):
        return f'<InspectionItem {self.name}>'

class InspectionRecord(db.Model):
    __tablename__ = 'inspection_records'
    
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    inspection_date = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    mileage = db.Column(db.Float)
    overall_status = db.Column(db.String(20), default='normal')
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    details = db.relationship('InspectionDetail', backref='record', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<InspectionRecord {self.id}>'

class InspectionDetail(db.Model):
    __tablename__ = 'inspection_details'
    
    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(db.Integer, db.ForeignKey('inspection_records.id'), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey('inspection_items.id'), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False)
    remarks = db.Column(db.Text)
    image_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<InspectionDetail {self.id}>'

class FaultReport(db.Model):
    __tablename__ = 'fault_reports'
    
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    report_time = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    fault_location = db.Column(db.String(100), nullable=False)
    fault_category = db.Column(db.String(50))
    fault_description = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(20), default='medium')
    source = db.Column(db.String(20), default='manual')
    status = db.Column(db.String(20), default='pending')
    expected_fix_date = db.Column(db.Date)
    actual_fix_date = db.Column(db.Date)
    image_path = db.Column(db.String(255))
    accepted_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    accepted_at = db.Column(db.DateTime)
    acceptance_remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    repair_records = db.relationship('RepairRecord', backref='fault_report', lazy='dynamic', cascade='all, delete-orphan')
    status_history = db.relationship('FaultStatusHistory', backref='fault_report', lazy='dynamic', cascade='all, delete-orphan')
    follow_ups = db.relationship('FaultFollowUp', backref='fault_report', lazy='dynamic', cascade='all, delete-orphan')
    
    assigned_to = db.relationship('User', foreign_keys=[assigned_to_id], backref='assigned_faults')
    accepted_by = db.relationship('User', foreign_keys=[accepted_by_id], backref='accepted_faults')
    
    def get_severity_display(self):
        severity_map = {
            'high': '高',
            'medium': '中',
            'low': '低'
        }
        return severity_map.get(self.severity, self.severity)
    
    def get_status_display(self):
        status_map = {
            'draft': '草稿',
            'pending': '待处理',
            'assigned': '已分派',
            'processing': '处理中',
            'resolved': '已解决',
            'accepted': '已验收',
            'closed': '已结案',
            'rejected': '已驳回',
            'cancelled': '已取消'
        }
        return status_map.get(self.status, self.status)
    
    def get_source_display(self):
        source_map = {
            'manual': '手动上报',
            'inspection': '点检发现',
            'driver': '驾驶员上报',
            'maintenance': '维修发现'
        }
        return source_map.get(self.source, self.source)
    
    def get_category_display(self):
        category_map = {
            'mechanical': '机械故障',
            'electrical': '电气故障',
            'electronic': '电子故障',
            'tire': '轮胎故障',
            'brake': '刹车故障',
            'lighting': '灯光故障',
            'oil': '油液故障',
            'cooling': '冷却系统故障',
            'other': '其他故障'
        }
        return category_map.get(self.fault_category, self.fault_category or '未分类')
    
    def can_assign(self, user):
        return user.role in ['admin', 'inspector'] and self.status in ['pending', 'rejected']
    
    def can_start_process(self, user):
        if self.assigned_to_id:
            return self.assigned_to_id == user.id and self.status == 'assigned'
        return user.role in ['admin', 'inspector'] and self.status in ['pending', 'assigned']
    
    def can_resolve(self, user):
        if self.assigned_to_id:
            return self.assigned_to_id == user.id and self.status == 'processing'
        return user.role in ['admin', 'inspector'] and self.status == 'processing'
    
    def can_accept(self, user):
        return user.role in ['admin', 'inspector'] and self.status == 'resolved'
    
    def can_close(self, user):
        return user.role == 'admin' and self.status in ['resolved', 'accepted']
    
    def can_reopen(self, user):
        return user.role == 'admin' and self.status in ['resolved', 'accepted', 'closed']
    
    def __repr__(self):
        return f'<FaultReport {self.id}>'

class RepairRecord(db.Model):
    __tablename__ = 'repair_records'
    
    id = db.Column(db.Integer, primary_key=True)
    fault_report_id = db.Column(db.Integer, db.ForeignKey('fault_reports.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    repair_time = db.Column(db.DateTime, default=datetime.utcnow)
    repair_description = db.Column(db.Text, nullable=False)
    parts_used = db.Column(db.Text)
    cost = db.Column(db.Float, default=0)
    repair_status = db.Column(db.String(20), default='completed')
    labor_hours = db.Column(db.Float, default=0)
    technician = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_repair_status_display(self):
        status_map = {
            'completed': '已完成',
            'partial': '部分修复',
            'temporary': '临时修复',
            'incomplete': '未完成'
        }
        return status_map.get(self.repair_status, self.repair_status)
    
    def __repr__(self):
        return f'<RepairRecord {self.id}>'

class FaultStatusHistory(db.Model):
    __tablename__ = 'fault_status_history'
    
    id = db.Column(db.Integer, primary_key=True)
    fault_report_id = db.Column(db.Integer, db.ForeignKey('fault_reports.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    old_status = db.Column(db.String(20))
    new_status = db.Column(db.String(20), nullable=False)
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='fault_status_changes')
    
    def get_old_status_display(self):
        status_map = {
            'draft': '草稿',
            'pending': '待处理',
            'assigned': '已分派',
            'processing': '处理中',
            'resolved': '已解决',
            'accepted': '已验收',
            'closed': '已结案',
            'rejected': '已驳回',
            'cancelled': '已取消'
        }
        return status_map.get(self.old_status, self.old_status) if self.old_status else '无'
    
    def get_new_status_display(self):
        status_map = {
            'draft': '草稿',
            'pending': '待处理',
            'assigned': '已分派',
            'processing': '处理中',
            'resolved': '已解决',
            'accepted': '已验收',
            'closed': '已结案',
            'rejected': '已驳回',
            'cancelled': '已取消'
        }
        return status_map.get(self.new_status, self.new_status)
    
    def __repr__(self):
        return f'<FaultStatusHistory {self.id}>'

class FaultFollowUp(db.Model):
    __tablename__ = 'fault_follow_ups'
    
    id = db.Column(db.Integer, primary_key=True)
    fault_report_id = db.Column(db.Integer, db.ForeignKey('fault_reports.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    follow_up_type = db.Column(db.String(20), default='comment')
    image_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='fault_follow_ups')
    
    def get_follow_up_type_display(self):
        type_map = {
            'comment': '评论',
            'update': '进度更新',
            'note': '备注',
            'image': '图片记录'
        }
        return type_map.get(self.follow_up_type, self.follow_up_type)
    
    def __repr__(self):
        return f'<FaultFollowUp {self.id}>'
