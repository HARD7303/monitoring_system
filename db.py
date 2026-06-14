# db.py
import sqlite3
from config import DB_PATH


def get_db_connection():
    """Возвращает соединение с БД с row_factory = sqlite3.Row"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ========== ФУНКЦИИ ДЛЯ ПОЛЬЗОВАТЕЛЕЙ ==========
def get_user_by_username(username):
    """Получение пользователя по имени"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, email, password_hash FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    return user


def get_user_by_id(user_id):
    """Получение пользователя по ID"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, email FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user


def create_user(username, email, password_hash):
    """Создание нового пользователя"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        ''', (username, email, password_hash))
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return user_id
    except sqlite3.IntegrityError:
        conn.close()
        return None


# ========== СУЩЕСТВУЮЩИЕ ФУНКЦИИ (ОБНОВЛЕНЫ С УЧЁТОМ user_id) ==========
def get_all_hosts(user_id=None):
    """Получение всех хостов (для конкретного пользователя, если указан)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    if user_id:
        cursor.execute('''
            SELECT h.id, h.name, h.ip_address, h.host_type, h.is_active, h.created_at,
                   hs.is_available as last_status
            FROM hosts h
            LEFT JOIN (
                SELECT host_id, is_available
                FROM host_status
                WHERE (host_id, last_check) IN (
                    SELECT host_id, MAX(last_check)
                    FROM host_status
                    GROUP BY host_id
                )
            ) hs ON h.id = hs.host_id
            WHERE h.user_id = ? AND h.is_active = 1
            ORDER BY h.name
        ''', (user_id,))
    else:
        cursor.execute('''
            SELECT h.id, h.name, h.ip_address, h.host_type, h.is_active, h.created_at,
                   hs.is_available as last_status
            FROM hosts h
            LEFT JOIN (
                SELECT host_id, is_available
                FROM host_status
                WHERE (host_id, last_check) IN (
                    SELECT host_id, MAX(last_check)
                    FROM host_status
                    GROUP BY host_id
                )
            ) hs ON h.id = hs.host_id
            WHERE h.is_active = 1
            ORDER BY h.name
        ''')
    hosts = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return hosts


def add_host(name, ip_address, host_type, user_id):
    """Добавление нового хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO hosts (name, ip_address, host_type, user_id)
            VALUES (?, ?, ?, ?)
        ''', (name, ip_address, host_type, user_id))
        conn.commit()
        host_id = cursor.lastrowid
        conn.close()
        return host_id
    except sqlite3.IntegrityError:
        conn.close()
        return None


def delete_host(host_id, user_id):
    """Удаление хоста (мягкое удаление)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE hosts SET is_active = 0
        WHERE id = ? AND user_id = ?
    ''', (host_id, user_id))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


