# app.py
from flask import Flask, render_template, jsonify, request, session
from flask_socketio import SocketIO, emit
import eventlet
import sqlite3
import hashlib
import secrets
from functools import wraps
from config import WEB_HOST, WEB_PORT, WEB_DEBUG, DB_PATH
from db import (get_all_hosts, get_host_history, get_dashboard_stats, get_active_alerts,
                get_host_uptime, get_latest_metrics, get_alerts_history, add_host,
                get_user_by_username, create_user)

eventlet.monkey_patch()

app = Flask(__name__)
app.secret_key = 'netwatch-secret-key-change-in-production-2026'
socketio = SocketIO(app, cors_allowed_origins="*")


# ========== ХЕШИРОВАНИЕ ПАРОЛЕЙ ==========
def hash_password(password):
    salt = secrets.token_hex(16)
    pwdhash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return f"{salt}${pwdhash.hex()}"


def verify_password(stored_hash, password):
    try:
        salt, pwdhash = stored_hash.split('$')
        new_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return new_hash.hex() == pwdhash
    except:
        return False


# ========== ДЕКОРАТОР ДЛЯ ЗАЩИТЫ МАРШРУТОВ ==========
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)

    return decorated_function


# ========== МАРШРУТЫ АУТЕНТИФИКАЦИИ ==========
@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')

    if not username or not email or not password:
        return jsonify({'success': False, 'error': 'Заполните все поля'}), 400

    if len(password) < 6:
        return jsonify({'success': False, 'error': 'Пароль должен быть не менее 6 символов'}), 400

    password_hash = hash_password(password)
    user_id = create_user(username, email, password_hash)

    if user_id:
        return jsonify({'success': True, 'user_id': user_id, 'message': 'Регистрация успешна'})
    else:
        return jsonify({'success': False, 'error': 'Пользователь с таким логином или email уже существует'}), 400


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'success': False, 'error': 'Введите логин и пароль'}), 400

    user = get_user_by_username(username)

    if not user or not verify_password(user['password_hash'], password):
        return jsonify({'success': False, 'error': 'Неверный логин или пароль'}), 401

    session['user_id'] = user['id']
    session['username'] = user['username']

    return jsonify({'success': True, 'user_id': user['id'], 'username': user['username']})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/check_auth')
def api_check_auth():
    if 'user_id' in session:
        return jsonify({'authenticated': True, 'user_id': session['user_id'], 'username': session['username']})
    return jsonify({'authenticated': False}), 401


# ========== ОСНОВНЫЕ МАРШРУТЫ (С ЗАЩИТОЙ) ==========
@app.route('/')
def index():
    if 'user_id' not in session:
        return render_template('login.html')
    return render_template('dashboard.html')


@app.route('/api/stats')
@login_required
def api_stats():
    stats = get_dashboard_stats(user_id=session['user_id'])

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT AVG(response_time) FROM metrics m
        JOIN hosts h ON m.host_id = h.id
        WHERE m.metric_type = 'icmp_check' AND m.response_time IS NOT NULL
        AND h.user_id = ?
        AND m.timestamp > datetime('now', '-1 day')
    ''', (session['user_id'],))
    avg_row = cursor.fetchone()
    conn.close()

    stats['avg_response'] = round(avg_row[0], 0) if avg_row and avg_row[0] else 0
    return jsonify(stats)


@app.route('/api/hosts')
@login_required
def api_hosts():
    hosts = get_all_hosts(user_id=session['user_id'])
    result = []
    for host in hosts:
        result.append({
            'id': host['id'], 'name': host['name'], 'ip_address': host['ip_address'],
            'host_type': host['host_type'], 'status': 'available' if host['last_status'] else 'unavailable'
        })
    return jsonify(result)


@app.route('/api/history/<int:host_id>')
@login_required
def api_history(host_id):
    hours = request.args.get('hours', 24, type=int)

    # Проверка принадлежности хоста пользователю
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM hosts WHERE id = ? AND user_id = ?', (host_id, session['user_id']))
    if not cursor.fetchone():
        conn.close()
        return jsonify({'error': 'Access denied'}), 403

    # ИСПРАВЛЕНО: Устанавливаем row_factory до выполнения запроса
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT m.response_time, m.timestamp
        FROM metrics m
        WHERE m.host_id = ? AND m.metric_type = 'icmp_check' 
        AND m.timestamp > datetime('now', ? || ' hours')
        ORDER BY m.timestamp ASC
    ''', (host_id, f'-{hours}'))

    rows = cursor.fetchall()
    conn.close()

    # ИСПРАВЛЕНО: Защита от пустых результатов
    if not rows:
        return jsonify({
            'timestamps': [],
            'response_times': [],
            'statuses': []
        })

    # Используем доступ по индексу для надёжности (row[0] = response_time, row[1] = timestamp)
    return jsonify({
        'timestamps': [str(row[1]) for row in rows],
        'response_times': [row[0] or 0 for row in rows],
        'statuses': [1 if row[0] and row[0] > 0 else 0 for row in rows]
    })


