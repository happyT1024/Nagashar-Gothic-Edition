# -*- coding: utf-8 -*-
"""Окно игроков: туман войны и часы цикла. Только просмотр, без управления."""
import tkinter as tk

from ..core.visibility import rotation_for
from ..theme import C
from .maze_widget import render_maze


class PlayerWindow(tk.Toplevel):
    """Второй экран на монитор игроков.

    Подписан на Engine и перерисовывается при любом изменении партии в том же
    цикле событий. Показывает этаж текущей комнаты (иначе этаж мастера) с
    детерминированным поворотом карты; позиция окна запоминается в сейве.
    """

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.engine = app.e
        self.title("НАГАШАР — экран игроков")
        self.configure(bg=C["bg"])
        self.minsize(420, 480)
        geometry = app.player_window_geometry
        if geometry:
            try:
                self.geometry(geometry)
            except tk.TclError:
                self.geometry("820x900")
        else:
            self.geometry("820x900")

        clock_box = tk.Frame(self, bg=C["panel"])
        clock_box.pack(fill="x")
        self.clock_label = tk.Label(clock_box, text="", bg=C["panel"], fg=C["gold"],
                                    font=("Georgia", 34, "bold"))
        self.clock_label.pack(pady=(8, 0))
        self.clock_meta = tk.Label(clock_box, text="", bg=C["panel"], fg=C["muted"],
                                   font=("Segoe UI", 10, "bold"))
        self.clock_meta.pack(pady=(0, 8))
        self.canvas = tk.Canvas(self, bg="#0d080d", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.draw())

        self.shown_floor = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.engine.subscribe(self.refresh)
        self.refresh()

    def refresh(self):
        """Перерисовка по уведомлению Engine: часы и карта игроков."""
        if not self.winfo_exists():
            return
        e = self.engine
        remaining = e.remaining
        self.clock_label.configure(text=e.clock)
        self.clock_meta.configure(
            text=f"ЦИКЛ {e.cycle:02d} · ДО СБРОСА {remaining//60:02d}:{remaining%60:02d}"
        )
        self.draw()

    def draw(self):
        e = self.engine
        floor = e.visibility.current_floor() or e.floors[self.app.level.get()-1]
        self.shown_floor = floor
        rotation = rotation_for(e.seed, e.cycle, floor, e.maze_version)
        render_maze(self.canvas, e, floor, player_view=True,
                    visibility=e.visibility, rotation=rotation)

    def close(self):
        """Закрытие без влияния на партию: отписка, запоминание позиции."""
        self.engine.unsubscribe(self.refresh)
        self.app.player_window_geometry = self.geometry()
        self.app.player_window = None
        self.destroy()
