---
title: 'Экран вида для игроков (player view)'
type: 'feature'
ticket: ''
created: '2026-12-04'
status: 'review'
baseline_revision: 'c46a7a5ad4e09ada1c7ec9c2299ac9fe89f758e9'
route: 'full'
route_source: 'auto'
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context:
  - '_bmad-output/specs/spec-player-view/SPEC.md'
  - '_bmad-output/specs/spec-player-view/window-architecture.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Игроки не видят лабиринт, а экран мастера раскрывает всё: боссов, подходы, маршруты. Нужен экран игроков на втором мониторе по спеке `_bmad-output/specs/spec-player-view/SPEC.md` (CAP-1..9).

**Approach:** `Toplevel`, подписанный на `Engine._notify`, рендерит через `render_maze` в режиме игрока: туман войны (текущая/посещённые/скрытые), только номера комнат, без токенов, детерминированный поворот карты кратный 90°. Мастер отмечает комнаты ПКМ на своей карте. Видимость хранится в `Engine` — в сейве и истории отката.

## Boundaries & Constraints

**Always:** только stdlib/tkinter; один `tk.Tk`, один mainloop; видимость и поворот — в `core` без tkinter; переиспользовать `render_maze`; сейвы schema 14 грузятся; в окне игроков из подписей только номер комнаты и часы цикла; позиция окна запоминается; юнит-тесты; коммит каждого изменения в `feature/player-view`.

**Never:** сеть/второй ПК; второй `Tk()`; интерактив в окне игроков; токены персонажей на карте игроков; авто-видимость по токенам; ручной контроль поворота; маркеры боссов/слоёв/статистика в окне игроков; новые зависимости.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Отметка | ПКМ по комнате на карте мастера | Комната — текущая (свечение), прежняя текущая — тусклая; запись в журнал | Клик мимо комнат — no-op |
| Toggle | ПКМ по текущей / по посещённой | Текущая → посещённая; посещённая → скрыта | — |
| Save/load | Отметки, сохранить, перезапустить, загрузить | Картина видимости и позиция окна восстановлены | — |
| Старый сейв | schema 14 без поля видимости | Грузится без ошибок, видимость пустая | Мусор в поле → пустой default |
| Откат | rewind(60) после отметок | Видимость откатывается с историей | Снапшоты без поля → пустая |
| Поворот | Та же/новая конфигурация этажа | Тот же поворот при перерисовках; новая версия — возможно новый поворот; мастер не повёрнут | — |
| Окно закрыто | Действия мастера | Ничего не падает, подписка снята | Повторное открытие восстанавливает картину |

</frozen-after-approval>

## Code Map

- `nagashar/core/engine.py` — `_history_snapshot()` (246), `save()` (270), `load()` (273), `_notify()` расставлен; сюда — состояние видимости и персистентность.
- `nagashar/core/geometry.py` — `INITIAL_POS`, сетка 7×7 для поворота.
- `nagashar/ui/maze_widget.py` — `render_maze()` (9): стены по `active_passages`, подписи/маркеры/токены/статус — расширяется режимом игрока; мастер-режим не менять.
- `nagashar/ui/app.py` — бинды canvas (228), `on_canvas_press` (322), `refresh` (437), `save_path`/`autosave`; сюда — ПКМ-отметка и кнопка окна игроков.
- `nagashar/theme.py` — `C["glow"]` для свечения.
- `test_engine.py` — паттерн тестов, helper `player()`.
- Новые: `nagashar/core/visibility.py`, `nagashar/ui/player_view.py`, `test_player_view.py`.

## Tasks & Acceptance

**Execution:**
- [x] `nagashar/core/visibility.py` — создать чистую логику: `{floor: {"visited": set, "current": rid|None}}`, `toggle(floor, rid)` (новая→посещённая+текущая; текущая→посещённая; посещённая→скрыта), `to_dict/from_dict` (терпимы к мусору), `rotation_for(seed, cycle, floor, maze_version) -> {0,90,180,270}`.
- [x] `nagashar/core/engine.py` — `self.visibility`, `toggle_room_visibility(floor, rid)` (log_event + checkpoint_current + _notify), видимость в `_history_snapshot()`/`rewind()`/`save()`/`load()` как опциональное поле с пустым default.
- [x] `nagashar/ui/maze_widget.py` — параметры `player_view=False, visibility=None, rotation=0`: скрытые не рисуются, посещённые — тусклые без стен с номером, текущая — свечение стен `C["glow"]`; без токенов/маркеров/статуса; поворот — преобразование координат сетки.
- [x] `nagashar/ui/player_view.py` — `PlayerWindow(tk.Toplevel)`: canvas + часы (`clock`/`remaining`), подписка на Engine (отписка при закрытии), этаж = этаж текущей комнаты (иначе этаж мастера), geometry сохраняется.
- [x] `nagashar/ui/app.py` — бинд `<Button-3>` → `toggle_room_visibility` по hitbox; кнопка «Экран игроков»; геометрия окна в сейве (вне history).
- [x] `test_player_view.py` — тесты: toggle-семантика; rewind восстанавливает; save/load round-trip; schema-14 без поля; rotation детерминизм и смена с версией; GUI-smoke (Tk) с `skipTest` без дисплея.

