# -*- coding: utf-8 -*-
"""Генерація графічної схеми дерева атак (attack_tree.png) для Розділу 1 звіту РГР."""

import os
from PIL import Image, ImageDraw, ImageFont


def load_font(size, bold=False):
    candidates = (
        [r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_box(draw, box, lines, fonts, fill="#FFFFFF", outline="#000000", width=3, text_color="#000000", line_gap=5):
    draw.rectangle(box, fill=fill, outline=outline, width=width)
    x1, y1, x2, y2 = box
    heights, widths = [], []
    for txt, fnt in zip(lines, fonts):
        bb = draw.textbbox((0, 0), txt, font=fnt)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    total_h = sum(heights) + line_gap * (len(lines) - 1)
    cy = y1 + (y2 - y1 - total_h) / 2
    for txt, fnt, w, h in zip(lines, fonts, widths, heights):
        cx = x1 + (x2 - x1 - w) / 2
        draw.text((cx, cy), txt, font=fnt, fill=text_color)
        cy += h + line_gap


def draw_gate(draw, center, text, font):
    cx, cy = center
    rx, ry = 46, 22
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill="#FFFFFF", outline="#000000", width=3)
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw / 2, cy - th / 2 - 2), text, font=font, fill="#000000")


def main():
    W, H = 2200, 920
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_root_b = load_font(26, bold=True)
    f_root = load_font(22, bold=False)
    f_gate = load_font(21, bold=True)
    f_node_b = load_font(21, bold=True)
    f_node = load_font(19, bold=False)
    f_leaf = load_font(18, bold=False)

    # Root goal node
    root_box = (520, 30, 1680, 150)
    draw_box(
        draw,
        root_box,
        [
            "Мета: Отримати адміністративний контроль над django.nV",
            "Мінімальні витрати: C_root = min(1,0; 1,5; 2,0; 4,0) = 1,0 год",
        ],
        [f_root_b, f_root],
        width=4,
    )

    # OR gate under root
    or_center = (1100, 215)
    draw.line([(1100, 150), (1100, 193)], fill="#000000", width=3)
    draw_gate(draw, or_center, "OR", f_gate)

    # 4 branches
    centers_x = [290, 830, 1370, 1910]
    bus_y = 278
    draw.line([(1100, 237), (1100, bus_y)], fill="#000000", width=3)
    draw.line([(centers_x[0], bus_y), (centers_x[-1], bus_y)], fill="#000000", width=3)
    for cx in centers_x:
        draw.line([(cx, bus_y), (cx, 325)], fill="#000000", width=3)

    branches = [
        (
            centers_x[0],
            [
                "Гілка 1 (T-02, Mass Assignment)",
                "Реєстрація суперкористувача",
                "через UserForm [C = 1,0 год]",
                "НАЙДЕШЕВШИЙ ШЛЯХ",
            ],
            [f_node_b, f_node, f_node, f_node_b],
            4,
            [
                ["Виявити не виключені", "поля auth.User", "(0,5 год)"],
                ["POST /register/ із", "is_superuser=True", "(0,5 год)"],
            ],
        ),
        (
            centers_x[1],
            [
                "Гілка 2 (T-03, IDOR + CSRF)",
                "Захоплення акаунта admin",
                "через /profile/1",
                "[C = 1,5 год]",
            ],
            [f_node_b, f_node, f_node, f_node_b],
            3,
            [
                ["Визначити user_id=1", "адміністратора", "(0,5 год)"],
                ["POST /profile/1 із", "новим паролем", "(1,0 год)"],
            ],
        ),
        (
            centers_x[2],
            [
                "Гілка 3 (T-01, RBAC POST)",
                "Підвищення власних прав",
                "у /manage_groups/",
                "[C = 2,0 год]",
            ],
            [f_node_b, f_node, f_node, f_node_b],
            3,
            [
                ["Акаунт team_member", "+ знання маршруту", "(1,5 год)"],
                ["POST /manage_groups/", "accesslevel=admin_g", "(0,5 год)"],
            ],
        ),
        (
            centers_x[3],
            [
                "Гілка 4 (T-09, Cookie / RCE)",
                "Підробка signed_cookies",
                "через SECRET_KEY",
                "[C = 4,0 год]",
            ],
            [f_node_b, f_node, f_node, f_node_b],
            3,
            [
                ["Отримати SECRET_KEY", "із settings.py", "(1,0 год)"],
                ["Підписати сесію або", "Pickle-об’єкт", "(3,0 год)"],
            ],
        ),
    ]

    bw = 490
    for cx, lines, fnts, border_w, leaves in branches:
        b_box = (cx - bw // 2, 325, cx + bw // 2, 505)
        draw_box(draw, b_box, lines, fnts, width=border_w)

        # AND gate below branch
        and_c = (cx, 575)
        draw.line([(cx, 505), (cx, 553)], fill="#000000", width=3)
        draw_gate(draw, and_c, "AND", f_gate)

        # 2 leaves
        leaf_y_bus = 635
        lx1, lx2 = cx - 125, cx + 125
        draw.line([(cx, 597), (cx, leaf_y_bus)], fill="#000000", width=3)
        draw.line([(lx1, leaf_y_bus), (lx2, leaf_y_bus)], fill="#000000", width=3)
        draw.line([(lx1, leaf_y_bus), (lx1, 680)], fill="#000000", width=3)
        draw.line([(lx2, leaf_y_bus), (lx2, 680)], fill="#000000", width=3)

        lw = 236
        for lx, l_lines in ((lx1, leaves[0]), (lx2, leaves[1])):
            l_box = (lx - lw // 2, 680, lx + lw // 2, 830)
            draw_box(draw, l_box, l_lines, [f_leaf] * len(l_lines), width=2)

    # Bottom note
    note = "Контрзаходи: Гілка 1 -> R-02 (UserForm fields); Гілка 2 -> R-03 (profile_by_id); Гілка 3 -> R-01 (manage_groups); Гілка 4 -> R-09 (ENV + JSONSerializer)"
    bb = draw.textbbox((0, 0), note, font=f_node)
    draw.text(((W - (bb[2] - bb[0])) / 2, 868), note, font=f_node, fill="#000000")

    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs",
        "stage1_threat_model",
        "attack_tree.png",
    )
    img.save(out_path, format="PNG", dpi=(300, 300))
    print("Saved attack tree:", out_path)


if __name__ == "__main__":
    main()
