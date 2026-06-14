# config.py
import os

# ========== НАСТРОЙКИ VK БОТА ==========
# Токен группы VK (получить в Управление сообществом → Работа с API)
VK_BOT_TOKEN = "vk1.a.ktQ5-u2EjO7n7VPa-XvuwdxxqcDL5K_u08zypeY3ElLkKxCPtXWHSq1nJ32B5Jm6SXsnFX9F8sy0242xD0o5lFdvJdvaI5GicvkIlBd38ylD1803dzjikQpzEWbFY2H05BZw71u-8tHEyfOLaM-D2WpfqC1NdTThKO6VLvNkNkX8AzYPl4ad34KHbVoR1mXEvlKeQ9QrYH1sIk5XSnnwqg"

# ID группы VK (цифровой, можно получить в настройках группы)
VK_GROUP_ID = 238646259

# ID администраторов для получения оповещений (можно указать несколько)
VK_ADMIN_ID = 191887547     # Ваш личный ID
VK_ADMIN_IDS = [191887547]   # Список ID администраторов

# ========== НАСТРОЙКИ БАЗЫ ДАННЫХ ==========
DB_PATH = os.path.join(os.path.dirname(__file__), 'monitoring.db')

# ========== НАСТРОЙКИ МОНИТОРИНГА ==========
CHECK_INTERVAL_SECONDS = 30   # 5 минут
HTTP_TIMEOUT = 30              # Таймаут HTTP-запроса (сек)
MAX_RESPONSE_TIME_MS = 5000    # Максимальное нормальное время ответа (мс)

# ========== НАСТРОЙКИ ВЕБ-ИНТЕРФЕЙСА ==========
WEB_HOST = '0.0.0.0'
WEB_PORT = 5000
WEB_DEBUG = True

# ========== ПОРОГИ ДЛЯ АЛЕРТОВ ==========
ALERT_CPU_THRESHOLD = 85      # %
ALERT_MEMORY_THRESHOLD = 85   # %
ALERT_DISK_THRESHOLD = 85     # %