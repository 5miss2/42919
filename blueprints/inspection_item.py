from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from app import role_required
from models import InspectionItem

inspection_item = Blueprint('inspection_item', __name__)

@inspection_item.route('/')
@login_required
def list():
    category = request.args.get('category', '')
    
    query = InspectionItem.query.filter_by(is_active=True)
    
    if category:
        query = query.filter_by(category=category)
    
    items = query.order_by(InspectionItem.sort_order, InspectionItem.id).all()
    
    categories = db.session.query(InspectionItem.category).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    
    return render_template('inspection_item/list.html', 
                          items=items, 
                          category=category,
                          categories=categories)

@inspection_item.route('/<int:item_id>')
@login_required
def detail(item_id):
    item = InspectionItem.query.get_or_404(item_id)
    return render_template('inspection_item/detail.html', item=item)

@inspection_item.route('/create', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def create():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        sort_order = request.form.get('sort_order', 0, type=int)
        
        if not name:
            flash('请填写点检项目名称', 'danger')
            return redirect(url_for('inspection_item.create'))
        
        item = InspectionItem(
            name=name,
            description=description,
            category=category,
            sort_order=sort_order
        )
        
        db.session.add(item)
        db.session.commit()
        
        flash('点检项目创建成功', 'success')
        return redirect(url_for('inspection_item.detail', item_id=item.id))
    
    return render_template('inspection_item/form.html', item=None)

@inspection_item.route('/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit(item_id):
    item = InspectionItem.query.get_or_404(item_id)
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        sort_order = request.form.get('sort_order', 0, type=int)
        is_active = request.form.get('is_active') == 'on'
        
        if not name:
            flash('请填写点检项目名称', 'danger')
            return redirect(url_for('inspection_item.edit', item_id=item.id))
        
        item.name = name
        item.description = description
        item.category = category
        item.sort_order = sort_order
        item.is_active = is_active
        
        db.session.commit()
        flash('点检项目更新成功', 'success')
        return redirect(url_for('inspection_item.detail', item_id=item.id))
    
    return render_template('inspection_item/form.html', item=item)

@inspection_item.route('/<int:item_id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete(item_id):
    item = InspectionItem.query.get_or_404(item_id)
    
    if item.inspection_details.count() > 0:
        flash('该点检项目有关联的点检记录，无法删除，已标记为禁用', 'warning')
        item.is_active = False
        db.session.commit()
        return redirect(url_for('inspection_item.list'))
    
    db.session.delete(item)
    db.session.commit()
    flash('点检项目删除成功', 'success')
    return redirect(url_for('inspection_item.list'))
