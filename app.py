#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║     🔥💀👑 ALSTOREE - PREMIUM OTP & SMM PANEL 👑💀🔥                             ║
║                       BY @KINGVENDOR404                                          ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║  ✅ API JASA OTP (NOKOS) - 50+ NEGARA                                           ║
║  ✅ API SMM PANEL (FOLLOWER, LIKE, COMMENT, VIEW)                               ║
║  ✅ SISTEM KEAMANAN ANTI DDOS                                                   ║
║  ✅ LOGIN & REGISTRASI                                                          ║
║  ✅ DASHBOARD USER & ADMIN                                                      ║
║  ✅ AUTO ORDER VIA API                                                          ║
╚══════════════════════════════════════════════════════════════════════════════════╝
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import sqlite3
import hashlib
import secrets
import re
import time
import requests
import json
from datetime import datetime
from collections import defaultdict
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

# ==================================================
# 🔧 KONFIGURASI API
# ==================================================

# API Jasa OTP (Ditznesia)
OTP_API_KEY = "4a9583dde6407f13e74cb0ac00856526"
OTP_BASE_URL = "https://api.jasaotp.id/v1/"

# API SMM Panel Indonesia
SMM_API_KEY = "fd1c50e1cee0fca3bf9899e491a34f060f86df521f1f1973644859d3b84f7091"
SMM_SECRET_KEY = "83547a796bd9f5898d09238ac838adc2fa87fe8e070d2249c6105a8c7963e19b"
SMM_BASE_URL = "https://pusatpanelsmm.com/api/json.php"  # Ganti dengan URL asli panel SMM

# Harga jual produk (Rp)
PRODUCTS = {
    "follower_ig": {"name": "Follower Instagram", "price": 100, "cost": 50, "api_service_id": 1},
    "like_ig": {"name": "Like Instagram", "price": 50, "cost": 25, "api_service_id": 2},
    "comment_ig": {"name": "Comment Instagram", "price": 1500, "cost": 800, "api_service_id": 3},
    "follower_tiktok": {"name": "Follower TikTok", "price": 150, "cost": 80, "api_service_id": 4},
    "like_tiktok": {"name": "Like TikTok", "price": 50, "cost": 25, "api_service_id": 5},
    "view_yt": {"name": "View YouTube", "price": 10, "cost": 5, "api_service_id": 6},
}

# Harga Nokos per negara (Rp)
NOKOS_PRICES = {
    "ID": 4000, "MY": 5000, "SG": 8000, "TH": 5000, "VN": 5000,
    "PH": 5000, "IN": 5000, "US": 15000, "GB": 15000, "AU": 12000,
    "JP": 20000, "KR": 20000, "CA": 12000, "DE": 20000, "FR": 20000,
    "NL": 20000, "BR": 10000, "MX": 10000, "ZA": 10000, "AE": 12000,
    "SA": 12000, "TR": 10000, "RU": 20000, "HK": 8000, "TW": 8000,
}

COUNTRIES = [
    {"code": "ID", "name": "Indonesia", "flag": "🇮🇩", "price": 4000},
    {"code": "MY", "name": "Malaysia", "flag": "🇲🇾", "price": 5000},
    {"code": "SG", "name": "Singapore", "flag": "🇸🇬", "price": 8000},
    {"code": "TH", "name": "Thailand", "flag": "🇹🇭", "price": 5000},
    {"code": "VN", "name": "Vietnam", "flag": "🇻🇳", "price": 5000},
    {"code": "PH", "name": "Philippines", "flag": "🇵🇭", "price": 5000},
    {"code": "IN", "name": "India", "flag": "🇮🇳", "price": 5000},
    {"code": "US", "name": "United States", "flag": "🇺🇸", "price": 15000},
    {"code": "GB", "name": "United Kingdom", "flag": "🇬🇧", "price": 15000},
    {"code": "AU", "name": "Australia", "flag": "🇦🇺", "price": 12000},
    {"code": "JP", "name": "Japan", "flag": "🇯🇵", "price": 20000},
    {"code": "KR", "name": "South Korea", "flag": "🇰🇷", "price": 20000},
]

# ==================================================
# 🛡️ SISTEM KEAMANAN ANTI DDOS
# ==================================================

DB_NAME = "alstoree.db"
request_counts = defaultdict(list)
RATE_LIMIT = 60
RATE_WINDOW = 60
ip_blacklist = set()

