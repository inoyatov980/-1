from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from functools import wraps
import hashlib
import json
import random
import string

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production_12345'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///food_delivery.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# ========== МОДЕЛИ БАЗЫ ДАННЫХ ==========

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20), default='')
    address = db.Column(db.String(200), default='')
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(300), default='')
    preparation_time = db.Column(db.Integer, default=20)
    is_available = db.Column(db.Boolean, default=True)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    items_json = db.Column(db.Text, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='pending')
    delivery_address = db.Column(db.String(200), nullable=False)
    promo_code = db.Column(db.String(50), default='')
    discount = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PromoCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    discount_type = db.Column(db.String(20), default='percentage')
    discount_value = db.Column(db.Float, nullable=False)
    min_order_amount = db.Column(db.Float, default=0)
    valid_until = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)


# ========== ХЕЛПЕРЫ ==========

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def generate_order_number():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))


def check_promo(code, total):
    promo = PromoCode.query.filter_by(code=code.upper(), is_active=True).first()
    if not promo:
        return None, 0
    if promo.valid_until and promo.valid_until < datetime.now():
        return None, 0
    if total < promo.min_order_amount:
        return None, 0
    if promo.discount_type == 'percentage':
        discount = total * promo.discount_value / 100
    else:
        discount = promo.discount_value
    return promo.code, min(discount, total)


