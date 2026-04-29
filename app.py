from flask import Flask, render_template, redirect, url_for, flash, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user, login_user, logout_user, login_required
from config import config
from functools import wraps

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面'

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))
            if current_user.role != role and current_user.role != 'admin':
                flash('您没有权限访问此页面', 'danger')
                return redirect(url_for('main.dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    from blueprints.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from blueprints.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from blueprints.vehicle import vehicle as vehicle_blueprint
    app.register_blueprint(vehicle_blueprint, url_prefix='/vehicle')
    
    from blueprints.inspection_item import inspection_item as inspection_item_blueprint
    app.register_blueprint(inspection_item_blueprint, url_prefix='/inspection')
    
    from blueprints.check import check as check_blueprint
    app.register_blueprint(check_blueprint, url_prefix='/check')
    
    from blueprints.fault import fault as fault_blueprint
    app.register_blueprint(fault_blueprint, url_prefix='/fault')
    
    from blueprints.statistics import statistics as statistics_blueprint
    app.register_blueprint(statistics_blueprint, url_prefix='/statistics')
    
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html'), 500
    
    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403
    
    return app

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

if __name__ == '__main__':
    app = create_app('development')
    with app.app_context():
        db.create_all()
        from models import User, Vehicle, InspectionItem
        from datetime import datetime, timedelta
        
        if User.query.count() == 0:
            admin = User(
                username='admin',
                real_name='系统管理员',
                phone='13800138000',
                role='admin'
            )
            admin.set_password('admin123')
            
            inspector = User(
                username='inspector',
                real_name='点检员',
                phone='13800138001',
                role='inspector'
            )
            inspector.set_password('123456')
            
            driver = User(
                username='driver',
                real_name='驾驶员',
                phone='13800138002',
                role='driver'
            )
            driver.set_password('123456')
            
            db.session.add_all([admin, inspector, driver])
            db.session.commit()
        
        if Vehicle.query.count() == 0:
            vehicles = [
                Vehicle(plate_number='京A12345', vin='LBV1Z3101KM000001', model='比亚迪K9', 
                        manufacture_date=datetime(2020, 5, 15), mileage=150000, 
                        next_inspection_date=datetime.now() + timedelta(days=15), status='active'),
                Vehicle(plate_number='京A67890', vin='LBV1Z3101KM000002', model='宇通ZK6125', 
                        manufacture_date=datetime(2021, 3, 20), mileage=85000, 
                        next_inspection_date=datetime.now() + timedelta(days=25), status='active'),
                Vehicle(plate_number='京A11111', vin='LBV1Z3101KM000003', model='福田BJ6123', 
                        manufacture_date=datetime(2019, 11, 8), mileage=220000, 
                        next_inspection_date=datetime.now() - timedelta(days=2), status='maintenance'),
            ]
            db.session.add_all(vehicles)
            db.session.commit()
        
        if InspectionItem.query.count() == 0:
            items = [
                InspectionItem(name='刹车系统', description='检查刹车盘、刹车片、刹车油液位', category='安全', sort_order=1),
                InspectionItem(name='轮胎检查', description='检查轮胎花纹深度、胎压、磨损情况', category='安全', sort_order=2),
                InspectionItem(name='灯光系统', description='检查大灯、转向灯、刹车灯、示宽灯', category='电器', sort_order=3),
                InspectionItem(name='机油液位', description='检查发动机机油液位', category='机械', sort_order=4),
                InspectionItem(name='冷却液', description='检查冷却液液位和质量', category='机械', sort_order=5),
                InspectionItem(name='玻璃水', description='检查玻璃水液位', category='常规', sort_order=6),
                InspectionItem(name='雨刷器', description='检查雨刷器工作状态', category='电器', sort_order=7),
                InspectionItem(name='灭火器', description='检查灭火器有效期和压力', category='安全', sort_order=8),
            ]
            db.session.add_all(items)
            db.session.commit()
        
        print('数据库初始化完成！')
        print('默认账号：')
        print('管理员: admin / admin123')
        print('点检员: inspector / 123456')
        print('驾驶员: driver / 123456')
    
    app.run(debug=True, host='0.0.0.0', port=5000)
