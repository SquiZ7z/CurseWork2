from tkinter import *
from tkinter import ttk
from history import show_history
from ocr import select_images, save_to_file, run_search, platforms
from ui_config import register_widget, notebook, add_closable_tab
from ai_analysis import analyze_text, summarize_text, sentiment_text


def create_control_panel(root, cursor, conn):
    # Створення контрольної панелі
    control_frame = Frame(root)
    control_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
    control_frame.columnconfigure(2, weight=1)

    photo_btn = Button(control_frame, text="Завантажити",
                       command=lambda: select_images(cursor, conn))
    photo_btn.grid(row=0, column=0, padx=5)

    save_btn = Button(control_frame, text="Зберегти вкладку", command=save_to_file)
    save_btn.grid(row=0, column=1, padx=5)

    search_entry = Entry(control_frame, font=("Segoe UI", 11))
    search_entry.grid(row=0, column=2, padx=10, sticky="ew")

    platform_btn = Button(control_frame, text="Платформи")
    platform_btn.grid(row=0, column=3, padx=5)

    search_btn = Button(control_frame, text="Пошук",
                        command=lambda: run_search(search_entry))
    search_btn.grid(row=0, column=4, padx=5)

    theme_btn = Button(control_frame, text="Тема")
    theme_btn.grid(row=0, column=5, padx=5)

    history_btn = Button(control_frame, text="Історія", command=show_history)
    history_btn.grid(row=0, column=6, padx=5)

    ai_btn = Button(control_frame, text="Аналіз тексту", command=create_ai_tab)
    ai_btn.grid(row=0, column=7, padx=5)

    widgets = {
        "photo_btn": photo_btn,
        "save_btn": save_btn,
        "search_entry": search_entry,
        "platform_btn": platform_btn,
        "search_btn": search_btn,
        "theme_btn": theme_btn,
        "history_btn": history_btn,
        "ai_btn": ai_btn
    }

    register_widget(control_frame, "frames")
    register_widget(search_entry, "entries")
    for btn in (photo_btn, save_btn, search_btn, platform_btn,
                theme_btn, history_btn, ai_btn):
        register_widget(btn, "buttons")

    return control_frame, widgets, search_entry, platform_btn, theme_btn

def create_platform_menu(root, platform_btn):
    # Створення вікна вибору платформ
    platform_win = Toplevel(root)
    platform_win.withdraw()
    platform_win.overrideredirect(True)
    platform_win.wm_attributes("-topmost", True)

    for i, (name, var) in enumerate(platforms.items()):
        chk = ttk.Checkbutton(platform_win, text=name, variable=var)
        chk.grid(row=i, column=0, sticky="w", padx=10, pady=2)

    def click_outside(event):
        # Якщо клік поза платформами і кнопкою, сховати вікно
        if not (platform_win.winfo_x() <= event.x_root <= platform_win.winfo_x() + platform_win.winfo_width() and
                platform_win.winfo_y() <= event.y_root <= platform_win.winfo_y() + platform_win.winfo_height()) \
           and not (platform_btn.winfo_rootx() <= event.x_root <= platform_btn.winfo_rootx() + platform_btn.winfo_width() and
                    platform_btn.winfo_rooty() <= event.y_root <= platform_btn.winfo_rooty() + platform_btn.winfo_height()):
            platform_win.withdraw()
            root.unbind("<Button-1>", click_outside_id)

    def toggle_platform():
        nonlocal click_outside_id
        if platform_win.winfo_viewable():
            platform_win.withdraw()
            root.unbind("<Button-1>", click_outside_id)
        else:
            x = platform_btn.winfo_rootx()
            y = platform_btn.winfo_rooty() + platform_btn.winfo_height()
            platform_win.geometry(f"200x{len(platforms) * 30}+{x}+{y}")
            platform_win.deiconify()
            click_outside_id = root.bind("<Button-1>", click_outside)

    click_outside_id = None
    platform_btn.configure(command=toggle_platform)
    register_widget(platform_win, "frames")

    return platform_win



def create_ai_tab():
    # Створення вкладки AI аналізу
    tab = Frame(notebook)
    add_closable_tab("Аналіз тексту", tab)

    lbl = Label(tab, text="Введіть текст для аналізу:", font=("Segoe UI", 10))
    lbl.pack(pady=10)

    input_frame = Frame(tab)
    input_frame.pack(padx=10, pady=10, fill="both", expand=True)

    text_box = Text(input_frame, wrap="word", height=12)
    text_box.pack(side=LEFT, fill="both", expand=True)

    input_scroll = Scrollbar(input_frame, command=text_box.yview)
    input_scroll.pack(side=RIGHT, fill="y")
    text_box.config(yscrollcommand=input_scroll.set)

    result_frame = Frame(tab)
    result_frame.pack(padx=10, pady=10, fill="both", expand=True)

    result_box = Text(result_frame, wrap="word", height=10, state="disabled")
    result_box.pack(side=LEFT, fill="both", expand=True)

    result_scroll = Scrollbar(result_frame, command=result_box.yview)
    result_scroll.pack(side=RIGHT, fill="y")
    result_box.config(yscrollcommand=result_scroll.set)

    def show_result(content):
        result_box.config(state="normal")
        result_box.delete("1.0", "end")
        result_box.insert("1.0", content)
        result_box.config(state="disabled")

    btn_frame = Frame(tab)
    btn_frame.pack(pady=10)

    analyze_btn = Button(btn_frame, text="Аналіз",
                         command=lambda: show_result(analyze_text(text_box.get("1.0", "end-1c"))))
    analyze_btn.pack(side=LEFT, padx=5)

    summary_btn = Button(btn_frame, text="Резюме",
                         command=lambda: show_result(summarize_text(text_box.get("1.0", "end-1c"))))
    summary_btn.pack(side=LEFT, padx=5)

    sentiment_btn = Button(btn_frame, text="Емоції",
                           command=lambda: show_result(sentiment_text(text_box.get("1.0", "end-1c"))))
    sentiment_btn.pack(side=LEFT, padx=5)

    register_widget(tab, "frames")
    register_widget(text_box, "textareas")
    register_widget(result_box, "textareas")
    register_widget(btn_frame, "frames")

    for btn in (analyze_btn, summary_btn, sentiment_btn):
        register_widget(btn, "buttons")
