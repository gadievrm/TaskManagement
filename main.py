import os
import json
import threading
from datetime import datetime, timedelta
from telebot import TeleBot, types
from dotenv import load_dotenv
from database import (
    init_db,
    add_task,
    get_user_tasks,
    clear_user_tasks,
    delete_user_data,
    add_user_timezone,
    get_user_timezone,
    get_user_archive,
    save_user_reminders,
    get_user_reminders
)
from scheduler import run_scheduler

load_dotenv()
bot = TeleBot(os.getenv("BOT_TOKEN"))

user_data = {}
pending_restart = {}
reply_button_actions = {}

def register_reply_action(label, func):
    reply_button_actions[label] = func

init_db()


#  /start 
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.chat.id
    bot.send_message(user_id, "👋 Привет! Я бот-напоминалка.")
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("➕ Добавить задачу", "📋 Мои задачи", "🌍 Установить часовой пояс")
    markup.add("📦 Архив", "⚙️ Настройки", "🧹 Очистить сообщения", "♻️ Перезапустить бота")
    bot.send_message(user_id, "Выберите действие:", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text in reply_button_actions)
def handle_reply_buttons(message):
    action = reply_button_actions.get(message.text)
    if action:
        action(message)


#  Часовой пояс 
def timezone_cmd(message):
    bot.send_message(message.chat.id, "Введите ваш часовой пояс в формате UTC (например +3, -5):")
    bot.register_next_step_handler(message, set_timezone)

def set_timezone(message):
    user_id = message.chat.id
    try:
        offset = int(message.text)
        add_user_timezone(user_id, offset)
        bot.send_message(user_id, f"✅ Часовой пояс установлен: UTC{offset:+d}")
    except ValueError:
        bot.send_message(user_id, "❌ Неверный формат. Введите, например, +3 или -2.")

register_reply_action("🌍 Установить часовой пояс", timezone_cmd)
bot.message_handler(commands=['timezone'])(timezone_cmd)


#  Добавление задачи 
def add_task_start(message):
    user_id = message.chat.id
    bot.send_message(user_id, "✍️ Введите текст задачи:")
    user_data[user_id] = {}
    bot.register_next_step_handler(message, get_task_text)

def get_task_text(message):
    user_id = message.chat.id

    # Если нажали другую кнопку — отменяем добавление
    if message.text in reply_button_actions:
        bot.send_message(user_id, "🚫 Добавление задачи отменено.")
        user_data.pop(user_id, None)
        reply_button_actions[message.text](message)
        return

    user_data[user_id]['text'] = message.text
    bot.send_message(user_id, "Теперь отправь дату и время в формате dd.mm.yyyy HH:MM")
    bot.register_next_step_handler(message, get_task_date)

def get_task_date(message):
    user_id = message.chat.id

    if message.text.startswith('/'):
        bot.send_message(user_id, "🚫 Добавление задачи отменено.")
        user_data.pop(user_id, None)
        return

    try:
        date_obj = datetime.strptime(message.text, "%d.%m.%Y %H:%M")
        task_text = user_data[user_id]['text']
        tz_offset = int(get_user_timezone(user_id) or 0)
        task_utc = date_obj - timedelta(hours=tz_offset)
        add_task(user_id, task_text, task_utc.strftime("%Y-%m-%d %H:%M"))
        local_time_str = date_obj.strftime("%d.%m.%Y %H:%M")
        bot.send_message(user_id, f"✅ Задача добавлена!\n📝 {task_text}\n⏰ Дата и время: {local_time_str} UTC{tz_offset:+d}\nНапоминания будут приходить по вашему времени.")
        user_data.pop(user_id, None)
    except ValueError:
        bot.send_message(user_id, "❌ Неверный формат даты! Попробуй снова: dd.mm.yyyy HH:MM")
        bot.register_next_step_handler(message, get_task_date)

register_reply_action("➕ Добавить задачу", add_task_start)


#  Просмотр задач 
def show_tasks_cmd(message):
    user_id = message.chat.id
    tasks = get_user_tasks(user_id)
    if not tasks:
        bot.send_message(user_id, "📭 У вас нет активных задач.")
        return
    tz_offset = get_user_timezone(user_id) or 0
    text = "🗓 Ваши задачи:\n\n"
    for t, d in tasks:
        d_obj = datetime.strptime(d, "%Y-%m-%d %H:%M") + timedelta(hours=tz_offset)
        text += f"• {t}\n⏰ {d_obj.strftime('%d.%m.%y %H:%M')}\n\n"
    bot.send_message(user_id, text)

