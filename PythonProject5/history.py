import os
import json
from tkinter import *
from tkinter import messagebox, filedialog
from tkinter.ttk import Combobox
from PIL import Image, ImageTk
from ui_config import root, notebook, colors, theme, add_closable_tab, register_widget
from database import *
from ocr import create_tab

auto_delete_month = None  # Для автоматичного видалення
search_entry = None       # Поле пошуку
history_frame = None      # Фрейм списку історії

def open_image_for_editing_tab(filepath):
    #Відкриває зображення для вкладки OCR.
    try:
        img = Image.open(filepath)
        preview = img.copy()
        preview.thumbnail((300, 300))
        photo = ImageTk.PhotoImage(preview)

        conn, cursor = init_db()
        cursor.execute("SELECT text FROM history WHERE filepath=?", (filepath,))
        result = cursor.fetchone()
        conn.close()
        recognized_text = result[0] if result else ""

        create_tab(filepath, recognized_text, photo)
    except FileNotFoundError:
        messagebox.showerror("Помилка", f"Файл не знайдено: {filepath}")
    except Exception as e:
        messagebox.showerror("Помилка", f"Не вдалося відкрити зображення: {e}")

def open_image_in_new_window_event(event, filepath):
    open_image_for_editing_tab(filepath)

# кеш для зображень

