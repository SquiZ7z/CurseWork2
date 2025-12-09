from database import init_db
from history import show_history
from ocr import select_images, save_to_file
from ui_manager import create_control_panel, create_platform_menu
from ui_config import *

# Підключення до бази
conn, cursor = init_db()

# Панель керування
control_frame, widgets, search_entry, platform_btn, theme_btn = \
create_control_panel(root, cursor, conn)

platform_win = create_platform_menu(root, platform_btn)

# Кнопка теми
widgets["theme_btn"].configure(command=lambda: toggle_theme(root, control_frame, widgets, platform_win, notebook))

# Гарячі клавіші
keymap = {'o': lambda: select_images(cursor, conn), 's': save_to_file, 'f': show_history}
root.bind_all('<KeyPress>', lambda e: keymap.get(e.keysym.lower(), lambda: None)() if e.state & 0x4 else None)

# Застосування початкової теми
apply_theme(root, control_frame, widgets, platform_win, notebook)

# Основний цикл
root.mainloop()
conn.close()