register_reply_action("📋 Мои задачи", show_tasks_cmd)


#  Просмотр архива 
def show_archive_cmd(message):
    user_id = message.chat.id
    archive = get_user_archive(user_id)
    if not archive:
        bot.send_message(user_id, "📭 Архив пуст.")
        return
    tz_offset = get_user_timezone(user_id) or 0
    text = "📦 Архив завершённых задач:\n\n"
    for t, d, comp in archive:
        d_obj = datetime.strptime(d, "%Y-%m-%d %H:%M") + timedelta(hours=tz_offset)
        comp_obj = datetime.strptime(comp, "%Y-%m-%d %H:%M:%S") + timedelta(hours=tz_offset)
        text += f"• {t}\n🕓 План: {d_obj.strftime('%d.%m.%y %H:%M')}\n✅ Завершено: {comp_obj.strftime('%d.%m.%y %H:%M')}\n\n"
    bot.send_message(user_id, text)

register_reply_action("📦 Архив", show_archive_cmd)
register_reply_action("/archive", show_archive_cmd)


#  Настройки 
def settings_menu(message):
    user_id = message.chat.id
    current = get_user_reminders(user_id)
    text = "⚙️ Настройки напоминаний:\n"
    text += f"Текущие интервалы (минуты): {', '.join(map(str, current)) if current else 'по умолчанию: 60, 30, 15'}\n\n"
    text += "Введите интервалы через запятую, например: 120,60,15"
    bot.send_message(user_id, text)
    bot.register_next_step_handler(message, set_reminder_intervals)

def set_reminder_intervals(message):
    user_id = message.chat.id
    try:
        values = [int(x.strip()) for x in message.text.split(",") if x.strip().isdigit()]
        if not values:
            raise ValueError
        save_user_reminders(user_id, values)
        bot.send_message(user_id, f"✅ Интервалы напоминаний сохранены: {', '.join(map(str, values))} мин.")
    except Exception:
        bot.send_message(user_id, "❌ Формат неверный! Введите числа через запятую, например: 60,30,15.")

register_reply_action("⚙️ Настройки", settings_menu)


#Очистка сообщений
def clear_messages(message):
    chat_id = message.chat.id
    bot.send_message(chat_id, "🧹 Очищаю последние сообщения...")
    try:
        for msg_id in range(message.message_id, message.message_id - 100, -1):
            try:
                bot.delete_message(chat_id, msg_id)
            except:
                pass
    except Exception as e:
        print("Ошибка при удалении сообщений:", e)
    bot.send_message(chat_id, "✅ Сообщения очищены.")

register_reply_action("🧹 Очистить сообщения", clear_messages)
bot.message_handler(commands=['clear'])(clear_messages)


#Перезапуск
def restart_command(message):
    user_id = message.chat.id
    pending_restart[user_id] = True
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Да, удалить всё", callback_data="confirm_restart"))
    markup.add(types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_restart"))
    bot.send_message(user_id, "⚠️ Вы уверены, что хотите полностью перезапустить бота?\nВсе данные будут удалены!", reply_markup=markup)

register_reply_action("♻️ Перезапустить бота", restart_command)
bot.message_handler(commands=['restart'])(restart_command)


@bot.callback_query_handler(func=lambda call: call.data in ["confirm_restart", "cancel_restart"])
def handle_restart_callback(call):
    user_id = call.message.chat.id
    if call.data == "confirm_restart" and pending_restart.get(user_id):
        delete_user_data(user_id)
        user_data.pop(user_id, None)
        pending_restart.pop(user_id, None)
        bot.send_message(user_id, "♻️ Все данные удалены. Введите /start, чтобы начать заново.")
    else:
        bot.send_message(user_id, "❌ Перезапуск отменён.")
        pending_restart.pop(user_id, None)


#Фолбэк
@bot.message_handler(func=lambda m: True)
def fallback(message):
    bot.send_message(message.chat.id, "❓ Неизвестная команда. Используйте меню или /start.")


#Запуск
if __name__ == "__main__":
    print("Бот запущен.")
    # Запуск scheduler в отдельном потоке
    threading.Thread(target=run_scheduler, daemon=True).start()
    bot.polling(none_stop=True)
