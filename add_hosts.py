# add_hosts.py
from db import add_host, get_all_hosts

# Список хостов для добавления
# Формат: (название, IP-адрес, тип)
# тип может быть: 'server' (сервер) или 'website' (сайт)

hosts_to_add = [
    ("Яндекс", "ya.ru", "website"),
    ("Google", "google.com", "website"),
    ("Mail.ru", "mail.ru", "website"),
    ("ВКонтакте", "vk.com", "website"),
    ("GitHub", "github.com", "website"),
    ("Локальный сервер", "127.0.0.1", "server"),
    ("Роутер", "192.168.1.1", "server"),
    ("Принтер", "192.168.1.100", "server"),
]

print("🔄 Добавление хостов...\n")

for name, ip, host_type in hosts_to_add:
    result = add_host(name, ip, host_type)
    if result:
        print(f"✅ Добавлен: {name} ({ip}) - тип: {host_type}")
    else:
        print(f"❌ Ошибка: {name} ({ip}) - уже существует или неверный формат")

print("\n📋 Текущий список хостов:")
hosts = get_all_hosts()
for h in hosts:
    print(f"   {h['id']}. {h['name']} ({h['ip_address']}) - {h['host_type']}")