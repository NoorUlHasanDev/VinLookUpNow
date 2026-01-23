import sqlite3
import os
import logging
from datetime import datetime
from flask import Flask, jsonify, render_template, request, redirect, url_for, flash, session
from dotenv import load_dotenv
import paypalrestsdk
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_sqlalchemy import SQLAlchemy
import sqlalchemy as sa
from sqlalchemy import create_engine, MetaData, Table
from sqlalchemy.orm import sessionmaker
import hmac
import hashlib
import subprocess
from flask import Flask, send_from_directory

# Load environment variables
load_dotenv()

#noorulhasan

basedir = os.path.abspath(os.path.dirname(__file__))

# SQLite database
SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(basedir, "database.db")
SQLALCHEMY_TRACK_MODIFICATIONS = False

# PayPal configuration
paypalrestsdk.configure({
    "mode": os.getenv('PAYPAL_MODE', 'live'),  # Ab 'live' mode use karega
    "client_id": os.getenv('PAYPAL_CLIENT_ID'),   # Live client ID
    "client_secret": os.getenv('PAYPAL_CLIENT_SECRET')  # Live client secret
})

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(BASE_DIR, "database.db")

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "Vinlookupnow")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Flask-Admin Configuration
app.config['FLASK_ADMIN_SWATCH'] = 'cerulean'
app.config['FLASK_ADMIN_FLUID_LAYOUT'] = True

# Flask session ke liye SECRET_KEY set kar rahe hain
SECRET_KEY = os.environ.get("SECRET_KEY", "Vinlookupnow")
app.config['SECRET_KEY'] = SECRET_KEY

# Session configuration
app.config.update(
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PERMANENT_SESSION_LIFETIME=1800
)

# Database setup for SQLAlchemy
def get_sqlalchemy_engine():
    return create_engine(f'sqlite:///{app.config["DATABASE"]}')

# Custom Admin Views
class CustomerModelView(ModelView):
    column_list = ['id', 'first_name', 'last_name', 'email', 'phone', 'created_at']
    column_searchable_list = ['email', 'first_name', 'last_name']
    column_filters = ['created_at']
    form_columns = ['first_name', 'last_name', 'email', 'phone']
    can_create = False
    can_delete = False

class OrderModelView(ModelView):
    column_list = ['id', 'vin', 'package', 'amount', 'status', 'customer_id', 'payment_id', 'created_at', 'paid_at']
    column_searchable_list = ['vin', 'payment_id']
    column_filters = ['status', 'package', 'created_at']
    form_columns = ['vin', 'package', 'amount', 'status', 'customer_id', 'payment_id']
    can_create = False

class ReportModelView(ModelView):
    column_list = ['id', 'order_id', 'generated_at']
    column_filters = ['generated_at']
    form_columns = ['order_id', 'report_data']
    can_create = False
    can_delete = False

# Custom Admin Index View with authentication
class SecureAdminIndexView(AdminIndexView):
    def is_accessible(self):
        return session.get('admin_logged_in') is True

    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('admin_login'))

# Initialize admin with secure index view
admin = Admin(app, name='VinLookupNow Admin', template_mode='bootstrap3', 
              index_view=SecureAdminIndexView(), url='/admin')

# Database functions
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    pass

# Initialize database
init_database()

# DateTime filter for templates
@app.template_filter('datetime_format')
def datetime_format(value):
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return value
    if isinstance(value, datetime):
        return value.strftime('%B %d, %Y at %I:%M %p')
    return value


@app.route('/robots.txt')
def robots():
    return send_from_directory('static', 'robots.txt')

# Sitemap.xml serve karne ke liye
@app.route('/sitemap.xml')
def sitemap():
    return send_from_directory('static', 'sitemap.xml')