photo_cache = {}
def search_history(search_entry_widget, history_frame_widget, sort_by="date DESC"):
    for widget in history_frame_widget.winfo_children(): widget.destroy()  # Очищення фрейма
    query = search_entry_widget.get() if search_entry_widget else ''  # Отримання тексту пошуку
    conn, cursor = init_db()  # Підключення до бази даних
    try:
        if query:
            cursor.execute(f"SELECT id, filepath, text, date FROM history WHERE text LIKE ? ORDER BY {sort_by}",
                           ('%' + query + '%',))  # Вибір рядків з id за запитом
        else:
            cursor.execute(f"SELECT id, filepath, text, date FROM history ORDER BY {sort_by}")  # Вибір всіх рядків
        rows = cursor.fetchall()  # Отримання результатів
    finally:
        conn.close()  # Закриття підключення

    c = colors.get(theme.get("mode", "light"), {})  # Отримання кольорів теми
    c["tile_bg"] = "#ffffff" if theme.get("mode") == "light" else "#3c3f41"  # Колір фону плитки
    c.setdefault("fg", "#000000")

    max_columns = 3  # Кількість колонок
    for col in range(max_columns): history_frame_widget.columnconfigure(col, weight=1)  # Налаштування колонок

    row, col = 0, 0  # Початкові координати
    for record in rows:
        record_id, filepath, text, date = record  # Розпаковка запису
        history_frame_widget.rowconfigure(row, weight=1)  # Налаштування рядка
        tile = Frame(history_frame_widget, bg=c["tile_bg"], relief="raised", bd=2)  # Створення плитки
        tile.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")  # Розміщення плитки
        tile.grid_columnconfigure(0, weight=1)  # Налаштування колонки плитки

        tile.bind("<Button-1>", lambda e, fp=filepath: open_image_for_editing_tab(fp))  # Клік по плитці

        if filepath and os.path.exists(filepath):  # Перевірка наявності фото
            try:
                if filepath not in photo_cache:  # Кешування фото
                    img = Image.open(filepath)
                    img.thumbnail((200, 200), Image.LANCZOS)
                    photo_cache[filepath] = img
                img_label = Label(tile, bg=c["tile_bg"])
                img_label.original_image = photo_cache[filepath]
                photo = ImageTk.PhotoImage(photo_cache[filepath])
                img_label.config(image=photo)
                img_label.image = photo
                img_label.pack(fill="both", expand=True, pady=5)
                img_label.bind("<Button-1>", lambda e, fp=filepath: open_image_for_editing_tab(fp))  # Клік по фото
            except:
                Label(tile, text="[Помилка фото]", bg=c["tile_bg"], fg=c["fg"]).pack(pady=5)  # Помилка фото
        else:
            Label(tile, text="[Немає фото]", bg=c["tile_bg"], fg=c["fg"]).pack(fill="both", expand=True, pady=5)  # Фото відсутнє

        Label(tile, text=f"Дата: {date}", bg=c["tile_bg"], fg=c["fg"]).pack(fill="x", pady=5)  # Відображення дати
        Label(tile, text=f"{text[:50]}{'...' if len(text)>50 else ''}", bg=c["tile_bg"], fg=c["fg"]).pack(fill="x", pady=5)  # Відображення тексту

        del_btn = Button(tile, text="🗑️", bg="red", fg="white",  # Кнопка видалення конкретної плитки
                         command=lambda rid=record_id: delete_single_tile(rid, search_entry_widget, history_frame_widget))
        del_btn.pack(anchor="ne", padx=5, pady=5)  # Розміщення кнопки

        col += 1  # Перехід до наступної колонки
        if col >= max_columns: col = 0; row += 1  # Перехід до наступного рядка


    # Плавне масштабування плиток під ширину фрейма
    def resize_tiles(event=None):
        frame_width = history_frame_widget.winfo_width()
        if frame_width < 200: return
        cols = max(1, frame_width // 250)
        tile_width = frame_width // cols - 20
        for tile in history_frame_widget.winfo_children():
            for w in tile.winfo_children():
                if isinstance(w, Label) and hasattr(w, "original_image"):
                    img = w.original_image.copy()
                    img.thumbnail((tile_width, tile_width), Image.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    w.config(image=photo)
                    w.image = photo
        # Повторно розставляємо плитки
        r, c = 0, 0
        for tile in history_frame_widget.winfo_children():
            tile.grid_configure(row=r, column=c)
            c += 1
            if c >= cols:
                c = 0
                r += 1

    history_frame_widget.bind("<Configure>", resize_tiles)
    resize_tiles()


def delete_single_tile(record_id, search_entry_widget, history_frame_widget):
    #Видаляє один запис історії за ID та оновлює відображення.
    conn, cursor = init_db()
    try:
        cursor.execute("DELETE FROM history WHERE id=?", (record_id,))
        conn.commit()
    finally:
        conn.close()
    search_history(search_entry_widget, history_frame_widget)

def delete_history(period="all", date_from=None, date_to=None):
    conn, cursor = init_db()
    try:
        if period == "today":
            cursor.execute("DELETE FROM history WHERE date >= date('now', 'start of day')")
        elif period == "all":
            cursor.execute("DELETE FROM history")
        elif period == "custom_period":
            if date_from is None or date_to is None:
                messagebox.showerror("Помилка", "Дати не можуть бути порожніми.")
                return
            cursor.execute("DELETE FROM history WHERE date BETWEEN ? AND ?", (date_from, date_to))
        elif period == "auto_delete":
            global auto_delete_month
            if auto_delete_month and hasattr(auto_delete_month, "get"):
                month = auto_delete_month.get()
                if month:
                    cursor.execute("DELETE FROM history WHERE strftime('%m', date) = ?", (month,))
                else:
                    messagebox.showerror("Помилка", "Місяць для автоматичного видалення не вибрано.")
                    return
        conn.commit()
        global search_entry, history_frame
        if search_entry and history_frame:
            search_history(search_entry, history_frame)
    finally:
        conn.close()
#Відображення вкладки історії
def show_history():
    global search_entry, history_frame, auto_delete_month

    c = colors[theme["mode"]]
    c["tile_bg"] = "#ffffff" if theme["mode"] == "light" else "#3c3f41"

    frame = Frame(notebook, bg=c["bg"])
    add_closable_tab(title="Історія", content_frame=frame)
    notebook.select(frame)
    register_widget(frame, "frames")

    control_frame = Frame(frame, bg=c["bg"])
    control_frame.pack(fill="x")
    register_widget(control_frame, "frames")

    # Поле пошуку
    search_entry = Entry(control_frame)
    search_entry.pack(side="left", padx=5, pady=5)
    register_widget(search_entry, "entries")
    search_entry.bind("<Return>", lambda event: search_history(search_entry, history_frame))

    # Кнопки
    btn_search = Button(control_frame, text="🔍 Пошук", command=lambda: search_history(search_entry, history_frame))
    btn_search.pack(side="left", padx=5, pady=5)
    register_widget(btn_search, "buttons")

    btn_sort_date = Button(control_frame, text="Сортувати за датою",
                           command=lambda: search_history(search_entry, history_frame, "date DESC"))
    btn_sort_text = Button(control_frame, text="Сортувати за текстом",
                           command=lambda: search_history(search_entry, history_frame, "text ASC"))
    btn_sort_date.pack(side="left", padx=5, pady=5)
    btn_sort_text.pack(side="left", padx=5, pady=5)
    register_widget(btn_sort_date, "buttons")
    register_widget(btn_sort_text, "buttons")

    btn_export = Button(control_frame, text="📤 Експорт", command=export_history)
    btn_import = Button(control_frame, text="📥 Імпорт", command=import_history)
    btn_export.pack(side="left", padx=5, pady=5)
    btn_import.pack(side="left", padx=5, pady=5)
    register_widget(btn_export, "buttons")
    register_widget(btn_import, "buttons")

    # Меню видалення
    delete_menu = Menu(frame, tearoff=0)
    btn_delete = Button(control_frame, text="🗑️ Видалити",
                        command=lambda: delete_menu.post(btn_delete.winfo_rootx(),
                                                        btn_delete.winfo_rooty() + btn_delete.winfo_height()))
    btn_delete.pack(side="left", padx=5, pady=5)
    register_widget(btn_delete, "buttons")

    delete_menu.add_command(label="Видалити за сьогодні", command=lambda: delete_history("today"))
    delete_menu.add_command(label="Видалити за певний період", command=show_custom_date_picker)
    delete_menu.add_command(label="Видалити всі записи", command=lambda: delete_history("all"))
    delete_menu.add_command(label="Автоматичне видалення", command=show_auto_delete_picker)

    # === Canvas + вертикальний Scrollbar ===
    canvas = Canvas(frame, bg=c["bg"], highlightthickness=0)
    v_scrollbar = Scrollbar(frame, orient="vertical", command=canvas.yview)
    v_scrollbar.pack(side="right", fill="y")
    canvas.configure(yscrollcommand=v_scrollbar.set)
    canvas.pack(fill="both", expand=True, side="left")

    # Frame всередині Canvas — саме туди додаємо плитки (grid)
    history_frame = Frame(canvas, bg=c["bg"])
    window_id = canvas.create_window((0, 0), window=history_frame, anchor="nw")

    register_widget(history_frame, "frames")

    # При зміні розміру canvas — підлаштовуємо внутрішній віконний width
    def _on_canvas_config(e):
        # встановлюємо ширину вікна canvas, щоб history_frame розширився разом з canvas
        canvas.itemconfig(window_id, width=e.width)
        # оновлюємо scrollregion після зіміни розміру
        canvas.configure(scrollregion=canvas.bbox("all"))

    canvas.bind("<Configure>", _on_canvas_config)

    # Коли history_frame змінюється (додавання/видалення плиток) — оновлюємо scrollregion
    def _on_frame_config(e):
        canvas.configure(scrollregion=canvas.bbox("all"))

    history_frame.bind("<Configure>", _on_frame_config)

    # Збережемо посилання для глобального доступу (як раніше)
    globals()["history_frame"] = history_frame

    # Завантаження історії
    search_history(search_entry, history_frame)


def export_history():
    conn, cursor = init_db()
    try:
        cursor.execute("SELECT filepath, text, date FROM history")
        data = [{"filepath": r[0], "text": r[1], "date": r[2]} for r in cursor.fetchall()]
        filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON файли", "*.json")])
        if filename:
            with open(filename, "w", encoding="utf-8") as outfile:
                json.dump(data, outfile, ensure_ascii=False, indent=4)
            messagebox.showinfo("Експорт", "Історію експортовано успішно!")
    finally:
        conn.close()

def import_history():
    conn, cursor = init_db()
    try:
        filename = filedialog.askopenfilename(filetypes=[("JSON файли", "*.json")])
        if filename:
            with open(filename, "r", encoding="utf-8") as infile:
                data = json.load(infile)
                for entry in data:
                    if isinstance(entry, list) and len(entry) == 3:
                        cursor.execute("INSERT INTO history (filepath, text, date) VALUES (?, ?, ?)",
                                       (entry[0], entry[1], entry[2]))
                    elif isinstance(entry, dict) and "filepath" in entry and "text" in entry and "date" in entry:
                        cursor.execute("INSERT INTO history (filepath, text, date) VALUES (?, ?, ?)",
                                       (entry["filepath"], entry["text"], entry["date"]))
                conn.commit()
            messagebox.showinfo("Імпорт", "Історію імпортовано успішно!")
            show_history()
    finally:
        conn.close()


# Вікна для видалення за датами / місяцем

def show_custom_date_picker():
    top = Toplevel(root)
    top.title("Вибір періоду")
    Label(top, text="Дата початку (РРРР-ММ-ДД):").pack(padx=10, pady=5)
    start_entry = Entry(top)
    start_entry.pack(padx=10, pady=5)
    Label(top, text="Дата кінця (РРРР-ММ-ДД):").pack(padx=10, pady=5)
    end_entry = Entry(top)
    end_entry.pack(padx=10, pady=5)

    def confirm():
        start, end = start_entry.get(), end_entry.get()
        if not start or not end:
            messagebox.showerror("Помилка", "Будь ласка, заповніть обидві дати.")
            return
        delete_history("custom_period", start, end)
        top.destroy()

    Button(top, text="Підтвердити", command=confirm).pack(padx=10, pady=5)

def show_auto_delete_picker():
    top = Toplevel(root)
    top.title("Автоматичне видалення")
    Label(top, text="Виберіть місяць для видалення:").pack(padx=10, pady=5)
    global auto_delete_month
    auto_delete_month = Combobox(top, values=[f"{i:02}" for i in range(1, 13)])
    auto_delete_month.pack(padx=10, pady=5)
    auto_delete_month.set("01")

    def confirm():
        if not auto_delete_month.get():
            messagebox.showerror("Помилка", "Місяць не вибрано.")
            return
        delete_history("auto_delete")
        top.destroy()

    Button(top, text="Підтвердити", command=confirm).pack(padx=10, pady=5)
