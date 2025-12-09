from tkinter import Tk, ttk

# Головне вікно
root = Tk()
root.title("OCR Scanner")
root.geometry("1100x750")
root.minsize(900, 600)

# Вирівнювання по центру екрана з невеликим зсувом вгору на 40 пікселів
screen_width = root.winfo_screenwidth()
screen_height = root.winfo_screenheight()
x = (screen_width - 1100) // 2
y = max((screen_height - 750) // 2 - 40, 0)
root.geometry(f"1100x750+{x}+{y}")

root.rowconfigure(1, weight=1)
root.columnconfigure(0, weight=1)

#Теми
theme = {"mode": "light"}
colors = {
    "light": {"bg": "#f2f2f2", "fg": "#000", "entry": "#fff", "button": "#4CAF50", "text_bg": "#ffffff"},
    "dark": {"bg": "#2b2b2b", "fg": "#fff", "entry": "#3c3f41", "button": "#00B894", "text_bg": "#3c3f41"}
}
c = colors[theme["mode"]]

#Notebook (вкладки)
notebook = ttk.Notebook(root)
notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

#Глобальний реєстр віджетів для теми
registered_widgets = {"frames": [], "labels": [], "buttons": [], "entries": []}

def register_widget(widget, type_):
    #Додає віджет до списку для оновлення теми.
    if type_ in registered_widgets:
        registered_widgets[type_].append(widget)

def apply_theme_widgets():
    #Оновлює кольори для всіх зареєстрованих віджетів.
    c = colors[theme["mode"]]
    for f in registered_widgets["frames"]:
        f.configure(bg=c["bg"])
    for lbl in registered_widgets["labels"]:
        lbl.configure(bg=c.get("tile_bg", c["bg"]), fg=c["fg"])
    for btn in registered_widgets["buttons"]:
        btn.configure(bg=c["button"], fg="white", activebackground=c["button"])
    for ent in registered_widgets["entries"]:
        ent.configure(bg=c["entry"], fg=c["fg"], insertbackground=c["fg"])

#Додавання вкладки з кнопкою закриття
def add_closable_tab(title, content_frame):
    """Додає вкладку з можливістю закриття ('✖')."""
    tab_title = f"{title} ✖"
    notebook.add(content_frame, text=tab_title)
    tab_index = notebook.index("end") - 1
    register_widget(content_frame, "frames")

    def on_tab_click(event):
        try:
            clicked_index = notebook.index(f"@{event.x},{event.y}")
            label = notebook.tab(clicked_index, "text")
            if label.endswith("✖"):
                tab_x, tab_width = notebook.bbox(clicked_index)[0], notebook.bbox(clicked_index)[2]
                close_button_x = tab_x + tab_width - 20
                if event.x > close_button_x:
                    notebook.forget(clicked_index)
                else:
                    notebook.select(clicked_index)
            else:
                notebook.select(clicked_index)
        except Exception:
            pass

    notebook.bind("<Button-1>", on_tab_click)

#Основна функція застосування теми
def apply_theme(root, control_frame, widgets, platform_win, notebook_widget):
    global c
    c = colors[theme["mode"]]

    # Головне вікно та фрейми
    root.configure(bg=c["bg"])
    control_frame.configure(bg=c["bg"])

    # Поля вводу
    widgets["search_entry"].configure(bg=c["entry"], fg=c["fg"], insertbackground=c["fg"])

    # Кнопки
    for btn_name in ("photo_btn", "save_btn", "search_btn", "theme_btn", "platform_btn", "history_btn"):
        widgets[btn_name].configure(bg=c["button"], fg="white", activebackground=c["button"])

    # Notebook
    style = ttk.Style()
    style.theme_use("default")
    style.configure("TNotebook", background=c["bg"], borderwidth=0)
    style.configure("TNotebook.Tab", background=c["bg"], foreground=c["fg"], padding=[10,5], borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", c["text_bg"])], foreground=[("selected", c["fg"])])
    notebook_widget.configure(style="TNotebook")

    # Платформи
    if platform_win:
        platform_win.configure(bg=c["bg"])
        for child in platform_win.winfo_children():
            if child.winfo_class() == "TCheckbutton":
                child.configure(style="TCheckbutton")

    # Оновлюємо всі зареєстровані віджети
    apply_theme_widgets()

#Перемикання теми
def toggle_theme(root, control_frame, widgets, platform_win, notebook_widget):
    theme["mode"] = "dark" if theme["mode"] == "light" else "light"
    apply_theme(root, control_frame, widgets, platform_win, notebook_widget)
