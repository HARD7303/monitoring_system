# monitor.py
import asyncio
import aiohttp
import subprocess
import platform
import sys
import sqlite3
from datetime import datetime
from config import HTTP_TIMEOUT, DB_PATH
from db import get_all_hosts, save_metric, update_host_status, add_alert
from vk_bot import send_alert_vk

def get_cpu_ram_metrics():
    """Сбор CPU и RAM на локальной машине"""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory().percent
        return cpu, ram
    except ImportError:
        try:
            import wmi
            c = wmi.WMI()
            cpu = 0
            for cpu_obj in c.Win32_Processor():
                cpu = cpu_obj.LoadPercentage
            ram = 0
            for os_obj in c.Win32_OperatingSystem():
                total_mem = int(os_obj.TotalVisibleMemorySize) / 1024 / 1024
                free_mem = int(os_obj.FreePhysicalMemory) / 1024 / 1024
                ram = (total_mem - free_mem) / total_mem * 100
            return cpu, ram
        except:
            return None, None

async def check_http(session, host):
    url = f"http://{host['ip_address']}"
    start = datetime.now()
    try:
        async with session.get(url, timeout=HTTP_TIMEOUT) as response:
            response_time = (datetime.now() - start).total_seconds() * 1000
            is_available = 200 <= response.status < 400
            save_metric(host['id'], 'http_check', 1 if is_available else 0,
                        response.status, response_time)
            return {'available': is_available, 'response_time': response_time, 'error': None}
    except asyncio.TimeoutError:
        save_metric(host['id'], 'http_check', 0, 0, HTTP_TIMEOUT * 1000, 'Timeout')
        return {'available': False, 'response_time': HTTP_TIMEOUT * 1000, 'error': 'Timeout'}
    except Exception as e:
        save_metric(host['id'], 'http_check', 0, 0, 0, str(e))
        return {'available': False, 'response_time': 0, 'error': str(e)}

def check_ping(host):
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    try:
        result = subprocess.run(['ping', param, '1', host['ip_address']],
                                capture_output=True, timeout=5)
        is_available = result.returncode == 0
        save_metric(host['id'], 'icmp_check', 1 if is_available else 0)

        response_time = None
        if is_available:
            output = result.stdout.decode('cp866' if platform.system().lower() == 'windows' else 'utf-8')
            if 'время' in output or 'time' in output:
                import re
                match = re.search(r'(?:время|time)[=<](\d+)[мсms]', output)
                if match:
                    response_time = int(match.group(1))
                    save_metric(host['id'], 'icmp_check', 1 if is_available else 0,
                                response_time=response_time)

        return {'available': is_available, 'response_time': response_time}
    except:
        save_metric(host['id'], 'icmp_check', 0, 0, 0, 'Ping timeout')
        return {'available': False, 'response_time': 0}

async def check_host(host):
    if host['host_type'] == 'website':
        async with aiohttp.ClientSession() as session:
            result = await check_http(session, host)
        is_available = result['available']
        response_time = result.get('response_time', 0)
    else:
        result = check_ping(host)
        is_available = result['available']
        response_time = result.get('response_time', 0)

    # Сбор CPU/RAM для локального сервера
    if host['host_type'] == 'server' and host['ip_address'] in ['127.0.0.1', '192.168.0.15']:
        cpu, ram = get_cpu_ram_metrics()
        if cpu is not None:
            save_metric(host['id'], 'cpu_usage', cpu)
            print(f"  📊 {host['name']} - CPU: {cpu}%, RAM: {ram}%")
        if ram is not None:
            save_metric(host['id'], 'ram_usage', ram)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT is_available FROM host_status WHERE host_id = ? ORDER BY last_check DESC LIMIT 1',
                   (host['id'],))
    row = cursor.fetchone()
    previous = row[0] if row else None
    conn.close()

    if previous == 1 and not is_available:
        print(f"🔔 ОПОВЕЩЕНИЕ! {host['name']} НЕДОСТУПЕН")
        add_alert(host['id'], 'outage', f"Хост {host['name']} недоступен")
        send_alert_vk(host['name'], host['ip_address'], "Хост недоступен")
    elif previous == 0 and is_available and previous is not None:
        print(f"🔔 ОПОВЕЩЕНИЕ! {host['name']} ВОССТАНОВЛЕН")
        add_alert(host['id'], 'recovery', f"Хост {host['name']} восстановлен")
        send_alert_vk(host['name'], host['ip_address'], "Хост восстановлен")

    update_host_status(host['id'], is_available)
    return {'host_name': host['name'], 'available': is_available, 'response_time': response_time}

async def run_all_checks():
    hosts = get_all_hosts()  # Без user_id — все хосты всех пользователей
    print(f"[{datetime.now()}] Проверка {len(hosts)} хостов...")
    tasks = [check_host(host) for host in hosts]
    results = await asyncio.gather(*tasks)
    for r in results:
        print(f"  {'✅' if r['available'] else '❌'} {r['host_name']}")
    print(f"[{datetime.now()}] Завершено")
    return results

def run_monitoring():
    asyncio.run(run_all_checks())

if __name__ == "__main__":
    if '--once' in sys.argv:
        print("🔄 Принудительный запуск...")
        asyncio.run(run_all_checks())
        print("✅ Завершено")
        sys.exit(0)
    run_monitoring()