@app.route('/api/alerts')
@login_required
def api_alerts():
    alerts = get_active_alerts()
    # Фильтруем только оповещения по хостам пользователя
    user_hosts = get_all_hosts(user_id=session['user_id'])
    user_host_ids = [h['id'] for h in user_hosts]
    filtered_alerts = [a for a in alerts if a['host_id'] in user_host_ids]
    return jsonify([{'id': a['id'], 'host_name': a['host_name'],
                     'message': a['message'], 'created_at': str(a['created_at'])} for a in filtered_alerts])


@app.route('/api/alerts_history/<int:host_id>')
@login_required
def api_alerts_history(host_id):
    hours = request.args.get('hours', 24, type=int)
    rows = get_alerts_history(host_id, hours)
    return jsonify([dict(row) for row in rows])


@app.route('/api/host_uptime/<int:host_id>')
@login_required
def api_host_uptime(host_id):
    return jsonify({'uptime': get_host_uptime(host_id)})


@app.route('/api/latest_metrics/<int:host_id>')
@login_required
def api_latest_metrics(host_id):
    metrics = get_latest_metrics(host_id)
    return jsonify(metrics)


@app.route('/api/availability/<int:host_id>')
@login_required
def api_availability(host_id):
    hours = request.args.get('hours', 24, type=int)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT last_check as timestamp, is_available
        FROM host_status
        WHERE host_id = ? AND last_check > datetime('now', ? || ' hours')
        ORDER BY last_check
    ''', (host_id, f'-{hours}'))
    rows = cursor.fetchall()
    conn.close()
    return jsonify({
        'timestamps': [str(r['timestamp']) for r in rows],
        'statuses': [r['is_available'] for r in rows]
    })


@app.route('/api/check_now')
@login_required
def api_check_now():
    import subprocess, threading
    threading.Thread(target=lambda: subprocess.run(['python', 'monitor.py', '--once'])).start()
    return jsonify({'status': 'check_started'})


@app.route('/api/add_host', methods=['POST'])
@login_required
def api_add_host():
    data = request.json
    result = add_host(data['name'], data['ip_address'], data['host_type'], session['user_id'])
    if result:
        broadcast_status()
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Хост уже существует'})


def broadcast_status():
    hosts = get_all_hosts(user_id=session.get('user_id'))
    data = [{'id': h['id'], 'name': h['name'], 'ip': h['ip_address'],
             'status': 'available' if h['last_status'] else 'unavailable'} for h in hosts]
    socketio.emit('status_update', data)


@socketio.on('connect')
def handle_connect():
    if 'user_id' in session:
        broadcast_status()


if __name__ == '__main__':
    socketio.run(app, host=WEB_HOST, port=WEB_PORT, debug=WEB_DEBUG)