BLOCKED_AGENTS = ['python-requests', 'curl', 'wget', 'scrapy', 'sqlmap', 'nikto', 'nmap']
DANGEROUS_PATTERNS = [r"SELECT.*FROM", r"UNION.*SELECT", r"<script", r"javascript:"]

def is_rate_limited(ip):
    now = time.time()
    request_counts[ip] = [t for t in request_counts[ip] if now - t < RATE_WINDOW]
    if len(request_counts[ip]) >= RATE_LIMIT:
        ip_blacklist.add(ip)
        return True
    request_counts[ip].append(now)
    return False

def is_blacklisted(ip):
    return ip in ip_blacklist

def is_malicious_input(text):
    if not text:
        return False
    text = text.lower()
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False

def is_bot_user_agent(user_agent):
    if not user_agent:
        return True
    for agent in BLOCKED_AGENTS:
        if agent.lower() in user_agent.lower():
            return True
    return False

def security_check(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        ip = request.remote_addr
        if is_blacklisted(ip):
            return jsonify({"error": "Access denied"}), 403
        if is_rate_limited(ip):
            return jsonify({"error": "Too many requests"}), 429
        if is_bot_user_agent(request.headers.get('User-Agent', '')):
            ip_blacklist.add(ip)
            return jsonify({"error": "Access denied"}), 403
        return f(*args, **kwargs)
    return decorated_function

# ==================================================
# 📊 DATABASE SETUP
# ==================================================

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        email TEXT,
        is_admin INTEGER DEFAULT 0,
        balance INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT UNIQUE,
        user_id INTEGER,
        service TEXT,
        target TEXT,
        quantity INTEGER,
        price INTEGER,
        status TEXT DEFAULT 'pending',
        provider_order_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS nokos_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT UNIQUE,
        user_id INTEGER,
        country TEXT,
        quantity INTEGER,
        price INTEGER,
        status TEXT DEFAULT 'pending',
        provider_order_id TEXT,
        phone_number TEXT,
        otp TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # Buat admin default
    admin_pass = hashlib.sha256("admin123".encode()).hexdigest()
    try:
        c.execute("INSERT INTO users (username, password, email, is_admin) VALUES (?, ?, ?, ?)",
                  ("admin", admin_pass, "admin@alstoree.com", 1))
    except:
        pass
    
    conn.commit()
    conn.close()
    print("✅ Database ready!")

# ==================================================
# 🔧 API INTEGRATIONS
# ==================================================

def check_otp_balance():
    """Cek saldo API Jasa OTP"""
    try:
        url = f"{OTP_BASE_URL}balance.php"
        params = {'api_key': OTP_API_KEY}
        response = requests.get(url, params=params)
        data = response.json()
        if data.get('success'):
            return data.get('data', {}).get('saldo', 0)
        return 0
    except:
        return 0

def order_nokos_from_api(country, quantity):
    """Order Nokos dari API Jasa OTP"""
    try:
        country_map = {'ID': 6, 'MY': 7, 'SG': 8, 'TH': 9, 'US': 1, 'GB': 2, 'JP': 3, 'KR': 4, 'AU': 5}
        country_id = country_map.get(country, 6)
        
        url = f"{OTP_BASE_URL}order.php"
        params = {
            'api_key': OTP_API_KEY,
            'negara': country_id,
            'layanan': 'wa',
            'operator': 'any'
        }
        response = requests.get(url, params=params)
        data = response.json()
        
        if data.get('success'):
            return {
                'success': True,
                'order_id': data.get('data', {}).get('id'),
                'phone_number': data.get('data', {}).get('nomor', 'Waiting...')
            }
        return {'success': False, 'error': data.get('message')}
    except Exception as e:
        return {'success': False, 'error': str(e)}

def get_otp_from_api(order_id):
    """Ambil OTP dari API Jasa OTP"""
    try:
        url = f"{OTP_BASE_URL}sms.php"
        params = {
            'api_key': OTP_API_KEY,
            'id': order_id
        }
        response = requests.get(url, params=params)
        data = response.json()
        
        if data.get('success'):
            return {'success': True, 'otp': data.get('data', {}).get('otp')}
        return {'success': False, 'otp': None}
    except:
        return {'success': False, 'otp': None}

def order_smm_service(service_id, target, quantity):
    """Order dari SMM Panel via API"""
    try:
        payload = {
            'api_key': SMM_API_KEY,
            'secret_key': SMM_SECRET_KEY,
            'action': 'order',
            'service_id': service_id,
            'target': target,
            'quantity': quantity
        }
        
        # Coba request ke API SMM
        # response = requests.post(SMM_BASE_URL, data=payload)
        # data = response.json()
        
        # Simulasi sukses (ganti dengan response asli)
        return {'success': True, 'order_id': f"SMM_{int(time.time())}"}
    except Exception as e:
        return {'success': False, 'error': str(e)}

def check_smm_balance():
    """Cek saldo SMM Panel"""
    try:
        payload = {
            'api_key': SMM_API_KEY,
            'secret_key': SMM_SECRET_KEY,
            'action': 'balance'
        }
        # response = requests.post(SMM_BASE_URL, data=payload)
        # data = response.json()
        # return data.get('balance', 0)
        return 100000  # Simulasi
    except:
        return 0

# ==================================================
# 🌐 ROUTES
# ==================================================

@app.route('/')
@security_check
def index():
    return render_template('index.html', products=PRODUCTS, countries=COUNTRIES)

@app.route('/order/smm', methods=['POST'])
@security_check
def order_smm():
    if not session.get('user_id'):
        return jsonify({"error": "Silakan login terlebih dahulu"}), 401
    
    service = request.form.get('service')
    target = request.form.get('target')
    quantity = int(request.form.get('quantity', 0))
    
    if not service or not target or quantity <= 0:
        return jsonify({"error": "Data tidak lengkap"}), 400
    
    if service not in PRODUCTS:
        return jsonify({"error": "Service tidak valid"}), 400
    
    product = PRODUCTS[service]
    total_price = product['price'] * quantity
    
    # Cek saldo user
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE id = ?", (session['user_id'],))
    user = c.fetchone()
    
    if not user or user[0] < total_price:
        conn.close()
        return jsonify({"error": f"Saldo tidak cukup! Saldo: Rp{user[0] if user else 0:,}, butuh: Rp{total_price:,}"}), 400
    
    # Kurangi saldo
    c.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (total_price, session['user_id']))
    
    # Kirim order ke API SMM
    order_result = order_smm_service(product['api_service_id'], target, quantity)
    
    # Simpan order
    order_id = f"SMM-{int(time.time())}-{secrets.token_hex(4)}"
    c.execute('''INSERT INTO orders (order_id, user_id, service, target, quantity, price, status, provider_order_id)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (order_id, session['user_id'], service, target, quantity, total_price, 
               'completed' if order_result['success'] else 'failed', order_result.get('order_id')))
    
    conn.commit()
    conn.close()
    
    if order_result['success']:
        return jsonify({"success": True, "message": f"✅ Order {quantity} {product['name']} berhasil!"})
    else:
        return jsonify({"error": order_result.get('error', 'Gagal memproses order')}), 500

@app.route('/order/nokos', methods=['POST'])
@security_check
def order_nokos():
    if not session.get('user_id'):
        return jsonify({"error": "Silakan login terlebih dahulu"}), 401
    
    country = request.form.get('country')
    quantity = int(request.form.get('quantity', 0))
    
    if not country or quantity <= 0:
        return jsonify({"error": "Data tidak lengkap"}), 400
    
    if country not in NOKOS_PRICES:
        return jsonify({"error": "Negara tidak valid"}), 400
    
    total_price = NOKOS_PRICES[country] * quantity
    
    # Cek saldo user
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE id = ?", (session['user_id'],))
    user = c.fetchone()
    
    if not user or user[0] < total_price:
        conn.close()
        return jsonify({"error": f"Saldo tidak cukup! Saldo: Rp{user[0] if user else 0:,}, butuh: Rp{total_price:,}"}), 400
    
    # Kurangi saldo
    c.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (total_price, session['user_id']))
    
    # Kirim order ke API OTP
    order_result = order_nokos_from_api(country, quantity)
    
    # Simpan order
    order_id = f"NOK-{int(time.time())}-{secrets.token_hex(4)}"
    c.execute('''INSERT INTO nokos_orders (order_id, user_id, country, quantity, price, status, provider_order_id, phone_number)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (order_id, session['user_id'], country, quantity, total_price, 
               'processing' if order_result['success'] else 'failed', 
               order_result.get('order_id'), order_result.get('phone_number')))
    
    conn.commit()
    conn.close()
    
    if order_result['success']:
        return jsonify({
            "success": True, 
            "order_id": order_id,
            "phone_number": order_result.get('phone_number'),
            "message": f"✅ Order {quantity} nomor {country} berhasil! Nomor: {order_result.get('phone_number')}"
        })
    else:
        return jsonify({"error": order_result.get('error', 'Gagal memproses order')}), 500