@app.route('/github-webhook', methods=['POST'])
def github_webhook():
    # 1. Verify Webhook Signature (Security)
    signature = request.headers.get('X-Hub-Signature-256', '')
    secret = os.environ.get('GITHUB_WEBHOOK_SECRET', '').encode()
    
    if secret:
        # Generate expected signature
        expected_signature = 'sha256=' + hmac.new(
            secret, 
            request.data, 
            hashlib.sha256
        ).hexdigest()
        
        # Compare signatures securely
        if not hmac.compare_digest(signature, expected_signature):
            return "Invalid signature", 403
    
    # 2. Verify it's a push event to main branch
    payload = request.get_json()
    if payload.get('ref') != 'refs/heads/main':
        return "Not a push to main branch", 200
    
    # 3. Pull Latest Code
    try:
        repo_path = '/home/noorulhasan408/VinLookUpNow/car_inspection'
        
        # Git pull command
        result = subprocess.run(
            ['git', '-C', repo_path, 'pull', 'origin', 'main'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            # 4. Install new dependencies if any
            if 'requirements.txt' in result.stdout:
                subprocess.run([
                    'pip', 'install', '-r', 
                    os.path.join(repo_path, 'requirements.txt')
                ], timeout=60)
            
            return "Code updated successfully", 200
        else:
            return f"Git pull failed: {result.stderr}", 500
            
    except subprocess.TimeoutExpired:
        return "Operation timed out", 500
    except Exception as e:
        return f"Error: {str(e)}", 500

@app.route('/admin/dashboard')
def admin_dashboard():
    # Authentication check
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    
    # Database se data fetch karein
    conn = get_db_connection()
    
    # Total orders count
    total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    
    # Total revenue
    total_revenue_result = conn.execute("SELECT SUM(amount) FROM orders WHERE status='paid'").fetchone()[0]
    total_revenue = float(total_revenue_result) if total_revenue_result else 0.0
    
    # Pending reports count
    pending_reports = conn.execute("SELECT COUNT(*) FROM orders WHERE status='paid' AND id NOT IN (SELECT order_id FROM reports)").fetchone()[0]
    
    # Customers count
    total_customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    
    # All orders with customer information
    orders = conn.execute('''
        SELECT o.*, c.email, c.first_name, c.last_name, c.phone 
        FROM orders o JOIN customers c ON o.customer_id = c.id 
        ORDER BY o.created_at DESC
    ''').fetchall()
    
    # All customers
    customers = conn.execute('SELECT * FROM customers ORDER BY created_at DESC').fetchall()
    
    conn.close()
    
    # Template ko data pass karein
    return render_template('admin_dashboard.html', 
                         total_orders=total_orders,
                         total_revenue=total_revenue,
                         pending_reports=pending_reports,
                         total_customers=total_customers,
                         orders=orders,
                         customers=customers)

# Admin Login Route
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Simple authentication - change this to secure authentication
        if username == 'admin' and password == 'ProGenConnect3231@':
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Admin Login - VinLookupNow</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 400px; margin: 50px auto; padding: 20px; }
            .login-form { background: #f9f9f9; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
            input[type="text"], input[type="password"] { width: 100%; padding: 10px; margin: 10px 0; border: 1px solid #ddd; border-radius: 5px; }
            button { background: #0070ba; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; }
            button:hover { background: #005a9e; }
        </style>
    </head>
    <body>
        <div class="login-form">
            <h2>Admin Login</h2>
            <form method="post">
                <input type="text" name="username" placeholder="Username" required><br>
                <input type="password" name="password" placeholder="Password" required><br>
                <button type="submit">Login</button>
            </form>
        </div>
    </body>
    </html>
    '''

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('index'))

# Setup admin views function
def setup_admin():
    try:
        engine = get_sqlalchemy_engine()
        metadata = MetaData()
        
        # Reflect existing tables
        with engine.connect() as conn:
            metadata.reflect(bind=engine)
            
            if 'customers' in metadata.tables:
                customers_table = metadata.tables['customers']
                admin.add_view(CustomerModelView(customers_table, engine, name='Customers'))
            
            if 'orders' in metadata.tables:
                orders_table = metadata.tables['orders']
                admin.add_view(OrderModelView(orders_table, engine, name='Orders'))
            
            if 'reports' in metadata.tables:
                reports_table = metadata.tables['reports']
                admin.add_view(ReportModelView(reports_table, engine, name='Reports'))
                
        logger.info("Admin panel setup completed successfully")
        
    except Exception as e:
        logger.error(f"Admin setup error: {e}")

# Manual initialization
with app.app_context():
    setup_admin()

# ===== ROUTES =====
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/pricing')
def pricing():
    return render_template('pricing.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        
        logger.debug(f"Contact Form: {name}, {email}, {subject}, {message}")
        flash('Your message has been sent successfully! We will contact you soon.', 'success')
        return redirect(url_for('contact'))
    
    return render_template('contact.html')

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'GET':
        package = request.args.get('package', 'basic')
        package_prices = {'basic': 35.99, 'premium': 59.99, 'promotional': 49.99}
        amount = package_prices.get(package, 35.99)
        
        # Live PayPal client ID use karein
        paypal_mode = os.getenv('PAYPAL_MODE', 'live')
        if paypal_mode == 'live':
            paypal_client_id = os.getenv('PAYPAL_CLIENT_ID', '')
        else:
            paypal_client_id = os.getenv('PAYPAL_SANDBOX_CLIENT_ID', '')
        
        logger.debug(f"CHECKOUT_GET: Package={package}, Amount={amount}, Mode={paypal_mode}")
        return render_template('checkout.html', 
                             package=package, 
                             amount=amount,
                             paypal_client_id=paypal_client_id,
                             paypal_mode=paypal_mode)
    
    if request.method == 'POST':
        try:
            vin = (request.form.get('vin') or '').strip().upper()
            package = (request.form.get('package') or 'basic').strip().lower()
            first_name = (request.form.get('first_name') or '').strip()
            last_name = (request.form.get('last_name') or '').strip()
            email = (request.form.get('email') or '').strip().lower()
            phone = (request.form.get('phone') or '').strip()
            payment_id = request.form.get('payment_id', '')

            logger.debug(f"CHECKOUT_POST_REQUEST: VIN={vin}, Package={package}, Email={email}, PaymentID={payment_id}")

            if len(vin) != 17:
                logger.warning(f"CHECKOUT_VALIDATION_FAILED: VIN length={len(vin)}")
                return jsonify({'success': False, 'message': 'VIN must be 17 characters long'})

            package_prices = {'basic': 35.99, 'premium': 59.99, 'promotional': 49.99}
            amount = package_prices.get(package)
            
            if amount is None:
                logger.warning(f"CHECKOUT_INVALID_PACKAGE: Package={package}")
                return jsonify({'success': False, 'message': 'Invalid package selected'})

            conn = get_db_connection()
            try:
                c = conn.cursor()
                c.execute("SELECT id FROM customers WHERE email = ?", (email,))
                row = c.fetchone()
                
                if row:
                    customer_id = row['id']
                    logger.debug(f"CHECKOUT_EXISTING_CUSTOMER: CustomerID={customer_id}, Email={email}")
                    c.execute("UPDATE customers SET first_name=?, last_name=?, phone=? WHERE id=?",
                             (first_name, last_name, phone, customer_id))
                else:
                    c.execute(
                        "INSERT INTO customers (first_name, last_name, email, phone) VALUES (?, ?, ?, ?)",
                        (first_name, last_name, email, phone)
                    )
                    customer_id = c.lastrowid
                    logger.debug(f"CHECKOUT_NEW_CUSTOMER: CustomerID={customer_id}, Email={email}")

                c.execute("PRAGMA table_info(orders)")
                columns = [column[1] for column in c.fetchall()]
                
                if 'payment_id' in columns:
                    c.execute(
                        "INSERT INTO orders (vin, package, amount, customer_id, status, payment_id, paid_at) VALUES (?, ?, ?, ?, 'paid', ?, ?)",
                        (vin, package, amount, customer_id, payment_id, datetime.now())
                    )
                else:
                    c.execute(
                        "INSERT INTO orders (vin, package, amount, customer_id, status, paid_at) VALUES (?, ?, ?, ?, 'paid', ?)",
                        (vin, package, amount, customer_id, datetime.now())
                    )
                
                order_id = c.lastrowid
                conn.commit()

                logger.info(f"CHECKOUT_SUCCESS: OrderID={order_id}, VIN={vin}, Package={package}, Amount={amount}, PaymentID={payment_id}")
                return jsonify({'success': True, 'order_id': order_id})
                
            except Exception as e:
                conn.rollback()
                logger.error(f'CHECKOUT_DB_ERROR: {e}')
                return jsonify({'success': False, 'message': 'Error creating order: ' + str(e)})
            finally:
                conn.close()
                
        except Exception as e:
            logger.error(f'CHECKOUT_FORM_ERROR: {e}')
            return jsonify({'success': False, 'message': 'Invalid request format: ' + str(e)})

@app.route('/paypal-webhook', methods=['POST'])
def paypal_webhook():
    try:
        data = request.json
        event_type = data.get('event_type', 'unknown')
        
        logger.info(f"PAYPAL_WEBHOOK: Event={event_type}, Data={data}")
        
        if event_type == 'PAYMENT.CAPTURE.COMPLETED':
            payment_id = data.get('resource', {}).get('id', 'unknown')
            logger.info(f"PAYPAL_PAYMENT_COMPLETED: PaymentID={payment_id}")
            
        elif event_type == 'PAYMENT.CAPTURE.DENIED':
            payment_id = data.get('resource', {}).get('id', 'unknown')
            logger.warning(f"PAYPAL_PAYMENT_DENIED: PaymentID={payment_id}")
            
        elif event_type == 'PAYMENT.CAPTURE.REFUNDED':
            payment_id = data.get('resource', {}).get('id', 'unknown')
            logger.info(f"PAYPAL_PAYMENT_REFUNDED: PaymentID={payment_id}")
            
        return jsonify({'status': 'success'})
        
    except Exception as e:
        logger.error(f"PAYPAL_WEBHOOK_ERROR: {e}")
        return jsonify({'status': 'error'}), 500

def log_database_status():
    try:
        conn = get_db_connection()
        orders_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        customers_count = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        conn.close()
        
        logger.info(f"DATABASE_STATUS: Orders={orders_count}, Customers={customers_count}")
        
    except Exception as e:
        logger.error(f"DATABASE_STATUS_ERROR: {e}")


@app.before_request
def log_before_request():
    import random
    if random.randint(1, 10) == 1:
        log_database_status()

@app.route('/thankyou')
def thankyou():
    order_id = request.args.get('order_id')
    
    if not order_id:
        flash('No order found. Please contact support.', 'error')
        return redirect(url_for('index'))

    conn = get_db_connection()
    order = conn.execute('''
        SELECT o.*, c.email, c.first_name, c.last_name 
        FROM orders o JOIN customers c ON o.customer_id = c.id 
        WHERE o.id = ?
    ''', (order_id,)).fetchone()
    conn.close()

    if not order:
        flash('Order not found. Please contact support.', 'error')
        return redirect(url_for('index'))

    return render_template('thankyou.html', order=dict(order))

# Old admin route (optional - you can remove this if you want only Flask-Admin)
@app.route('/old-admin')
def old_admin():
    if request.args.get('key') != 'admin123':
        return "Unauthorized", 401
    
    conn = get_db_connection()
    orders = conn.execute('''
        SELECT o.*, c.email, c.first_name, c.last_name, c.phone 
        FROM orders o JOIN customers c ON o.customer_id = c.id 
        ORDER BY o.created_at DESC
    ''').fetchall()
    conn.close()
    
    return render_template('admin.html', orders=orders)

@app.route('/admin/generate_report', methods=['POST'])
def generate_report():
    if request.args.get('key') != 'admin123':
        return "Unauthorized", 401
    
    order_id = request.form.get('order_id')
    report_data = request.form.get('report_data')
    
    if not order_id or not report_data:
        flash('Order ID and report data are required', 'error')
        return redirect(url_for('old_admin', key='admin123'))
    
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE orders SET status='completed', completed_at=? WHERE id=?",
            (datetime.now(), order_id)
        )
        
        conn.execute(
            "INSERT INTO reports (order_id, report_data) VALUES (?, ?)",
            (order_id, report_data)
        )
        
        conn.commit()
        flash('Report generated successfully', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('old_admin', key='admin123'))

@app.route('/test-thankyou')
def test_thankyou():
    test_order = {
        'id': 123,
        'vin': '1HGCM82633A123456',
        'package': 'premium',
        'amount': 59.99,
        'status': 'paid',
        'email': 'test@example.com',
        'first_name': 'Test',
        'last_name': 'User',
        'created_at': datetime.now(),
        'paid_at': datetime.now()
    }
    return render_template('thankyou.html', order=test_order)

@app.after_request
def add_permissions_policy(response):
    response.headers['Permissions-Policy'] = 'unload=(self)'
    return response

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

if __name__ == '__main__':
    print("=== ENV VARIABLES ===")
    print("CLIENT_ID:", os.getenv('PAYPAL_CLIENT_ID') and "✅ Found" or "❌ Missing")
    print("SECRET:", os.getenv('PAYPAL_CLIENT_SECRET') and "✅ Found" or "❌ Missing")
    print("MODE:", os.getenv('PAYPAL_MODE', 'live'))
    

    app.run(host="0.0.0.0", port=5000, debug=True)



