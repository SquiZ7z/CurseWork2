from tkinter import *
from PIL import Image, ImageTk, ImageEnhance, ImageFilter
import pytesseract
import webbrowser
import os
from tkinter import  filedialog, messagebox
from datetime import datetime
from ui_config import *
from ai_analysis import analyze_text, summarize_text, sentiment_text
#Конфігурація OCR
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

#OCR-препроцесинг
def preprocess_image(img):
    return ImageEnhance.Contrast(img.convert("L").filter(ImageFilter.SHARPEN)).enhance(2)

def create_tab(path, text, img_preview):
    c = colors[theme["mode"]]

    frame = Frame(notebook, bg=c["bg"])
    frame.columnconfigure(0, weight=1)
    frame.columnconfigure(1, weight=1)

    #   Прев'ю зображення
    lbl_img = Label(frame, image=img_preview, bg=c["bg"])
    lbl_img.image = img_preview
    lbl_img.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
    #   Текст OCR + Scrollbar
    txt_frame = Frame(frame, bg=c["bg"])
    txt_frame.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
    txt_frame.rowconfigure(0, weight=1)
    txt_frame.columnconfigure(0, weight=1)

    txt = Text(
        txt_frame,
        wrap="word",
        bg=c["text_bg"],
        fg=c["fg"],
        insertbackground=c["fg"]
    )
    txt.grid(row=0, column=0, sticky="nsew")

    # Скролбар для OCR-тексту
    txt_scroll = Scrollbar(txt_frame, orient="vertical", command=txt.yview)
    txt_scroll.grid(row=0, column=1, sticky="ns")
    txt.configure(yscrollcommand=txt_scroll.set)

    # Вставка OCR-тексту
    txt.insert("1.0", text)

    # Додавання вкладки
    add_closable_tab(title=os.path.basename(path), content_frame=frame)
    notebook.select(frame)
    #   Результат аналізу (з прокруткою)

    result_frame = Frame(frame, bg=c["bg"])
    result_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=5, pady=5)
    result_frame.rowconfigure(0, weight=1)
    result_frame.columnconfigure(0, weight=1)

    result_box = Text(result_frame, wrap="word", state="disabled", bg="#f8f8f8")
    result_box.grid(row=0, column=0, sticky="nsew")

    result_scroll = Scrollbar(result_frame, orient="vertical", command=result_box.yview)
    result_scroll.grid(row=0, column=1, sticky="ns")
    result_box.configure(yscrollcommand=result_scroll.set)


    #   Функція форматування результатів

    def show_result(output):
        lines = output.split("\n")
        formatted = []
        section = ""

        for line in lines:
            if "Мова:" in line or "Довжина:" in line or "Слів:" in line or "Речень:" in line:
                formatted.append(line)
                formatted.append("-" * 50)
            elif "Частини мови:" in line or "Ключові слова:" in line:
                section = line
                formatted.append("\n" + section)
            else:
                formatted.append(line)

        result_text = "\n".join(formatted)

        result_box.config(state="normal")
        result_box.delete("1.0", "end")
        result_box.insert("1.0", result_text)
        result_box.config(state="disabled")


    #   Кнопки аналізу

    btn_frame = Frame(frame, bg=c["bg"])
    btn_frame.grid(row=2, column=0, columnspan=2, pady=5)

    Button(btn_frame, text="🧠 Аналіз тексту", width=20,
           command=lambda: show_result(analyze_text(txt.get("1.0", "end-1c")))).grid(row=0, column=0, padx=5)

    Button(btn_frame, text="📝 Резюме", width=20,
           command=lambda: show_result(summarize_text(txt.get("1.0", "end-1c")))).grid(row=0, column=1, padx=5)

    Button(btn_frame, text="💬 Емоції", width=20,
           command=lambda: show_result(sentiment_text(txt.get("1.0", "end-1c")))).grid(row=0, column=2, padx=5)

    # Правильне розтягання всіх елементів
    frame.rowconfigure(1, weight=1)
    frame.columnconfigure(0, weight=1)
    frame.columnconfigure(1, weight=1)

def get_search_query(search_entry):
    q = search_entry.get().strip()
    if not q and notebook.tabs():
        active_tab = notebook.nametowidget(notebook.select())
        children = active_tab.winfo_children()
        if len(children) > 1:  # Перевіряємо, чи є фрейм для тексту
            text_frame = children[1]
            text_widget = text_frame.winfo_children()[0] # Отримуємо текстовий віджет
            if isinstance(text_widget, Text):
                q = text_widget.get("1.0", "end").strip()
    return q

def select_images(cursor, conn):
    for p in filedialog.askopenfilenames(filetypes=[("Image Files","*.png *.jpg *.jpeg")]):
        img = Image.open(p)
        preview = img.copy()
        preview.thumbnail((300,300))
        ph = ImageTk.PhotoImage(preview)
        text = pytesseract.image_to_string(preprocess_image(img), lang="ukr+eng")
        create_tab(p, text, ph)
        cursor.execute("INSERT INTO history(filepath,text,date) VALUES(?,?,?)",
                       (p, text, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()

def save_to_file():
    if not notebook.tabs():
        messagebox.showwarning("Увага","Немає вкладки")
        return
    active_tab = notebook.nametowidget(notebook.select())
    text_widget = None
    for child in active_tab.winfo_children():
        if child.winfo_class() == 'Frame':
            for sub_child in child.winfo_children():
                if sub_child.winfo_class() == 'Text':
                    text_widget = sub_child
                    break
            if text_widget:
                break
        elif child.winfo_class() == 'Text':
            text_widget = child
            break

    if text_widget:
        content = text_widget.get("1.0","end").strip()
        if content:
            f = filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("Text","*.txt")])
            if f:
                open(f,"w",encoding="utf-8").write(content)
                messagebox.showinfo("OK","Збережено")

# Платформи пошуку
platforms = {
    "Google":     BooleanVar(value=True),
    "DuckDuckGo": BooleanVar(value=False),
    "Telegram":   BooleanVar(value=False),
    "Twitter":    BooleanVar(value=False),
    "Facebook":   BooleanVar(value=False),
    "Мультипошук":BooleanVar(value=False),
}

def run_search(search_entry):
    q = get_search_query(search_entry)
    if not q:
        messagebox.showwarning("Увага","Немає тексту")
        return
    sel = [n for n,v in platforms.items() if v.get()] or ["Google"]
    mapping = {
        "Google":     f"https://www.google.com/search?q={q}",
        "DuckDuckGo": f"https://duckduckgo.com/?q={q}",
        "Telegram":   f"https://t.me/s/{q.replace(' ','%20')}",
        "Twitter":    f"https://twitter.com/search?q={q}",
        "Facebook":   f"https://www.facebook.com/search/top?q={q}"
    }
    urls = []
    if "Мультипошук" in sel:
        urls = list(mapping.values())
    else:
        for name in sel:
            if name in mapping: urls.append(mapping[name])
    for u in urls:
        webbrowser.open_new_tab(u)