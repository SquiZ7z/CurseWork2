import sqlite3
from datetime import datetime

#Конфігурація БД
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    # Одна таблиця history для всіх записів
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filepath TEXT,
            text TEXT,
            date TEXT
        )
    ''')
    conn.commit()
    return conn, cursor

def save_result(conn, cursor, filepath, text):
    # Вставка нового запису в таблицю history
    cursor.execute("INSERT INTO history(filepath, text, date) VALUES(?, ?, ?)",
                   (filepath, text, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()

def get_results(conn, cursor):
    # Отримання всіх записів з таблиці history, відсортованих за датою
    cursor.execute("SELECT filepath, text, date FROM history ORDER BY date DESC")
    return cursor.fetchall()

# Ініціалізація БД
if __name__ == "__main__":
    conn, cursor = init_db()

    # Збереження тестового результату
    save_result(conn, cursor, "path/to/image.jpg", "Текст, що було розпізнано")

    # Отримання результатів
    results = get_results(conn, cursor)
    print(results)  # Виводить результати, повинні містити filepath, text і date

    # Закриття з'єднання після використання
    conn.close()