import sqlite3
import json

def init_db():
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()

    # Таблица активных задач
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    task_text TEXT,
                    due_date TEXT,
                    reminded INTEGER DEFAULT 0
                )''')

    # Таблица архивных задач
    c.execute('''CREATE TABLE IF NOT EXISTS archive (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    task_text TEXT,
                    due_date TEXT,
                    completed_at TEXT
                )''')

    # Таблица пользователей и настроек
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    timezone_offset INTEGER,
                    remind_intervals TEXT
                )''')

    conn.commit()
    conn.close()


#Добавление задачи
def add_task(user_id, text, due_date):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("INSERT INTO tasks (user_id, task_text, due_date) VALUES (?, ?, ?)",
              (user_id, text, due_date))
    conn.commit()
    conn.close()


#Получение активных задач
def get_user_tasks(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("SELECT task_text, due_date FROM tasks WHERE user_id = ?", (user_id,))
    data = c.fetchall()
    conn.close()
    return data


#Получение всех невыполненных задач
def get_due_tasks():
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("SELECT id, user_id, task_text, due_date, reminded FROM tasks")
    data = c.fetchall()
    conn.close()
    return data


#Отметить задачу как уведомлённую
def mark_as_reminded(task_id, reminded_json):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("UPDATE tasks SET reminded = ? WHERE id = ?", (reminded_json, task_id))
    conn.commit()
    conn.close()


#Очистить все задачи пользователя
def clear_user_tasks(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


#Удалить все данные пользователя
def delete_user_data(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE user_id = ?", (user_id,))
    c.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
    c.execute("DELETE FROM archive WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


#Пользователь и часовой пояс
def add_user_timezone(user_id, offset):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO users (user_id, timezone_offset) VALUES (?, ?)", (user_id, offset))
    conn.commit()
    conn.close()


def get_user_timezone(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("SELECT timezone_offset FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


#Архив
def move_to_archive(task_id, user_id, text, due_date):
    from datetime import datetime
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("INSERT INTO archive (user_id, task_text, due_date, completed_at) VALUES (?, ?, ?, ?)",
              (user_id, text, due_date, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")))
    c.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


def get_user_archive(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("SELECT task_text, due_date, completed_at FROM archive WHERE user_id = ? ORDER BY completed_at DESC", (user_id,))
    data = c.fetchall()
    conn.close()
    return data


#Напоминания пользователя
def save_user_reminders(user_id, intervals):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    data = json.dumps(intervals)
    c.execute("INSERT OR REPLACE INTO users (user_id, remind_intervals) VALUES (?, ?)", (user_id, data))
    conn.commit()
    conn.close()


def get_user_reminders(user_id):
    conn = sqlite3.connect("tasks.db")
    c = conn.cursor()
    c.execute("SELECT remind_intervals FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        try:
            return json.loads(row[0])
        except:
            return [60, 30, 15]
    return [60, 30, 15]