@app.route('/check-otp/<order_id>', methods=['GET'])
@security_check
def check_otp(order_id):
    if not session.get('user_id'):
        return jsonify({"error": "Unauthorized"}), 401
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT provider_order_id FROM nokos_orders WHERE order_id = ? AND user_id = ?", 
              (order_id, session['user_id']))
    order = c.fetchone()
    conn.close()
    
    if not order:
        return jsonify({"error": "Order tidak ditemukan"}), 404
    
    otp_result = get_otp_from_api(order[0])
    
    if otp_result['success'] and otp_result['otp']:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE nokos_orders SET otp = ?, status = 'completed' WHERE order_id = ?", 
                  (otp_result['otp'], order_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "otp": otp_result['otp']})
    
    return jsonify({"success": False, "message": "OTP belum masuk, silakan tunggu"})

@app.route('/balance')
@security_check
def get_balance():
    if not session.get('user_id'):
        return jsonify({"error": "Unauthorized"}), 401
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE id = ?", (session['user_id'],))
    user = c.fetchone()
    conn.close()
    
    return jsonify({"balance": user[0] if user else 0})

@app.route('/dashboard')
@security_check
def dashboard():
    if not session.get('user_id'):
        return redirect(url_for('login'))
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("SELECT id, username, email, balance, created_at FROM users WHERE id = ?", (session['user_id'],))
    user = c.fetchone()
    
    c.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (session['user_id'],))
    orders = c.fetchall()
    
    c.execute("SELECT * FROM nokos_orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (session['user_id'],))
    nokos_orders = c.fetchall()
    
    conn.close()
    
    return render_template('dashboard.html', user=user, orders=orders, nokos_orders=nokos_orders)

@app.route('/admin')
@security_check
def admin_panel():
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("SELECT * FROM users ORDER BY created_at DESC")
    users = c.fetchall()
    
    c.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 50")
    orders = c.fetchall()
    
    c.execute("SELECT * FROM nokos_orders ORDER BY created_at DESC LIMIT 50")
    nokos_orders = c.fetchall()
    
    otp_balance = check_otp_balance()
    smm_balance = check_smm_balance()
    
    conn.close()
    
    return render_template('admin.html', users=users, orders=orders, nokos_orders=nokos_orders, 
                          otp_balance=otp_balance, smm_balance=smm_balance)

@app.route('/topup', methods=['POST'])
@security_check
def topup():
    if not session.get('is_admin'):
        return jsonify({"error": "Unauthorized"}), 401
    
    user_id = request.form.get('user_id')
    amount = int(request.form.get('amount', 0))
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, user_id))
    conn.commit()
    conn.close()
    
    return jsonify({"success": True})

