# -*- coding: utf-8 -*-
"""Общий виджет отрисовки лабиринта: используется экранами мастера и игроков."""
from ..constants import (
    BONUS_ROOMS, BOSS_ROOMS, CENTER, FLOORS, MINIBOSS_ROOMS, STARTS, VERSION
)
from ..core.visibility import CURRENT, VISITED, Visibility, rotate_pos
from ..theme import C

PLAYER_VISITED_FILL = "#2b1e27"
PLAYER_CURRENT_FILL = "#47304a"


def render_maze(canvas, engine, floor_id, *, art=None, selected_prisoner=None,
                player_view=False, visibility=None, rotation=0):
    """Рисует этаж floor_id на canvas.

    Возвращает (room_hitboxes, token_hitboxes, board_rect) для обработки
    событий мыши вызывающей стороной. Режим игрока (player_view=True): туман
    войны — только отмеченные ведущим комнаты, поворот карты на rotation
    градусов; без токенов, маркеров, подписей слоёв и статистики.
    """
    if player_view:
        return _render_player_view(canvas, engine, floor_id, visibility, rotation, art)
    c = canvas
    c.delete("all")
    room_hitboxes = []
    token_hitboxes = []

    w = max(c.winfo_width(), 420)
    h = max(c.winfo_height(), 420)
    if art is not None:
        c.create_image(w/2, h/2, image=art)

    margin_x = 24
    top = 18
    bottom = 34
    board = max(260, min(w-2*margin_x, h-top-bottom-12))
    cell = board / 7
    gx = (w-board)/2
    gy = top + max(0, (h-top-bottom-board)/2)
    wall_width = max(2, int(cell*0.045))
    board_rect = (gx, gy, gx+board, gy+board)

    c.create_rectangle(2, 2, w-3, h-3, outline="#69454d", width=1)
    c.create_rectangle(gx-10, gy-10, gx+board+10, gy+board+10,
                       fill="#201219", outline=C["gold"], width=2)
    c.create_rectangle(gx-5, gy-5, gx+board+5, gy+board+5,
                       outline="#674043", width=1)

    pos_to_room, room_to_pos = engine.current_layout(floor_id)
    active = engine.active_passages(floor_id)
    maze_entry = engine.maze_data[FLOORS.index(floor_id)]
    has_starts = bool(maze_entry.get("has_starts", floor_id != "Г"))
    level = engine.floor_number(floor_id)

    for (x, y), rid in pos_to_room.items():
        x0, y0 = gx+x*cell, gy+y*cell
        x1, y1 = x0+cell, y0+cell
        room_hitboxes.append((x0, y0, x1, y1, floor_id, rid, level))

        if rid == CENTER:
            fill = C["center"]
        elif rid in BOSS_ROOMS:
            fill = C["boss"]
        elif rid in BONUS_ROOMS:
            fill = C["bonus"]
        else:
            layer = int(rid[1])
            number = int(rid[3:])
            if layer == 3 and has_starts and number in STARTS:
                fill = C["start"]
            elif layer in MINIBOSS_ROOMS and number in MINIBOSS_ROOMS[layer]:
                fill = C["miniboss"]
            else:
                fill = {1:C["s1"], 2:C["s2"], 3:C["s3"]}[layer]

        c.create_rectangle(x0, y0, x1, y1, fill=fill, outline=fill, width=0)

        cp = engine.party_checkpoint
        if cp and cp.get("floor") == floor_id:
            cp_layer = int(cp.get("layer", 3))
            cp_room = int(cp.get("room", 0))
            cp_id = CENTER if cp_layer == 0 else f"С{cp_layer}-{cp_room:02d}"
            if rid == cp_id:
                c.create_rectangle(x0+3, y0+3, x1-3, y1-3,
                                   outline="#f2d27b", width=max(2, int(cell*0.035)))

        if rid == CENTER:
            dest = engine.next_floor(floor_id)
            label = "ВЫХОД" if dest is None else f"↓ {engine.floor_number(dest)}"
            c.create_text((x0+x1)/2, (y0+y1)/2, text=label,
                          fill="#fff0ff", font=("Georgia", max(8, int(cell*0.22)), "bold"))
        else:
            layer = int(rid[1])
            number = int(rid[3:])
            fs1 = max(7, min(13, int(cell*0.18)))
            fs2 = max(9, min(17, int(cell*0.25)))
            c.create_text((x0+x1)/2, y0+cell*0.36, text=f"С{layer}",
                          fill="#eadbd6", font=("Georgia", fs1, "bold"))
            c.create_text((x0+x1)/2, y0+cell*0.68, text=f"{number:02d}",
                          fill="#fff1e9", font=("Georgia", fs2, "bold"))
            marker = None
            if rid in BOSS_ROOMS:
                marker = "Б"
            elif rid in BONUS_ROOMS:
                marker = "+"
            elif layer in MINIBOSS_ROOMS and number in MINIBOSS_ROOMS[layer]:
                marker = "мБ"
            elif layer == 3 and has_starts and number in STARTS:
                marker = "СТ"
            if marker:
                c.create_text(x1-cell*0.18, y0+cell*0.17, text=marker,
                              fill="#fff2d6",
                              font=("Segoe UI", max(7, int(cell*0.15)), "bold"))

    for y in range(7):
        for x in range(7):
            rid = pos_to_room[(x, y)]
            x0, y0 = gx+x*cell, gy+y*cell
            if x < 6:
                other = pos_to_room[(x+1, y)]
                if tuple(sorted((rid, other))) not in active:
                    c.create_line(x0+cell, y0, x0+cell, y0+cell,
                                  fill=C["wall"], width=wall_width)
            if y < 6:
                other = pos_to_room[(x, y+1)]
                if tuple(sorted((rid, other))) not in active:
                    c.create_line(x0, y0+cell, x0+cell, y0+cell,
                                  fill=C["wall"], width=wall_width)

    c.create_rectangle(gx, gy, gx+board, gy+board, outline=C["gold"], width=wall_width+1)

    occupied = {}
    slots = [(0.76, 0.24), (0.24, 0.24), (0.76, 0.76),
             (0.24, 0.76), (0.50, 0.50), (0.50, 0.24),
             (0.50, 0.76), (0.24, 0.50), (0.76, 0.50)]
    for prisoner_index, prisoner in enumerate(engine.prisoners):
        if prisoner.get("escaped") or prisoner["floor"] != floor_id:
            continue
        rid = CENTER if int(prisoner["layer"]) == 0 else (
            f'С{int(prisoner["layer"])}-{int(prisoner["room"]):02d}'
        )
        if rid not in room_to_pos:
            continue
        px0, py0 = room_to_pos[rid]
        key = (floor_id, rid)
        slot = occupied.get(key, 0)
        occupied[key] = slot + 1
        ox, oy = slots[slot % len(slots)]
        px = gx+(px0+ox)*cell
        py = gy+(py0+oy)*cell
        radius = max(8, min(16, cell*0.22))
        is_selected = selected_prisoner == prisoner_index
        outline = "#ffffff" if is_selected else "#2b220c"
        c.create_oval(px-radius, py-radius, px+radius, py+radius,
                      fill=C["prisoner"], outline=outline, width=2 if is_selected else 1,
                      tags=("prisoner_token", f"prisoner_{prisoner_index}"))
        c.create_text(px, py, text=prisoner["name"][:1].upper(),
                      fill="#241c0a",
                      font=("Segoe UI", max(7, int(radius*1.05)), "bold"),
                      tags=("prisoner_token", f"prisoner_{prisoner_index}"))
        hit_radius = radius + 6
        token_hitboxes.append({
            "index": prisoner_index,
            "x1": px-hit_radius, "y1": py-hit_radius,
            "x2": px+hit_radius, "y2": py+hit_radius
        })

    reachable, center_open, active_count = engine.floor_route_status(floor_id)
    if not has_starts:
        status = f"ПРОХОДЫ {active_count} · ЦЕНТР {'ДОСТУПЕН' if center_open else 'ЗАКРЫТ'} · СТАРТОВЫХ КОМНАТ НЕТ"
    else:
        status = (f"СТАРТОВЫХ ТОЧЕК {reachable}/4 · БОССЫ 4 · "
                  f"ПОДХОДЫ {engine.boss_approach_summary(floor_id)} · ПРОХОДЫ {active_count}")
    c.create_text(w/2, h-14, text=f"v{VERSION} · {status}", fill="#e2c9b0",
                  font=("Segoe UI", max(8, min(11, int(cell*0.13))), "bold"))

    return room_hitboxes, token_hitboxes, board_rect


