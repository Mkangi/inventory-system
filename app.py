import os
import traceback
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
from functools import wraps
from flask import abort
from flask_login import current_user
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, "role", None) != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

            abort(403)
        return f(*args, **kwargs)
    return decorated_function
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-in-prod')
DB_PATH = os.environ.get('DATABASE_PATH', 'inventory.db')

login_manager = LoginManager(app)
login_manager.login_view = 'login'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'

        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'General',
            quantity INTEGER NOT NULL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0.0,
            reorder_level INTEGER NOT NULL DEFAULT 5,
            updated_at TEXT NOT NULL
        )
    ''')
    cur.execute("SELECT id FROM users WHERE username = 'admin'")
    if not cur.fetchone():
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ('admin', generate_password_hash('admin123'))
        )
    conn.commit()
    conn.close()

class User(UserMixin):
    def __init__(self, id, username):
        self.id = str(id)
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    row = conn.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row:
        return User(row['id'], row['username'])
    return None

with app.app_context():
    init_db()

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            login_user(User(user['id'], user['username']))
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    q = request.args.get('q', '').strip()
    conn = get_db()
    if q:
        like = f"%%{q}%%"
        items = conn.execute(
            "SELECT * FROM items WHERE name LIKE ? OR sku LIKE ? OR category LIKE ? ORDER BY id DESC",
            (like, like, like)
        ).fetchall()
    else:
        items = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    conn.close()
    total_items = len(items)
    total_units = sum(i['quantity'] for i in items)
    total_value = sum(i['quantity'] * i['unit_price'] for i in items)
    low_stock = sum(1 for i in items if i['quantity'] <= i['reorder_level'])
    return render_template(
        'dashboard.html',
        items=items,
        q=q,
        total_items=total_items,
        total_units=total_units,
        total_value=total_value,
        low_stock=low_stock
    )

@app.route('/items/add', methods=['POST'])
@login_required
def add_item():
    sku = request.form.get('sku', '').strip().upper()
    name = request.form.get('name', '').strip()
    category = request.form.get('category', 'General').strip() or 'General'
    try:
        quantity = int(request.form.get('quantity', 0))
        unit_price = float(request.form.get('unit_price', 0))
        reorder_level = int(request.form.get('reorder_level', 5))
    except ValueError:
        flash('Please enter valid numbers for quantity, price, and reorder level.', 'danger')
        return redirect(url_for('dashboard'))
    if not sku or not name:
        flash('SKU and item name are required.', 'danger')
        return redirect(url_for('dashboard'))
    now = datetime.utcnow().strftime('%Y-%m-%d %H:%M')
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO items (sku, name, category, quantity, unit_price, reorder_level, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sku, name, category, quantity, unit_price, reorder_level, now)
        )
        conn.commit()
        flash('Item added.', 'success')
    except sqlite3.IntegrityError:
        flash('SKU already exists.', 'danger')
    finally:
        conn.close()
    return redirect(url_for('dashboard'))

@app.route('/items/<int:item_id>/adjust', methods=['POST'])
@login_required
def adjust_item(item_id):
    delta = int(request.form.get('delta', 0))
    now = datetime.utcnow().strftime('%Y-%m-%d %H:%M')
    conn = get_db()
    row = conn.execute("SELECT quantity FROM items WHERE id = ?", (item_id,)).fetchone()
    if row:
        new_qty = max(0, row['quantity'] + delta)
        conn.execute("UPDATE items SET quantity = ?, updated_at = ? WHERE id = ?", (new_qty, now, item_id))
        conn.commit()
        flash('Stock updated.', 'success')
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/items/<int:item_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_item(item_id):
    conn = get_db()
    conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    flash('Item deleted.', 'info')
    return redirect(url_for('dashboard'))
    from functools import wraps


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, 'role', 'user') != 'admin':
            flash('Ruhusa hii ni ya Admin pekee.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('Jaza username na password.', 'danger')
            return redirect(url_for('register'))

        conn = get_db()
        existing = conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
        if existing:
            conn.close()
            flash('Username tayari inatumika.', 'danger')
            return redirect(url_for('register'))

        pw_hash = generate_password_hash(password)
        conn.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
            (username, pw_hash, 'user'),
        )
        conn.commit()
        conn.close()
        flash('Akaunti imeundwa. Ingia sasa.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/request/<int:item_id>', methods=['POST'])
@login_required
def request_item(item_id):
    quantity = int(request.form.get('quantity', 1))
    if quantity < 1:
        flash('Idadi lazima iwe 1 au zaidi.', 'danger')
        return redirect(url_for('dashboard'))

    conn = get_db()
    conn.execute(
        '''
        INSERT INTO order_requests (user_id, product_id, quantity, status, created_at)
        VALUES (?, ?, ?, 'Pending', ?)
        ''',
        (current_user.id, item_id, quantity, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()
    flash('Ombi lako limetumwa.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/requests/<int:req_id>/<action>', methods=['POST'])
@login_required
@admin_required
def handle_request(req_id, action):
    conn = get_db()
    req = conn.execute('SELECT * FROM order_requests WHERE id = ?', (req_id,)).fetchone()
    if not req:
        conn.close()
        flash('Ombi halikupatikana.', 'danger')
        return redirect(url_for('dashboard'))

    if action == 'approve':
        conn.execute('UPDATE order_requests SET status = ? WHERE id = ?', ('Approved', req_id))
        flash('Ombi limeidhinishwa.', 'success')
    elif action == 'reject':
        conn.execute('UPDATE order_requests SET status = ? WHERE id = ?', ('Rejected', req_id))
        flash('Ombi limekataliwa.', 'warning')
    else:
        conn.close()
        flash('Kitendo hakitambuliki.', 'danger')
        return redirect(url_for('dashboard'))

    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))
  import traceback

try:
    init_db()
except Exception as e:
    print(f"init_db warning: {e}")


@app.errorhandler(500)
def handle_500(error):
    tb = traceback.format_exc()
    print(tb)
    if os.environ.get('SHOW_DEBUG_500') == '1':
        return f"<pre>{tb}</pre>", 500
    return "Internal Server Error", 500  

if __name__ == '__main__':
    app.run(debug=True)