def get_host_history(host_id, hours=24):
    """Получение истории метрик для хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT response_time, timestamp
        FROM metrics
        WHERE host_id = ? AND metric_type = 'icmp_check'
        AND timestamp > datetime('now', ? || ' hours')
        ORDER BY timestamp ASC
    ''', (host_id, f'-{hours}'))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_dashboard_stats(user_id=None):
    """Получение статистики для дашборда"""
    conn = get_db_connection()
    cursor = conn.cursor()

    if user_id:
        cursor.execute('''
            SELECT COUNT(*) as total_hosts,
                   SUM(CASE WHEN hs.is_available = 1 THEN 1 ELSE 0 END) as available_hosts,
                   SUM(CASE WHEN hs.is_available = 0 OR hs.is_available IS NULL THEN 1 ELSE 0 END) as unavailable_hosts,
                   ROUND(AVG(CASE WHEN hs.is_available = 1 THEN 1 ELSE 0 END) * 100, 1) as uptime,
                   (SELECT COUNT(*) FROM alerts WHERE is_resolved = 0) as active_alerts
            FROM hosts h
            LEFT JOIN (
                SELECT host_id, is_available
                FROM host_status
                WHERE (host_id, last_check) IN (
                    SELECT host_id, MAX(last_check)
                    FROM host_status
                    GROUP BY host_id
                )
            ) hs ON h.id = hs.host_id
            WHERE h.user_id = ? AND h.is_active = 1
        ''', (user_id,))
    else:
        cursor.execute('''
            SELECT COUNT(*) as total_hosts,
                   SUM(CASE WHEN hs.is_available = 1 THEN 1 ELSE 0 END) as available_hosts,
                   SUM(CASE WHEN hs.is_available = 0 OR hs.is_available IS NULL THEN 1 ELSE 0 END) as unavailable_hosts,
                   ROUND(AVG(CASE WHEN hs.is_available = 1 THEN 1 ELSE 0 END) * 100, 1) as uptime,
                   (SELECT COUNT(*) FROM alerts WHERE is_resolved = 0) as active_alerts
            FROM hosts h
            LEFT JOIN (
                SELECT host_id, is_available
                FROM host_status
                WHERE (host_id, last_check) IN (
                    SELECT host_id, MAX(last_check)
                    FROM host_status
                    GROUP BY host_id
                )
            ) hs ON h.id = hs.host_id
            WHERE h.is_active = 1
        ''')

    stats = dict(cursor.fetchone())
    conn.close()
    return stats


def get_active_alerts():
    """Получение активных оповещений"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, a.host_id, a.message, a.created_at, h.name as host_name
        FROM alerts a
        JOIN hosts h ON a.host_id = h.id
        WHERE a.is_resolved = 0
        ORDER BY a.created_at DESC
    ''')
    alerts = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return alerts


def get_host_uptime(host_id):
    """Расчёт uptime для хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT 
            ROUND(SUM(CASE WHEN is_available = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as uptime
        FROM host_status
        WHERE host_id = ?
        AND last_check > datetime('now', '-7 days')
    ''', (host_id,))
    row = cursor.fetchone()
    conn.close()
    return row['uptime'] if row and row['uptime'] else 0


def get_latest_metrics(host_id):
    """Получение последних метрик CPU/RAM для хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT metric_value FROM metrics 
        WHERE host_id = ? AND metric_type = 'cpu_usage' 
        ORDER BY timestamp DESC LIMIT 1
    ''', (host_id,))
    cpu_row = cursor.fetchone()

    cursor.execute('''
        SELECT metric_value FROM metrics 
        WHERE host_id = ? AND metric_type = 'ram_usage' 
        ORDER BY timestamp DESC LIMIT 1
    ''', (host_id,))
    ram_row = cursor.fetchone()

    conn.close()
    return {
        'cpu': round(cpu_row['metric_value'], 1) if cpu_row else None,
        'ram': round(ram_row['metric_value'], 1) if ram_row else None
    }


def get_alerts_history(host_id, hours=24):
    """Получение истории оповещений для хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, a.message, a.created_at, h.name as host_name
        FROM alerts a
        JOIN hosts h ON a.host_id = h.id
        WHERE a.host_id = ? AND a.created_at > datetime('now', ? || ' hours')
        ORDER BY a.created_at DESC
        LIMIT 20
    ''', (host_id, f'-{hours}'))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def save_metric(host_id, metric_type, metric_value, status_code=0, response_time=0, error_message=''):
    """Сохранение метрики"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO metrics (host_id, metric_type, metric_value, status_code, response_time, error_message)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (host_id, metric_type, metric_value, status_code, response_time, error_message))
    conn.commit()
    conn.close()


def update_host_status(host_id, is_available):
    """Обновление статуса хоста"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO host_status (host_id, is_available, last_check)
        VALUES (?, ?, CURRENT_TIMESTAMP)
    ''', (host_id, 1 if is_available else 0))
    conn.commit()
    conn.close()


def add_alert(host_id, alert_type, message):
    """Добавление нового оповещения"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO alerts (host_id, alert_type, message, is_resolved, created_at)
        VALUES (?, ?, ?, 0, CURRENT_TIMESTAMP)
    ''', (host_id, alert_type, message))
    conn.commit()
    conn.close()