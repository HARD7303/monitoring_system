# create_db.py
import sqlite3

DB_NAME = "monitoring.db"


def create_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Таблица users (НОВАЯ)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица hosts
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hosts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            ip_address TEXT NOT NULL,
            host_type TEXT DEFAULT 'server',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # Таблица metrics
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host_id INTEGER NOT NULL,
            metric_type TEXT NOT NULL,
            metric_value REAL,
            status_code INTEGER,
            response_time REAL,
            error_message TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (host_id) REFERENCES hosts(id)
        )
    ''')

    # Таблица host_status
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS host_status (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host_id INTEGER NOT NULL,
            is_available INTEGER NOT NULL,
            last_check TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (host_id) REFERENCES hosts(id)
        )
    ''')

    # Таблица alerts
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            host_id INTEGER NOT NULL,
            alert_type TEXT NOT NULL,
            message TEXT NOT NULL,
            is_resolved INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP,
            FOREIGN KEY (host_id) REFERENCES hosts(id)
        )
    ''')

    # Добавляем тестового пользователя (admin / admin123)
    import hashlib
    import secrets

    def hash_password(password):
        salt = secrets.token_hex(16)
        pwdhash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return f"{salt}${pwdhash.hex()}"

    try:
        cursor.execute('''
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        ''', ('admin', 'admin@netwatch.local', hash_password('admin123')))
        print("✅ Создан тестовый пользователь: admin / admin123")
    except sqlite3.IntegrityError:
        print("ℹ️ Тестовый пользователь уже существует")

    # Добавляем тестовые хосты для admin (user_id = 1)
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    admin = cursor.fetchone()
    if admin:
        admin_id = admin[0]
        test_hosts = [
            
            ('Локальный хост', '127.0.0.1', 'server', admin_id),
            ('Мой компьютер', '192.168.0.15', 'server', admin_id),
            ('Устройство .10', '192.168.0.10', 'device', admin_id),
            ('Устройство .11', '192.168.0.11', 'device', admin_id),
            ('Шлюз', '192.168.0.100', 'gateway', admin_id),
        ]
        for name, ip, host_type, uid in test_hosts:
            cursor.execute('''
                INSERT OR IGNORE INTO hosts (name, ip_address, host_type, user_id)
                VALUES (?, ?, ?, ?)
            ''', (name, ip, host_type, uid))
        print(f"✅ Добавлены тестовые хосты для пользователя admin (ID: {admin_id})")

    conn.commit()
    conn.close()

    print("\n✅ База данных 'monitoring.db' успешно создана/обновлена!")
    print("✅ Таблицы: users, hosts, metrics, host_status, alerts")
    print("✅ Тестовый пользователь: admin / admin123")


if __name__ == "__main__":
    create_database()