def _render_player_view(canvas, engine, floor_id, visibility, rotation, art):
    """Экран игроков: скрытые комнаты не рисуются, посещённые — тусклые без
    стен, текущая — со светящимися стенами; из подписей только номер комнаты."""
    c = canvas
    c.delete("all")
    room_hitboxes = []
    if visibility is None:
        visibility = Visibility()

    w = max(c.winfo_width(), 420)
    h = max(c.winfo_height(), 420)
    if art is not None:
        c.create_image(w/2, h/2, image=art)

    margin_x = 24
    top = 18
    bottom = 34
    board = max(260, min(w-2*margin_x, h-top-bottom-12))
    cell = board / 7
    gx = (w-board)/2
    gy = top + max(0, (h-top-bottom-board)/2)
    wall_width = max(2, int(cell*0.045))
    board_rect = (gx, gy, gx+board, gy+board)

    c.create_rectangle(2, 2, w-3, h-3, outline="#69454d", width=1)
    c.create_rectangle(gx-10, gy-10, gx+board+10, gy+board+10,
                       fill="#201219", outline=C["gold"], width=2)
    c.create_rectangle(gx-5, gy-5, gx+board+5, gy+board+5,
                       outline="#674043", width=1)

    pos_to_room, _ = engine.current_layout(floor_id)
    visited, current = visibility.floor_state(floor_id)
    level = engine.floor_number(floor_id)
    number_font = max(9, min(17, int(cell*0.25)))

    for (x, y), rid in pos_to_room.items():
        if rid == current:
            state = CURRENT
        elif rid in visited:
            state = VISITED
        else:
            continue
        dx, dy = rotate_pos(x, y, rotation)
        x0, y0 = gx+dx*cell, gy+dy*cell
        x1, y1 = x0+cell, y0+cell
        room_hitboxes.append((x0, y0, x1, y1, floor_id, rid, level))
        if state == CURRENT:
            glow_width = max(3, int(cell*0.07))
            c.create_rectangle(x0, y0, x1, y1, fill=PLAYER_CURRENT_FILL,
                               outline=C["glow"], width=glow_width)
            c.create_rectangle(x0+glow_width+1, y0+glow_width+1,
                               x1-glow_width-1, y1-glow_width-1,
                               outline="#e59ab2", width=1)
            text_fill = "#fff1e9"
        else:
            c.create_rectangle(x0, y0, x1, y1, fill=PLAYER_VISITED_FILL,
                               outline=PLAYER_VISITED_FILL, width=0)
            text_fill = C["muted"]
        if rid == CENTER:
            label = CENTER
            font = ("Georgia", max(7, int(cell*0.16)), "bold")
        else:
            label = f"{int(rid[3:]):02d}"
            font = ("Georgia", number_font, "bold")
        c.create_text((x0+x1)/2, (y0+y1)/2, text=label, fill=text_fill, font=font)

    c.create_rectangle(gx, gy, gx+board, gy+board, outline=C["gold"], width=wall_width+1)

    return room_hitboxes, [], board_rect