**Acceptance Criteria:**
- Given окно игроков открыто, when ПКМ по комнате карты мастера, then комната светится в окне игроков, прежняя текущая тусклая, в журнале запись — без действий в окне игроков.
- Given отметки, when сохранить, перезапустить, загрузить, then картина и позиция окна восстановлены.
- Given сейв schema 14 без видимости, when загрузка, then без ошибок, пустая карта игроков.
- Given реконфигурация этажа, when перерисовка, then поворот игроков детерминирован от новой версии, карта мастера не повёрнута.
- Given любое изменение Engine, when `_notify`, then окно игроков перерисовано в том же цикле событий.

## Implementation Notes

- `core/visibility.py`: класс `Visibility` (`toggle`, `room_state`, `floor_state`, `current_floor`, `to_dict/from_dict`), `rotation_for(seed, cycle, floor, maze_version)` по формуле из Design Notes, `rotate_pos` для сетки 7×7 (90° `(6-y,x)`, 180° `(6-x,6-y)`, 270° `(y,6-x)`).
- По CAP-4 текущая позиция партии одна на демиплан: `toggle`, делая комнату текущей, снимает `current` на других этажах (комнаты остаются посещёнными); `current_floor()` поэтому однозначен.
- Engine: `self.visibility`; `toggle_room_visibility()` = toggle + `log_event` + `checkpoint_current` + `_notify`. Видимость — верхнеуровневое поле снапшота истории (в `to_dict` множества → отсортированные списки, JSON-безопасно); `rewind()` и `load()` восстанавливают через `Visibility.from_dict(x.get('visibility'))` — снапшоты/сейвы без поля и мусор в поле дают пустую видимость. SCHEMA_VERSION не повышался (14).
- `render_maze(..., player_view=False, visibility=None, rotation=0)`: мастер-режим не изменён; режим игрока — `_render_player_view`: скрытые комнаты не рисуются вовсе, посещённые — тусклая заливка без стен с номером, текущая — свечение стен `C["glow"]` с внутренней подсветкой; подписи — только номер (у центра — «ЦЕНТР»); токенов, маркеров, рамки контрольной точки и статус-строки нет; поворот — `rotate_pos` над координатами сетки.
- `ui/player_view.py`: `PlayerWindow(tk.Toplevel)` — часы (`clock`/`remaining` в тех же форматах, что у мастера), canvas с перерисовкой по `<Configure>`, подписка `engine.subscribe(self.refresh)` (отписка в `close()`), этаж = `visibility.current_floor()` иначе этаж мастера, поворот от текущей `maze_version`.
- App: бинд `<Button-3>` → `on_canvas_right_click` (hitbox → `toggle_room_visibility`, клик мимо — no-op); кнопка «Экран игроков» в футере открывает/закрывает окно; `player_window_geometry` — верхнеуровневое поле сейва вне history и вне Engine (UI-состояние), обновляется в `autosave()` при открытом окне и в `PlayerWindow.close()`; при `_load` применяется к открытому окну.
- Проверка: `python3 -m unittest test_engine test_player_view -v` — 21 тест OK (включая GUI-smoke на реальном Tk); `python3 stress_test.py` — exit 0; `python3 /tmp/nagashar_ui_smoke.py` — все проверки прошли; сценарий «отметки → сохранить → перезапуск → загрузить» восстанавливает картину и позицию окна; визуальный рендер обоих canvas через `postscript` подтвердил свечение/тусклые/скрытые, отсутствие маркеров и поворот карты игроков при неповёрнутом мастере.

## Plan Change Log

## Review Triage Log

## Design Notes

- Поворот: `random.Random(f"{seed}:rot:{cycle}:{floor}:{maze_version}").choice((0,90,180,270))`; координаты: 90° `(x,y)->(6-y,x)`, 180° `(6-x,6-y)`, 270° `(y,6-x)`.
- Видимость верхнеуровневая (как `prisoners`), не в `maze_versions`; в снапшоте истории — чтобы `rewind` откатывал её.
- ПКМ, чтобы не конфликтовать с drag&drop токенов на ЛКМ. SCHEMA_VERSION не повышаем: поле опциональное.

## Verification

**Commands:**
- `python3 -m unittest test_engine test_player_view -v` — все зелёные
- `python3 stress_test.py` — exit 0
- `python3 /tmp/nagashar_ui_smoke.py` — прежний UI-smoke не сломан

**Manual checks (if no CLI):**
- Визуально: свечение текущей, тусклые посещённые, нет маркеров/токенов, часы идут.
