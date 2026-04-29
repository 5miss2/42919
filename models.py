from app import db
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
    fault_reports = db.relationship('FaultReport', backref='reporter', lazy='dynamic')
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
    report_time = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    fault_location = db.Column(db.String(100), nullable=False)
    fault_description = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(20), default='medium')
    status = db.Column(db.String(20), default='pending')
    image_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    repair_records = db.relationship('RepairRecord', backref='fault_report', lazy='dynamic', cascade='all, delete-orphan')
    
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<RepairRecord {self.id}>'
