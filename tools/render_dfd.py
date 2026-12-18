# -*- coding: utf-8 -*-
"""Генерація графічної діаграми потоків даних DFD-1 (dfd.png) для звіту РГР."""

import math
import os
from PIL import Image, ImageDraw, ImageFont


def load_font(size, bold=False, italic=False):
    candidates = []
    if bold:
        candidates = [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\timesbd.ttf"]
    elif italic:
        candidates = [r"C:\Windows\Fonts\ariali.ttf", r"C:\Windows\Fonts\timesi.ttf"]
    else:
        candidates = [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\times.ttf"]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_dashed_rect(draw, box, color, width=3, dash=14, gap=8):
    x1, y1, x2, y2 = box
    # top & bottom
    for y in (y1, y2):
        x = x1
        while x < x2:
            xe = min(x + dash, x2)
            draw.line([(x, y), (xe, y)], fill=color, width=width)
            x += dash + gap
    # left & right
    for x in (x1, x2):
        y = y1
        while y < y2:
            ye = min(y + dash, y2)
            draw.line([(x, y), (x, ye)], fill=color, width=width)
            y += dash + gap


def draw_centered_multiline(draw, box, lines, fonts, colors, line_gap=5):
    x1, y1, x2, y2 = box
    heights = []
    widths = []
    for text, fnt in zip(lines, fonts):
        bb = draw.textbbox((0, 0), text, font=fnt)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    total_h = sum(heights) + line_gap * (len(lines) - 1)
    cy = y1 + (y2 - y1 - total_h) / 2
    for text, fnt, col, w, h in zip(lines, fonts, colors, widths, heights):
        cx = x1 + (x2 - x1 - w) / 2
        draw.text((cx, cy), text, font=fnt, fill=col)
        cy += h + line_gap


def draw_arrow(draw, p_start, p_end, color="#263238", width=3, bidirectional=False, dashed=False):
    x1, y1 = p_start
    x2, y2 = p_end
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
    ux, uy = dx / dist, dy / dist

    if dashed:
        step, gap = 10, 7
        pos = 0.0
        while pos < dist - 10:
            end_pos = min(pos + step, dist - 10)
            draw.line(
                [(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end_pos, y1 + uy * end_pos)],
                fill=color,
                width=width,
            )
            pos += step + gap
    else:
        sx = x1 + (ux * 10 if bidirectional else 0)
        sy = y1 + (uy * 10 if bidirectional else 0)
        ex = x2 - ux * 10
        ey = y2 - uy * 10
        draw.line([(sx, sy), (ex, ey)], fill=color, width=width)

    head_len = 13
    head_w = 6.5
    px, py = -uy, ux
    p_tip = (x2, y2)
    p_b1 = (x2 - ux * head_len + px * head_w, y2 - uy * head_len + py * head_w)
    p_b2 = (x2 - ux * head_len - px * head_w, y2 - uy * head_len - py * head_w)
    draw.polygon([p_tip, p_b1, p_b2], fill=color)

    if bidirectional:
        s_tip = (x1, y1)
        s_b1 = (x1 + ux * head_len + px * head_w, y1 + uy * head_len + py * head_w)
        s_b2 = (x1 + ux * head_len - px * head_w, y1 + uy * head_len - py * head_w)
        draw.polygon([s_tip, s_b1, s_b2], fill=color)


def draw_label_pill(draw, center, text, font, fg="#102027", bg="#FFFFFF", border="#CFD8DC"):
    cx, cy = center
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 7, 3
    rect = (cx - tw / 2 - pad_x, cy - th / 2 - pad_y, cx + tw / 2 + pad_x, cy + th / 2 + pad_y)
    draw.rounded_rectangle(rect, radius=5, fill=bg, outline=border, width=1)
    draw.text((cx - tw / 2, cy - th / 2 - 1), text, font=font, fill=fg)


def draw_datastore(draw, box, lines, fonts, colors):
    x1, y1, x2, y2 = box
    draw.rectangle(box, fill="#FFF8E1", outline=None)
    # Gane-Sarson / Yourdon datastore: top & bottom solid lines + left double bar
    draw.line([(x1, y1), (x2, y1)], fill="#E65100", width=3)
    draw.line([(x1, y2), (x2, y2)], fill="#E65100", width=3)
    draw.line([(x1, y1), (x1, y2)], fill="#E65100", width=3)
    draw.line([(x1 + 12, y1), (x1 + 12, y2)], fill="#E65100", width=2)
    draw.line([(x2, y1), (x2, y2)], fill="#FFB74D", width=1)
    draw_centered_multiline(draw, (x1 + 14, y1, x2, y2), lines, fonts, colors)


def main():
    W, H = 2400, 1400
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = load_font(26, bold=True)
    f_tb = load_font(20, bold=True)
    f_node_b = load_font(21, bold=True)
    f_node = load_font(18, bold=False)
    f_lbl = load_font(16, bold=False)
    f_leg = load_font(17, bold=False)

    # Header title inside canvas
    title = "Діаграма потоків даних (DFD-1) вебзастосунку django.nV та межі довіри TB1–TB3"
    bb = draw.textbbox((0, 0), title, font=f_title)
    draw.text(((W - (bb[2] - bb[0])) / 2, 18), title, font=f_title, fill="#1A237E")

    # Trust boundaries
    tb1_box = (770, 72, 1605, 1265)
    tb2_box = (805, 420, 1575, 1235)
    tb3_box = (1880, 130, 2355, 1180)

    draw.rounded_rectangle(tb1_box, radius=14, fill="#FAFBFD")
    draw_dashed_rect(draw, tb1_box, color="#C62828", width=3, dash=16, gap=9)
    draw.text((790, 82), "Межа довіри TB1: Ізольований контейнер (127.0.0.1:8000)", font=f_tb, fill="#B71C1C")

    draw.rounded_rectangle(tb2_box, radius=12, fill="#F3F6FB")
    draw_dashed_rect(draw, tb2_box, color="#6A1B9A", width=3, dash=12, gap=8)
    draw.text((838, 430), "Межа довіри TB2: Логічне розмежування прав і ролей", font=f_tb, fill="#4A148C")

    draw.rounded_rectangle(tb3_box, radius=12, fill="#FFFDF7")
    draw_dashed_rect(draw, tb3_box, color="#EF6C00", width=3, dash=14, gap=8)
    draw.text((1898, 142), "Межа довіри TB3: Локальні сховища", font=f_tb, fill="#E65100")

    # External entities (Left)
    entities = {
        "E1": ((45, 115, 465, 235), ["E1: Анонімний користувач", "(Веббраузер)"]),
        "E4": ((45, 290, 465, 400), ["E4: Поштовий шлюз SMTP", "(localhost:1025)"]),
        "E2": ((45, 590, 465, 725), ["E2: Автентифікований користувач", "(team_member / project_managers)"]),
        "E3": ((45, 1025, 465, 1155), ["E3: Адміністратор", "(admin_g / is_superuser)"]),
    }
    for key, (box, lines) in entities.items():
        draw.rounded_rectangle(box, radius=38, fill="#ECEFF1", outline="#37474F", width=3)
        draw_centered_multiline(draw, box, lines, [f_node_b, f_node], ["#102027", "#37474F"])

    # Processes (Center)
    processes = {
        "P1": (
            (840, 140, 1540, 310),
            [
                "P1: Автентифікація, реєстрація та сесії",
                "керування профілем і відновлення пароля",
                "(login, register, profile_by_id, reset_password)",
            ],
        ),
        "P2": (
            (840, 490, 1540, 665),
            [
                "P2: Керування проєктами, задачами й нотатками",
                "(project_*, task_*, note_*, dashboard, search)",
            ],
        ),
        "P3": (
            (840, 745, 1540, 915),
            [
                "P3: Обробка та обмін файлами",
                "(upload, download, store_uploaded_file)",
            ],
        ),
        "P4": (
            (840, 1005, 1540, 1185),
            [
                "P4: Адміністрування груп, ролей і конфігурації",
                "(manage_groups, manage_projects, tm_settings)",
            ],
        ),
    }
    for key, (box, lines) in processes.items():
        draw.rounded_rectangle(box, radius=14, fill="#E3F2FD", outline="#1565C0", width=3)
        fnts = [f_node_b] + [f_node] * (len(lines) - 1)
        cols = ["#0D47A1"] + ["#1E3A5F"] * (len(lines) - 1)
        draw_centered_multiline(draw, box, lines, fnts, cols)

    # Data stores (Right)
    stores = {
        "D1": ((1910, 230, 2330, 380), ["D1: Реляційна БД SQLite", "(db.sqlite3: User, Project, Task, File)"]),
        "D2": ((1910, 755, 2330, 905), ["D2: Файлове сховище", "(static/taskManager/uploads/)"]),
        "D3": ((1910, 1015, 2330, 1165), ["D3: Конфігурація і секрети", "(settings.py, ENV, request.META)"]),
    }
    for key, (box, lines) in stores.items():
        draw_datastore(draw, box, lines, [f_node_b, f_node], ["#BF360C", "#4E342E"])

    labels = []

    # Arrows: External <-> Processes (crossing TB1 / TB2)
    # E1 <-> P1 (two parallel horizontal arrows)
    draw_arrow(draw, (465, 158), (840, 158), color="#1B5E20")
    labels.append(((652, 138), "HTTP: логін, реєстрація, forgot_password", f_lbl, "#102027", "#CFD8DC"))

    draw_arrow(draw, (840, 206), (465, 206), color="#1B5E20")
    labels.append(((652, 226), "HTTP: HTML + sessionid (signed_cookies)", f_lbl, "#102027", "#CFD8DC"))

    # P1 -> E4 (SMTP)
    draw_arrow(draw, (840, 285), (465, 345), color="#B71C1C")
    labels.append(((648, 315), "SMTP (без TLS): 6-значний reset_token", f_lbl, "#102027", "#CFD8DC"))

    # E2 -> P1 (profile editing)
    draw_arrow(draw, (465, 610), (840, 298), color="#283593", bidirectional=True)
    labels.append(((632, 468), "HTTP+Cookie: профіль (profile_by_id)", f_lbl, "#102027", "#CFD8DC"))

    # E2 <-> P2
    draw_arrow(draw, (465, 648), (840, 580), color="#283593", bidirectional=True)
    labels.append(((642, 620), "HTTP+Cookie: CRUD проєктів, задач, нотаток", f_lbl, "#102027", "#CFD8DC"))

    # E2 <-> P3
    draw_arrow(draw, (465, 695), (840, 825), color="#283593", bidirectional=True)
    labels.append(((645, 768), "HTTP+Cookie: upload / download файлів", f_lbl, "#102027", "#CFD8DC"))

    # E3 <-> P4
    draw_arrow(draw, (465, 1092), (840, 1092), color="#4A148C", bidirectional=True)
    labels.append(((652, 1068), "HTTP+Cookie: групи, ролі, settings (META)", f_lbl, "#102027", "#CFD8DC"))

    # Internal session context flows P1 -.-> P2, P3, P4 (crossing TB2)
    draw_arrow(draw, (1415, 310), (1415, 490), color="#6A1B9A", dashed=True)
    labels.append(((1415, 375), "контекст request.user / groups / perms", f_lbl, "#4A148C", "#CE93D8"))
    # Clean left channel inside TB1/TB2 for P1 -> P3 and P1 -> P4
    draw.line([(822, 275), (822, 1055)], fill="#7B1FA2", width=2)
    draw_arrow(draw, (822, 830), (840, 830), color="#7B1FA2", width=2)
    draw_arrow(draw, (822, 1055), (840, 1055), color="#7B1FA2", width=2)
    draw.ellipse((817, 270, 827, 280), fill="#7B1FA2")

    # Flows Processes <-> Data Stores (crossing TB3)
    # P1 <-> D1
    draw_arrow(draw, (1540, 210), (1910, 265), color="#37474F", bidirectional=True)
    labels.append(((1728, 215), "ORM SQL: User, UserProfile, MD5-хеші", f_lbl, "#102027", "#CFD8DC"))

    # P1 -> D3
    draw_arrow(draw, (1540, 275), (1910, 1040), color="#5D4037")
    labels.append(((1700, 540), "читання SECRET_KEY, HASHERS", f_lbl, "#102027", "#CFD8DC"))

    # P2 <-> D1
    draw_arrow(draw, (1540, 565), (1910, 315), color="#37474F", bidirectional=True)
    labels.append(((1728, 425), "ORM SQL: CRUD Project, Task, Notes", f_lbl, "#102027", "#CFD8DC"))

    # P3 <-> D1
    draw_arrow(draw, (1540, 775), (1910, 355), color="#37474F", bidirectional=True)
    labels.append(((1740, 650), "сирий SQL INSERT / ORM File", f_lbl, "#102027", "#CFD8DC"))

    # P3 <-> D2
    draw_arrow(draw, (1540, 835), (1910, 835), color="#37474F", bidirectional=True)
    labels.append(((1728, 812), "os.system(mv) / читання з uploads/", f_lbl, "#102027", "#CFD8DC"))

    # P4 <-> D1
    draw_arrow(draw, (1540, 1045), (1910, 375), color="#37474F", bidirectional=True)
    labels.append(((1728, 935), "ORM SQL: Group, users_assigned", f_lbl, "#102027", "#CFD8DC"))

    # P4 -> D3
    draw_arrow(draw, (1540, 1105), (1910, 1105), color="#5D4037")
    labels.append(((1728, 1128), "читання request.META / конфігурації", f_lbl, "#102027", "#CFD8DC"))

    # Second pass: draw all label pills cleanly on top of arrows
    for center, txt, fnt, fg, brd in labels:
        draw_label_pill(draw, center, txt, fnt, fg=fg, border=brd)

    # Legend bar at bottom
    leg_y = 1305
    draw.rounded_rectangle((45, leg_y, 2355, 1378), radius=10, fill="#F5F7F9", outline="#CFD8DC", width=2)
    draw.rounded_rectangle((75, leg_y + 18, 155, leg_y + 54), radius=18, fill="#ECEFF1", outline="#37474F", width=2)
    draw.text((168, leg_y + 24), "Зовнішня сутність (E1–E4)", font=f_leg, fill="#263238")

    draw.rounded_rectangle((455, leg_y + 18, 535, leg_y + 54), radius=8, fill="#E3F2FD", outline="#1565C0", width=2)
    draw.text((548, leg_y + 24), "Процес обробки (P1–P4)", font=f_leg, fill="#263238")

    draw_datastore(draw, (830, leg_y + 18, 920, leg_y + 54), [""], [f_leg], ["#000000"])
    draw.text((933, leg_y + 24), "Сховище даних (D1–D3)", font=f_leg, fill="#263238")

    draw_arrow(draw, (1205, leg_y + 36), (1285, leg_y + 36), color="#263238", width=3, bidirectional=True)
    draw.text((1298, leg_y + 24), "Потоки даних (HTTP / SQL / FS)", font=f_leg, fill="#263238")

    draw_dashed_rect(draw, (1645, leg_y + 18, 1735, leg_y + 54), color="#C62828", width=3, dash=10, gap=6)
    draw.text((1748, leg_y + 24), "Межі довіри (TB1, TB2, TB3)", font=f_leg, fill="#263238")

    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs",
        "stage1_threat_model",
        "dfd.png",
    )
    img.save(out_path, format="PNG", dpi=(300, 300))
    print("Saved DFD image to:", out_path)


if __name__ == "__main__":
    main()
