import schedule
import time
from datetime import datetime, timedelta
from database import get_due_tasks, mark_as_reminded, get_user_timezone, get_user_reminders, move_to_archive
from telebot import TeleBot
import os, json
from dotenv import load_dotenv

load_dotenv()
bot = TeleBot(os.getenv("BOT_TOKEN"))

def run_scheduler():
    def check_tasks():
        tasks = get_due_tasks()
        now_utc = datetime.utcnow()

        for task_id, user_id, text, due_date, reminded_json in tasks:
            try:
                tz_offset = get_user_timezone(user_id) or 0
                task_time = datetime.strptime(due_date, "%Y-%m-%d %H:%M")  # UTC
                local_task_time = task_time + timedelta(hours=tz_offset)
                local_now = now_utc + timedelta(hours=tz_offset)

                reminders = get_user_reminders(user_id)
                reminded = json.loads(reminded_json) if reminded_json else []

                for mins in reminders:
                    if mins in reminded:
                        continue
                    local_remind_time = local_task_time - timedelta(minutes=mins)
                    if local_now >= local_remind_time and local_now < local_remind_time + timedelta(minutes=1):
                        bot.send_message(user_id, f"🔔 Напоминание за {mins} мин: {text}")
                        reminded.append(mins)

                if reminded:
                    mark_as_reminded(task_id, json.dumps(reminded))

                # Доброе утро в 8:00
                if local_now.hour == 8 and local_now.date() == local_task_time.date():
                    bot.send_message(user_id, f"🔔 Доброе утро! Сегодня задача: {text}")

                # Перенос в архив
                if local_now > local_task_time:
                    move_to_archive(task_id, user_id, text, due_date)

            except Exception as e:
                print("Ошибка уведомления:", e)

    schedule.every(1).minutes.do(check_tasks)

    while True:
        schedule.run_pending()
        time.sleep(10)