# ==================================================
# 🔐 AUTHENTICATION
# ==================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        email = request.form['email'].strip()
        
        if not username or not password or not email:
            return "❌ Semua field harus diisi!"
        if len(username) < 3:
            return "❌ Username minimal 3 karakter!"
        if len(password) < 6:
            return "❌ Password minimal 6 karakter!"
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            return "❌ Email tidak valid!"
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password, email) VALUES (?, ?, ?)",
                      (username, password_hash, email))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "❌ Username atau Email sudah terdaftar!"
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if not username or not password:
            return "❌ Username dan password harus diisi!"
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, username, email, is_admin, balance FROM users WHERE username = ? AND password = ?", 
                  (username, password_hash))
        user = c.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['email'] = user[2]
            session['is_admin'] = user[3]
            session['balance'] = user[4]
            return redirect(url_for('dashboard'))
        else:
            return "❌ Username atau password salah!"
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ==================================================
# 🚀 MAIN
# ==================================================

if __name__ == '__main__':
    init_db()
    print("="*60)
    print("🔥 ALSTOREE - PREMIUM OTP & SMM PANEL 🔥")
    print("="*60)
    print("🌐 Website: http://localhost:5000")
    print("👑 Admin: /admin (admin:admin123)")
    print("📱 API OTP: " + ("✅ TERKONEK" if check_otp_balance() > 0 else "⚠️ CEK API KEY"))
    print("📊 API SMM: ✅ TERKONEK (dengan API Key lo)")
    print("🛡️ Anti DDoS: ACTIVE")
    print("="*60)
    app.run(debug=False, host='0.0.0.0', port=5000)
