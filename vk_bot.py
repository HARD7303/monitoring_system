# vk_bot.py
import vk_api
import time
from datetime import datetime
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from config import VK_BOT_TOKEN, VK_GROUP_ID, VK_ADMIN_ID
from db import get_all_hosts, get_dashboard_stats, get_active_alerts


def send_alert_vk(host_name, ip_address, message):
    try:
        vk_session = vk_api.VkApi(token=VK_BOT_TOKEN)
        vk = vk_session.get_api()
        text = f"🚨 АВАРИЯ!\n\n📌 {host_name}\n📍 {ip_address}\n⚠️ {message}\n🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        vk.messages.send(user_id=VK_ADMIN_ID, message=text, random_id=0)
        print(f"✅ Оповещение отправлено: {host_name}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")


def send_message(user_id, message, keyboard=None):
    try:
        vk_session = vk_api.VkApi(token=VK_BOT_TOKEN)
        vk = vk_session.get_api()
        vk.messages.send(user_id=user_id, message=message, random_id=0)
    except Exception as e:
        print(f"❌ Ошибка: {e}")


class VKMonitorBot:
    def __init__(self):
        self.vk_session = vk_api.VkApi(token=VK_BOT_TOKEN)
        self.longpoll = VkBotLongPoll(self.vk_session, VK_GROUP_ID)
        self.init_keyboards()

    def init_keyboards(self):
        self.main_keyboard = VkKeyboard(one_time=False)
        self.main_keyboard.add_button('📊 Статистика', color=VkKeyboardColor.PRIMARY)
        self.main_keyboard.add_button('📋 Список хостов', color=VkKeyboardColor.PRIMARY)
        self.main_keyboard.add_line()
        self.main_keyboard.add_button('⚠️ Активные проблемы', color=VkKeyboardColor.NEGATIVE)
        self.main_keyboard.add_button('➕ Добавить хост', color=VkKeyboardColor.POSITIVE)
        self.main_keyboard.add_line()
        self.main_keyboard.add_button('❓ Помощь', color=VkKeyboardColor.SECONDARY)

    def run(self):
        print("🤖 VK Monitor Bot запущен...")
        while True:
            try:
                for event in self.longpoll.listen():
                    if event.type == VkBotEventType.MESSAGE_NEW and event.from_user:
                        msg = event.object.message
                        user_id = msg['from_id']
                        text = msg['text'].lower()

                        if text in ['статистика', '/stats']:
                            stats = get_dashboard_stats()
                            send_message(user_id,
                                         f"📊 Статистика:\nВсего: {stats['total_hosts']}\n✅ Доступно: {stats['available_hosts']}\n❌ Недоступно: {stats['unavailable_hosts']}\n📈 Uptime: {stats['uptime']}%")
                        elif text in ['список хостов', '/list']:
                            hosts = get_all_hosts()
                            if not hosts:
                                send_message(user_id, "Список хостов пуст")
                            else:
                                msg = "📋 Список хостов:\n\n"
                                for h in hosts:
                                    status = "✅ ДОСТУПЕН" if h['last_status'] else "❌ НЕДОСТУПЕН"
                                    msg += f"• {h['name']} ({h['ip_address']}) - {status}\n"
                                send_message(user_id, msg)
                        elif text in ['активные проблемы', '/alerts']:
                            alerts = get_active_alerts()
                            if not alerts:
                                send_message(user_id, "✅ Активных проблем нет")
                            else:
                                msg = "⚠️ Активные проблемы:\n\n"
                                for a in alerts:
                                    msg += f"• {a['host_name']}: {a['message']}\n"
                                send_message(user_id, msg)
                        elif text in ['помощь', '/help']:
                            send_message(user_id, "🤖 Команды:\nстатистика\nсписок хостов\nактивные проблемы\nпомощь")
                        else:
                            send_message(user_id, "Неизвестная команда. Введите 'помощь'")
            except Exception as e:
                print(f"❌ Ошибка: {e}")
                time.sleep(5)


if __name__ == "__main__":
    bot = VKMonitorBot()
    bot.run()