def get_current_user():
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Пожалуйста, войдите в систему', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Пожалуйста, войдите в систему', 'warning')
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin:
            flash('Доступ запрещен. Требуются права администратора.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)

    return decorated_function


# ========== ИНИЦИАЛИЗАЦИЯ БД ==========

def init_db():
    with app.app_context():
        db.create_all()

        # Добавляем блюда
        if MenuItem.query.count() == 0:
            items = [
                ('Маргарита', 'Пицца', 450, 'Классическая итальянская пицца с томатами и моцареллой', 20),
                ('Пепперони', 'Пицца', 520, 'Острая пицца с пепперони и сыром', 25),
                ('Цезарь', 'Салаты', 350, 'Салат с курицей, пармезаном и соусом Цезарь', 10),
                ('Греческий', 'Салаты', 320, 'Свежий салат с фетой, оливками и овощами', 10),
                ('Бургер Классик', 'Бургеры', 280, 'Сочный говяжий бургер с сыром и овощами', 15),
                ('Картошка фри', 'Гарниры', 150, 'Золотистая хрустящая картошка фри', 10),
                ('Кока-кола', 'Напитки', 120, 'Охлажденный напиток 0.5л', 5),
                ('Чизкейк', 'Десерты', 210, 'Нежный чизкейк с ягодным соусом', 10),
            ]
            for name, cat, price, desc, time in items:
                db.session.add(MenuItem(name=name, category=cat, price=price, description=desc, preparation_time=time))
            db.session.commit()

        # Добавляем промокоды
        if PromoCode.query.count() == 0:
            promos = [
                ('WELCOME10', 'percentage', 10, 300, datetime.now()),
                ('SPECIAL20', 'percentage', 20, 500, datetime.now()),
                ('FREEDELIVERY', 'fixed', 50, 400, datetime.now()),
            ]
            for code, type, value, min_amount, valid_until in promos:
                db.session.add(
                    PromoCode(code=code, discount_type=type, discount_value=value, min_order_amount=min_amount,
                              valid_until=valid_until + timedelta(days=30)))
            db.session.commit()

        # Добавляем администратора
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@food.com', password=hash_password('admin123'), is_admin=True)
            db.session.add(admin)
            db.session.commit()


from datetime import timedelta


# ========== МАРШРУТЫ ==========

@app.route('/')
def index():
    categories = {}
    items = MenuItem.query.filter_by(is_available=True).all()
    for item in items:
        if item.category not in categories:
            categories[item.category] = []
        categories[item.category].append(item)

    current_user = get_current_user()
    return render_template('index.html', categories=categories, current_user=current_user)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not username or not email or not password:
            flash('Заполните все поля', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким именем уже существует', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash('Пользователь с таким email уже существует', 'danger')
            return redirect(url_for('register'))

        user = User(username=username, email=email, password=hash_password(password))
        db.session.add(user)
        db.session.commit()

        session['user_id'] = user.id
        session['username'] = user.username
        session['is_admin'] = user.is_admin

        flash(f'Добро пожаловать, {username}! Регистрация успешна.', 'success')
        return redirect(url_for('index'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()

        if user and user.password == hash_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin

            flash(f'Добро пожаловать, {username}!', 'success')
            return redirect(url_for('index'))

        flash('Неверное имя пользователя или пароль', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = User.query.get(session['user_id'])

    if request.method == 'POST':
        user.phone = request.form.get('phone', '')
        user.address = request.form.get('address', '')
        db.session.commit()
        flash('Профиль обновлен', 'success')

    return render_template('profile.html', user=user, current_user=user)


@app.route('/add_to_cart/<int:item_id>')
def add_to_cart(item_id):
    cart = session.get('cart', {})
    cart[str(item_id)] = cart.get(str(item_id), 0) + 1
    session['cart'] = cart
    return redirect(request.referrer or url_for('index'))


@app.route('/decrease_cart/<int:item_id>')
def decrease_cart(item_id):
    cart = session.get('cart', {})
    if str(item_id) in cart:
        if cart[str(item_id)] > 1:
            cart[str(item_id)] -= 1
        else:
            del cart[str(item_id)]
        session['cart'] = cart
    return redirect(url_for('cart'))


@app.route('/remove_from_cart/<int:item_id>')
def remove_from_cart(item_id):
    cart = session.get('cart', {})
    if str(item_id) in cart:
        del cart[str(item_id)]
        session['cart'] = cart
    return redirect(url_for('cart'))


@app.route('/cart')
def cart():
    cart_items = []
    total = 0
    cart = session.get('cart', {})

    for item_id, quantity in cart.items():
        item = MenuItem.query.get(int(item_id))
        if item:
            subtotal = item.price * quantity
            total += subtotal
            cart_items.append({
                'id': item_id,
                'name': item.name,
                'price': item.price,
                'quantity': quantity,
                'subtotal': subtotal
            })

    promo_code = session.get('promo_code', '')
    discount = 0
    if promo_code:
        _, discount = check_promo(promo_code, total)

    current_user = get_current_user()
    return render_template('cart.html',
                           cart_items=cart_items,
                           total=total,
                           discount=discount,
                           final_total=total - discount,
                           promo_code=promo_code,
                           current_user=current_user)


@app.route('/apply_promo', methods=['POST'])
def apply_promo():
    promo_code = request.form['promo_code']
    cart = session.get('cart', {})
    total = 0
    for item_id, qty in cart.items():
        item = MenuItem.query.get(int(item_id))
        if item:
            total += item.price * qty

    code, discount = check_promo(promo_code, total)
    if code:
        session['promo_code'] = code
        flash(f'Промокод {code} применен! Скидка: {discount} ₽', 'success')
    else:
        flash('Промокод недействителен или истек', 'danger')

    return redirect(url_for('cart'))


@app.route('/remove_promo')
def remove_promo():
    session.pop('promo_code', None)
    return redirect(url_for('cart'))


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart:
        return redirect(url_for('index'))

    user = User.query.get(session['user_id'])

    total = 0
    items_data = []
    for item_id, quantity in cart.items():
        item = MenuItem.query.get(int(item_id))
        if item:
            subtotal = item.price * quantity
            total += subtotal
            items_data.append({'id': item_id, 'name': item.name, 'quantity': quantity, 'price': item.price})

    promo_code = session.get('promo_code', '')
    discount = 0
    if promo_code:
        _, discount = check_promo(promo_code, total)
    final_total = total - discount

    if request.method == 'POST':
        order = Order(
            user_id=user.id,
            order_number=generate_order_number(),
            items_json=json.dumps(items_data),
            total_amount=final_total,
            delivery_address=request.form['address'],
            promo_code=promo_code,
            discount=discount
        )
        db.session.add(order)
        db.session.commit()

        session.pop('cart', None)
        session.pop('promo_code', None)

        flash(f'Заказ #{order.order_number} успешно оформлен!', 'success')
        return redirect(url_for('my_orders'))

    return render_template('checkout.html',
                           total=total,
                           discount=discount,
                           final_total=final_total,
                           user=user,
                           current_user=user)


@app.route('/my_orders')
@login_required
def my_orders():
    user = User.query.get(session['user_id'])
    orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    return render_template('my_orders.html', orders=orders, current_user=user)


@app.route('/track_order/<int:order_id>')
@login_required
def track_order(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != session['user_id'] and not session.get('is_admin'):
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))

    status_steps = ['pending', 'confirmed', 'preparing', 'delivering', 'delivered']
    status_names = {
        'pending': '⏳ Ожидает подтверждения',
        'confirmed': '✅ Подтвержден',
        'preparing': '👨‍🍳 Готовится',
        'delivering': '🚚 В пути',
        'delivered': '🏠 Доставлен'
    }

    current_step = status_steps.index(order.status) if order.status in status_steps else 0

    return render_template('track_order.html',
                           order=order,
                           current_step=current_step,
                           steps=status_steps,
                           status_names=status_names,
                           current_user=get_current_user())


@app.route('/favorites')
@login_required
def favorites():
    # Простая реализация избранного через сессию
    favorites = session.get('favorites', [])
    items = MenuItem.query.filter(MenuItem.id.in_(favorites)).all() if favorites else []
    return render_template('favorites.html', items=items, current_user=get_current_user())


@app.route('/toggle_favorite/<int:item_id>')
@login_required
def toggle_favorite(item_id):
    favorites = session.get('favorites', [])
    if item_id in favorites:
        favorites.remove(item_id)
        flash('Удалено из избранного', 'info')
    else:
        favorites.append(item_id)
        flash('Добавлено в избранное', 'success')
    session['favorites'] = favorites
    return redirect(request.referrer or url_for('index'))


# ========== АДМИН-ПАНЕЛЬ ==========

@app.route('/admin')
@admin_required
def admin():
    stats = {
        'total_orders': Order.query.count(),
        'total_users': User.query.count(),
        'total_revenue': db.session.query(db.func.sum(Order.total_amount)).scalar() or 0,
        'pending_orders': Order.query.filter_by(status='pending').count(),
    }
    current_user = get_current_user()
    return render_template('admin.html', stats=stats, current_user=current_user)


@app.route('/admin/orders')
@admin_required
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin_orders.html', orders=orders, current_user=get_current_user())


@app.route('/admin/update_order/<int:order_id>', methods=['POST'])
@admin_required
def update_order(order_id):
    order = Order.query.get_or_404(order_id)
    new_status = request.form.get('status')
    if new_status:
        order.status = new_status
        db.session.commit()
        flash(f'Статус заказа #{order.order_number} изменен на "{new_status}"', 'success')
    return redirect(url_for('admin_orders'))


@app.route('/admin/menu')
@admin_required
def admin_menu():
    items = MenuItem.query.all()
    return render_template('admin_menu.html', items=items, current_user=get_current_user())


@app.route('/admin/add_menu_item', methods=['POST'])
@admin_required
def add_menu_item():
    name = request.form.get('name')
    category = request.form.get('category')
    price = float(request.form.get('price', 0))
    description = request.form.get('description', '')
    preparation_time = int(request.form.get('preparation_time', 20))

    if name and category and price > 0:
        item = MenuItem(
            name=name,
            category=category,
            price=price,
            description=description,
            preparation_time=preparation_time
        )
        db.session.add(item)
        db.session.commit()
        flash(f'Блюдо "{name}" добавлено в меню', 'success')
    else:
        flash('Ошибка при добавлении блюда', 'danger')

    return redirect(url_for('admin_menu'))


@app.route('/admin/edit_menu/<int:item_id>', methods=['POST'])
@admin_required
def edit_menu(item_id):
    item = MenuItem.query.get_or_404(item_id)
    item.name = request.form.get('name', item.name)
    item.category = request.form.get('category', item.category)
    item.price = float(request.form.get('price', item.price))
    item.description = request.form.get('description', item.description)
    item.preparation_time = int(request.form.get('preparation_time', item.preparation_time))
    item.is_available = 'is_available' in request.form
    db.session.commit()
    flash(f'Блюдо "{item.name}" обновлено', 'success')
    return redirect(url_for('admin_menu'))


@app.route('/admin/delete_menu/<int:item_id>')
@admin_required
def delete_menu(item_id):
    item = MenuItem.query.get_or_404(item_id)
    name = item.name
    db.session.delete(item)
    db.session.commit()
    flash(f'Блюдо "{name}" удалено из меню', 'success')
    return redirect(url_for('admin_menu'))


@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users, current_user=get_current_user())


@app.route('/admin/promocodes')
@admin_required
def admin_promocodes():
    promocodes = PromoCode.query.all()
    return render_template('admin_promocodes.html', promocodes=promocodes, current_user=get_current_user())


@app.route('/admin/add_promo', methods=['POST'])
@admin_required
def add_promo():
    code = request.form.get('code', '').upper()
    discount_type = request.form.get('discount_type', 'percentage')
    discount_value = float(request.form.get('discount_value', 0))
    min_order_amount = float(request.form.get('min_order_amount', 0))
    valid_until_str = request.form.get('valid_until')

    valid_until = None
    if valid_until_str:
        valid_until = datetime.strptime(valid_until_str, '%Y-%m-%d')

    if code and discount_value > 0:
        promo = PromoCode(
            code=code,
            discount_type=discount_type,
            discount_value=discount_value,
            min_order_amount=min_order_amount,
            valid_until=valid_until
        )
        db.session.add(promo)
        db.session.commit()
        flash(f'Промокод "{code}" добавлен', 'success')
    else:
        flash('Ошибка при добавлении промокода', 'danger')

    return redirect(url_for('admin_promocodes'))


@app.route('/admin/delete_promo/<int:promo_id>')
@admin_required
def delete_promo(promo_id):
    promo = PromoCode.query.get_or_404(promo_id)
    code = promo.code
    db.session.delete(promo)
    db.session.commit()
    flash(f'Промокод "{code}" удален', 'success')
    return redirect(url_for('admin_promocodes'))


# ========== ЗАПУСК ==========
if __name__ == '__main__':
    init_db()
    app.run(debug=True)