@echo off
echo 🚀 Запуск NetWatch...

start "NetWatch Web Server" cmd /k "cd /d C:\monitoring_system && py app.py"
timeout /t 2 /nobreak >nul

start "NetWatch Monitor" cmd /k "cd /d C:\monitoring_system && py monitor.py"
timeout /t 2 /nobreak >nul

start "NetWatch VK Bot" cmd /k "cd /d C:\monitoring_system && py vk_bot.py"

echo ✅ Все компоненты запущены!
echo 📊 Откройте браузер: http://localhost:5000
echo 🔑 Логин: admin, Пароль: admin123
pause