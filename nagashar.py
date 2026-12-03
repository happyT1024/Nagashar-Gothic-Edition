# -*- coding: utf-8 -*-
"""
НАГАШАР — настольный симулятор ведущего, версия 1.5.3
Python 3.10+ · только стандартная библиотека · Tkinter
"""
import json
import copy
import random
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, simpledialog

VERSION = "1.5.3"
FLOORS = list("АБВГДЕЖ")  # постоянные идентификаторы схем, не номера позиций
INITIAL_FLOORS = FLOORS[::-1]  # позиции сверху вниз: Ж Е Д Г В Б А
CORNERS = ((0, 0), (6, 0), (6, 6), (0, 6))
SIZES = {1: 8, 2: 16, 3: 24}
INTERVALS = {1: 60, 2: 240, 3: 480}
STARTS = (4, 10, 16, 22)
BOSS_ROOMS = ("С1-02", "С1-04", "С1-06", "С1-08")
BONUS_ROOMS = ("С1-01", "С1-03", "С1-05", "С1-07")
PASSAGE_COUNT = 54
BOSS_ROOM = "С1-04"  # совместимое значение по умолчанию
MINIBOSS_ROOMS = {
    2: (3, 7, 11, 15),
    3: (5, 11, 17, 23),
}
GENERATOR_MODEL = "R"
GENERATOR_VERSION = 6
SCHEMA_VERSION = 14
HISTORY_MINUTES = 1440
CENTER = "ЦЕНТР"
OPPOSITE = {"N": "S", "E": "W", "S": "N", "W": "E"}
DIR_FROM_DELTA = {(0, -1): "N", (1, 0): "E", (0, 1): "S", (-1, 0): "W"}

C = {
    # Gothic Edition: чёрный камень, бордовый металл, багровая магия и аметист.
    "bg": "#110b10", "panel": "#21151b", "panel2": "#35212a",
    "text": "#f1e5df", "muted": "#b6a0a5", "center": "#702b86",
    "s1": "#293b4b", "s2": "#294239", "s3": "#4b3027",
    "start": "#781d2b", "access": "#8e682d",
    "accent": "#a33b50", "line": "#68404a", "wall": "#c3a998",
    "item": "#e0b85e", "prisoner": "#e6d5f4",
    "boss": "#a93e49", "miniboss": "#81506f", "bonus": "#80602d",
    "gold": "#dfb975", "deep": "#0b070b", "glow": "#c04b70"
}

def ring_coords(r):
    lo, hi = 3-r, 3+r
    points = [(x, lo) for x in range(lo, hi+1)]
    points += [(hi, y) for y in range(lo+1, hi+1)]
    points += [(x, hi) for x in range(hi-1, lo-1, -1)]
    points += [(lo, y) for y in range(hi-1, lo, -1)]
    return points

RCOORD = {1: ring_coords(1), 2: ring_coords(2), 3: ring_coords(3)}
INITIAL_POS = {CENTER: (3, 3)}
for layer, points in RCOORD.items():
    for number, pos in enumerate(points, 1):
        INITIAL_POS[f"С{layer}-{number:02d}"] = pos

def room_layer_room(room_id):
    if room_id == CENTER:
        return 0, 0
    return int(room_id[1]), int(room_id[3:])

def normalize_floor(floor):
    floor = str(floor).strip().upper()
    return floor if floor in FLOORS else FLOORS[0]


import collections
from itertools import product
SPECIAL={1:{2,4,6,8},2:{3,7,11,15},3:{5,11,17,23}}
GEN_CENTER=(0,0)
MODES=('A','B','C')

def coords(r):
    a,b=3-r,3+r
    return [(x,a) for x in range(a,b+1)]+[(b,y) for y in range(a+1,b+1)]+[(x,b) for x in range(b-1,a-1,-1)]+[(a,y) for y in range(b-1,a,-1)]
R={r:coords(r) for r in SIZES}
INDEX={r:{p:i for i,p in enumerate(R[r])} for r in R}
IN={}
for r in (2,3):
    IN[r]={i:next((INDEX[r-1][q] for q in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)] if q in INDEX[r-1]),None) for i,(x,y) in enumerate(R[r])}

def shuffled(r, slots, rng, start_slots=(), include_starts=True):
    result=[None]*SIZES[r]
    special=list(sorted(SPECIAL[r]));rng.shuffle(special)
    for i,n in zip(slots,special): result[i]=n
    if r==3 and include_starts:
        starts=list(sorted(STARTS));rng.shuffle(starts)
        for i,n in zip(start_slots,starts): result[i]=n
    ordinary=[i for i in range(1,SIZES[r]+1)
              if i not in SPECIAL[r] and not(include_starts and r==3 and i in STARTS)]
    rng.shuffle(ordinary)
    for i,n in zip((i for i,x in enumerate(result) if x is None),ordinary):result[i]=n
    return tuple(result)

def special_slots(r, layout):return {i for i,n in enumerate(layout) if n in SPECIAL[r]}
def side_slots(r,s):return range(2*r*s+1,2*r*(s+1))
def gap(r,layout,rng):
    if r==1:return None
    n=SIZES[r];return rng.choice([i for i in range(n) if layout[i] not in SPECIAL[r] and layout[(i+1)%n] not in SPECIAL[r]])

def reconstruct(old,h,rng,has_starts=True):
    lay={} if old is None else dict(old[0]); gaps={} if old is None else dict(old[1])
    before=dict(lay)
    lay[1]=shuffled(1,[1,3,5,7],rng)
    # Keep one boss on each axis; all four normal rooms occupy corners.
    if h%4==0:
        blocked=set() if h%8==0 else {IN[3][i] for i in special_slots(3,lay[3])}
        eligible=[i for i in range(16) if IN[2][i] is not None and lay[1][IN[2][i]] not in SPECIAL[1] and i not in blocked]
        # A bijection to the four S1 corners: all sides choose the same
        # clockwise or counterclockwise corner. Never share a bonus room.
        patterns = [[4*s+delta for s in range(4)] for delta in (1,3)]
        valid = [slots for slots in patterns if all(i in eligible for i in slots)]
        if not valid:
            raise RuntimeError('Не найдено взаимно однозначное соединение С2–С1.')
        slots = rng.choice(valid)
        lay[2]=shuffled(2,slots,rng);gaps[2]=gap(2,lay[2],rng)
    if h%8==0:
        eligible=[i for i in range(24) if IN[3][i] is not None and lay[2][IN[3][i]] not in SPECIAL[2]]
        # Select one miniboss per side, with four different inward destinations.
        choices = [[i for i in side_slots(3,s) if i in eligible] for s in range(4)]
        valid = [positions for positions in product(*choices)
                 if len({IN[3][i] for i in positions}) == 4]
        if not valid:
            raise RuntimeError('Не найдены четыре уникальных входа С3–С2.')
        slots = rng.choice(valid)
        start_slots=([rng.choice([i for i in side_slots(3,s) if i!=slots[s]]) for s in range(4)]
                     if has_starts else [])
        lay[3]=shuffled(3,slots,rng,start_slots,include_starts=has_starts);gaps[3]=gap(3,lay[3],rng)
    gaps[1]=rng.randrange(2)  # parity of the four disjoint bonus–boss pairs
    if old is not None:
        for r in (2,3):
            if h%(4 if r==2 else 8):assert lay[r]==before[r] and gaps[r]==old[1][r]
    return lay,gaps

def makegraph(state,mode,bypass,has_starts=True):
    lay,gaps=state
    g={GEN_CENTER:set(),**{(r,n):set() for r in SIZES for n in range(1,SIZES[r]+1)}}
    def add(a,b):g[a].add(b);g[b].add(a)
    for r in SIZES:
        n=SIZES[r]
        for i in range(n):
            if (i%2==gaps[r] if r==1 else i!=gaps[r]):
                add((r,lay[r][i]),(r,lay[r][(i+1)%n]))
    for n in SPECIAL[1]:add((1,n),GEN_CENTER)
    # Exactly four inward passages per border; ordinary rooms cannot bypass minibosses.
    for r in (2,3):
        targets = set()
        for i,j in IN[r].items():
            if j is None:continue
            a,b=(r,lay[r][i]),(r-1,lay[r-1][j])
            if a[1] in SPECIAL[r]:
                if b[1] in SPECIAL[r-1] or b in targets:
                    raise ValueError(f'Некорректный переход С{r}–С{r-1}: повторная цель или босс.')
                targets.add(b)
                add(a,b)
        if len(targets) != 4:
            raise ValueError(f'С{r}–С{r-1}: требуется четыре уникальных входа.')
    return g

def boss(v):return v[0] and v[1] in SPECIAL[v[0]]
def distances(g):
    d={GEN_CENTER:0};q=collections.deque([GEN_CENTER])
    while q:
        v=q.popleft()
        for u in g[v]:
            if u not in d:d[u]=d[v]+1;q.append(u)
    return d

def fightdist(g):
    # cost of entering boss room, start outside center; reverse shortest paths
    d={GEN_CENTER:0};q=collections.deque([GEN_CENTER])
    while q:
        v=q.popleft();w=int(bool(boss(v)))
        for u in g[v]:
            x=d[v]+w
            if x<d.get(u,999):
                d[u]=x
                if w:q.append(u)
                else:q.appendleft(u)
    return d

def check(g,lay,mode,bypass):
    for r in SIZES:
        assert len(set(lay[r]))==SIZES[r]
        for s in range(4):assert sum(lay[r][i] in SPECIAL[r] for i in side_slots(r,s))==1
        for n in SPECIAL[r]:
            ns=g[r,n];assert sum(a==r for a,b in ns)==(1 if r==1 else 2)
            assert sum(a==r-1 for a,b in ns)==1
            assert all(not boss(v) for v in ns if v[0]!=r)
            assert sum(a>r for a,b in ns)==0
    assert len(g[GEN_CENTER])==4
    assert all(v[0]==1 and boss(v) for v in g[GEN_CENTER])
    assert len(distances(g))==49
    assert all(len(g[v])>0 for v in g)
    for r in (2,3):
        for n in range(1,SIZES[r]+1):
            assert sum(a==r-1 for a,b in g[r,n])==int(n in SPECIAL[r])
        destinations = [v for n in SPECIAL[r] for v in g[r,n] if v[0]==r-1]
        assert len(destinations)==len(set(destinations))==4
    for n in (1,3,5,7):
        ns=g[1,n]
        assert len(ns)==2
        assert sum(a==1 and b in SPECIAL[1] for a,b in ns)==1
        assert sum(a==2 and b in SPECIAL[2] for a,b in ns)==1
    assert sum(map(len,g.values()))//2==PASSAGE_COUNT


def valid_saved_maps(versions):
    """Reject incompatible or damaged graphs, including rewind history."""
    try:
        if not versions: return False
        for entries in versions:
            if len(entries) != 7: return False
            for f, entry in zip(FLOORS, entries):
                if entry.get('generator_model') != GENERATOR_MODEL or entry.get('generator_version') != GENERATOR_VERSION:
                    return False
                if entry.get('has_starts') != (f != 'Г'): return False
                lay = {int(k):tuple(v) for k,v in entry['layout'].items()}
                gaps = {int(k):v for k,v in entry['gaps'].items()}
                expected = makegraph((lay,gaps),'C',0,has_starts=f!='Г')
                def rid(v): return CENTER if v==GEN_CENTER else f'С{v[0]}-{v[1]:02d}'
                edges = {tuple(sorted((rid(a),rid(b)))) for a,ns in expected.items() for b in ns}
                actual = {tuple(sorted(x)) for x in entry['passages_by_room_ids']}
                if actual != edges or len(actual) != PASSAGE_COUNT: return False
                check(expected,lay,'C',0)
                # Explicit checks survive Python's -O mode.
                graph = Engine._graph_from_edges(actual)
                minis = {f'С2-{n:02d}' for n in MINIBOSS_ROOMS[2]}
                if any(len(graph[b]) != 2 or len(graph[b] & set(BONUS_ROOMS)) != 1 or CENTER not in graph[b] for b in BOSS_ROOMS): return False
                if any(len(graph[b]) != 2 or len(graph[b] & set(BOSS_ROOMS)) != 1 or len(graph[b] & minis) != 1 for b in BONUS_ROOMS): return False
                for r in (2,3):
                    destinations = [v for n in MINIBOSS_ROOMS[r] for v in graph[f'С{r}-{n:02d}'] if v.startswith(f'С{r-1}-')]
                    if len(destinations)!=4 or len(set(destinations))!=4: return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, AssertionError, RuntimeError):
        return False


class Engine:
    """Общая партия, стабильные ID демипланов, управляемая реконфигурация."""
    def __init__(self, maze_data=None, seed=None):
        self.seed = random.SystemRandom().getrandbits(63) if seed is None else int(seed)
        self.elapsed = 0
        self.cycle = 1
        self.cycle_started = False
        self.floors = INITIAL_FLOORS[:]
        self.prisoners = []
        self.notes = ''
        self.log = ['[Цикл 1 · 00:00] Нагашар 1.5.3: обходы мини-боссов запрещены на обоих кольцах.']
        self.party_checkpoint = None
        self.completed_floors = []
        self.route = self._route_from(self.floors[4])
        self.maze_data = []
        self.maze_versions = []
        self.maze_version = 0
        self.history = []
        self._reconstruct(full=True)
        self.reset_history()

    def _rng(self, *parts):
        return random.Random(':'.join(map(str, (self.seed, self.cycle, *parts))))

    def _route_from(self, anchor):
        if anchor == 'Г': return ['Г']
        index = self.floors.index(anchor)
        order = self.floors[index:] + self.floors[:index]
        return [f for f in order if f != 'Г' and f not in self.completed_floors] + ['Г']

    def set_initial_route(self, floor):
        if not self.prisoners and self.party_checkpoint is None:
            self.route = self._route_from(floor)

    def _reconstruct(self, full=False):
        hour = self.elapsed // 60
        entries = []
        for f in FLOORS:
            old = None if full or not self.maze_data else self.maze_data[FLOORS.index(f)]
            previous = None if old is None else ({int(k):tuple(v) for k,v in old['layout'].items()}, {int(k):v for k,v in old['gaps'].items()})
            rng = self._rng('layout', f, hour)
            has_starts = f != 'Г'
            bypass = 0  # Neither ring border permits ordinary bypasses
            for attempt in range(500):
                state = reconstruct(previous, 0 if full else hour, rng, has_starts=has_starts)
                lay,gaps = state
                if previous is not None and any(lay[r]==previous[0][r] for r in SIZES if hour % (INTERVALS[r]//60)==0):
                    continue
                g = makegraph(state,'C',bypass,has_starts=has_starts)
                check(g,lay,'C',bypass)
                if sum(len(ns)==1 for v,ns in g.items() if v!=GEN_CENTER)>4:
                    continue
                break
            else:
                raise RuntimeError('Не удалось подобрать допустимую конфигурацию.')
            def rid(v): return CENTER if v==GEN_CENTER else f'С{v[0]}-{v[1]:02d}'
            edges = sorted({tuple(sorted((rid(a),rid(b)))) for a,ns in g.items() for b in ns})
            entries.append(dict(floor=FLOORS.index(f)+1,generator_model=GENERATOR_MODEL,generator_version=GENERATOR_VERSION,has_starts=has_starts,layout=lay,gaps=gaps,bypass=bypass,passages_by_room_ids=edges))
        self.maze_data = entries
        self.maze_versions.append(entries)
        self.maze_version = len(self.maze_versions)-1

    def current_layout(self, floor_id=None):
        f = floor_id or self.floors[4]
        entry = self.maze_data[FLOORS.index(f)]
        pos_to_room = {(3,3):CENTER}
        for r in SIZES:
            values=entry['layout'].get(r,entry['layout'].get(str(r)))
            for p,n in zip(RCOORD[r],values):pos_to_room[p]=f'С{r}-{n:02d}'
        return pos_to_room,{v:k for k,v in pos_to_room.items()}

    def active_passages(self,floor_id):
        return {tuple(x) for x in self.maze_data[FLOORS.index(floor_id)]['passages_by_room_ids']}

    @staticmethod
    def _graph_from_edges(edges):
        graph = {r:set() for r in INITIAL_POS}
        for a,b in edges:graph[a].add(b);graph[b].add(a)
        return graph

    def boss_approach_rooms(self,floor_id,boss_room=BOSS_ROOM):
        return sorted(x for x in self._graph_from_edges(self.active_passages(floor_id))[boss_room] if x.startswith('С1-'))
    def boss_approach_count(self,floor_id,boss_room=BOSS_ROOM):return len(self.boss_approach_rooms(floor_id,boss_room))
    def boss_approach_summary(self,floor_id):return '/'.join(str(self.boss_approach_count(floor_id,r)) for r in BOSS_ROOMS)
    def floor_route_status(self,floor_id):
        edges=self.active_passages(floor_id);g=self._graph_from_edges(edges)
        seen={CENTER};q=[CENTER]
        while q:
            for v in g[q.pop()]-seen:seen.add(v);q.append(v)
        starts = STARTS if floor_id != 'Г' else ()
        return sum(f'С3-{n:02d}' in seen for n in starts), bool(g[CENTER]),len(edges)

    @property
    def clock(self):return f'{self.elapsed//60:02d}:{self.elapsed%60:02d}'
    @property
    def remaining(self):return 1440-self.elapsed
    def log_event(self,text):self.log.append(f'[Цикл {self.cycle} · {self.clock}] {text}')
    def floor_number(self,floor_id):return self.floors.index(floor_id)+1
    def floor_name(self,floor_id):return f'{self.floor_number(floor_id)}·{floor_id}'
    def next_floor(self,floor_id):
        if floor_id=='Г':return None
        if floor_id in self.completed_floors:
            return self.party_checkpoint['floor'] if self.party_checkpoint else self.route[0]
        if floor_id not in self.route:return self.route[0]
        return next((f for f in self.route[self.route.index(floor_id)+1:] if f not in self.completed_floors),'Г')

    def center_transition(self,prisoner,corner=None):
        if prisoner.get('escaped') or int(prisoner['layer'])!=0:raise ValueError('Заключённый должен быть в центре.')
        old=prisoner['floor'];dest=self.next_floor(old)
        if dest is None:
            prisoner['escaped']=True
            self.log_event(f'{prisoner["name"]}: вышел из Нагашара.');self.checkpoint_current();return None
        if corner not in range(1,5):raise ValueError('Выбери один из четырёх углов.')
        rid=self.current_layout(dest)[0][CORNERS[corner-1]]
        prisoner.update(floor=dest,layer=3,room=int(rid[3:]))
        self.log_event(f'{prisoner["name"]}: {old} → {self.floor_name(dest)}/{rid}.')
        self.checkpoint_current();return dest,rid

    def can_secure(self,p):
        # Automatic shared checkpoints exist only at designated S3 starts, never on floor Г.
        if not p or p.get('escaped') or p.get('floor') == 'Г':
            return False
        if int(p.get('layer',3)) != 3 or int(p.get('room',0)) not in STARTS:
            return False
        return p['floor'] in self.route and p['floor'] not in self.completed_floors

    def secure_checkpoint(self,p):
        if not self.can_secure(p):
            return False
        f=p['floor'];i=self.route.index(f)
        self.completed_floors=list(dict.fromkeys(self.completed_floors+self.route[:i]))
        return self.set_party_checkpoint(f,3,int(p['room']),actor=p.get('name','Игрок'),automatic=True)

    def set_party_checkpoint(self,floor,layer,room,actor='Ведущий',automatic=False):
        if floor not in FLOORS or layer not in (0,1,2,3):
            raise ValueError('Неверный этаж или слой контрольной точки.')
        if layer == 0:
            room = 0
        elif not 1 <= int(room) <= SIZES[layer]:
            raise ValueError('Номер комнаты не существует на выбранном слое.')
        room = int(room)
        if automatic and floor in self.route:
            i=self.route.index(floor)
            self.completed_floors=list(dict.fromkeys(self.completed_floors+self.route[:i]))
        else:
            self.completed_floors=[f for f in self.completed_floors if f != floor]
        self.party_checkpoint={'floor':floor,'layer':layer,'room':room}
        for prisoner in self.prisoners:
            prisoner.update(return_floor=floor, return_layer=layer, return_room=room)
        self.route=self._route_from(floor)
        location=CENTER if layer==0 else f'С{layer}-{room:02d}'
        self.log_event(f'{actor}: установлена общая контрольная точка {self.floor_name(floor)}/{location}; пройдено {len(self.completed_floors)}/6. Таймер не изменён.')
        self.checkpoint_current()
        return True

    def respawn_location(self,p):
        if p.get('return_floor') in FLOORS:
            return p['return_floor'],int(p.get('return_layer',3)),int(p.get('return_room',4))
        cp=self.party_checkpoint
        if cp:
            return cp['floor'],int(cp.get('layer',3)),int(cp['room'])
        return p['start_floor'],int(p.get('start_layer',3)),int(p['start_room'])

    def reset_prisoner(self,p,reason='смерть / возврат ведущим'):
        f,layer,n=self.respawn_location(p)
        p.update(floor=f,layer=layer,room=n,escaped=False)
        location=CENTER if layer==0 else f'С{layer}-{n:02d}'
        self.log_event(f'{p["name"]}: возврат {self.floor_name(f)}/{location}; {reason}. Таймер продолжается.')
        self.checkpoint_current()

    def shift_floors(self,manual=False):
        old=self.floors[:];values=[f for f in old if f!='Г'];rng=self._rng('floor-shuffle',self.elapsed,','.join(old))
        rng.shuffle(values)
        if values==[f for f in old if f!='Г']:values[0],values[1]=values[1],values[0]
        values.insert(3,'Г');self.floors=values
        self.log_event(('Ручная' if manual else 'Суточная')+' перестановка: '+' → '.join(values)+'. Г неподвижен.')
    def shift_floors_for_test(self):
        # Не менять маршрут в середине попытки: только положение этажей.
        self.shift_floors(True);self.checkpoint_current()
    def reset_cycle(self,automatic=False):
        self.cycle+=1;self.elapsed=0;self.cycle_started=True
        self.shift_floors()
        base=self.party_checkpoint['floor'] if self.party_checkpoint else self.route[0]
        self.route=self._route_from(base)
        for p in self.prisoners:
            if not p.get('escaped'):
                f,layer,n=self.respawn_location(p);p.update(floor=f,layer=layer,room=n)
        self._reconstruct(full=True)
        self.log_event(('Автоматический' if automatic else 'Ручной')+' суточный сброс: новая конфигурация, возврат к закреплённой точке; память сохранена.')
        if not automatic:self.checkpoint_current()
    def advance(self,minutes):
        minutes=max(0,int(minutes))
        if not minutes:return
        self.checkpoint_current()
        if not self.cycle_started:self.cycle_started=True;self.log_event('Начался общий 24-часовой цикл.')
        for _ in range(minutes):
            self.elapsed+=1
            if self.elapsed>=1440:self.reset_cycle(True)
            elif self.elapsed%60==0:
                layers=[f'С{r}' for r in SIZES if self.elapsed%INTERVALS[r]==0]
                self._reconstruct();self.log_event('Реконфигурация: '+', '.join(layers)+'.')
            self._record_history()
    def full_reset(self):
        roster=copy.deepcopy(self.prisoners)
        self.__init__()
        self.prisoners=roster
        for p in roster:
            for key in ('return_floor','return_layer','return_room'):
                p.pop(key, None)
            p.update(floor=p['start_floor'],layer=int(p.get('start_layer',3)),room=p['start_room'],memory='',escaped=False)
        if roster:self.route=self._route_from(roster[0]['start_floor'])
        self.log_event('Полный сброс: контрольная точка, прогресс, память и заметки очищены.')
        self.reset_history()

    def _history_snapshot(self):
        return dict(elapsed=self.elapsed,cycle=self.cycle,cycle_started=self.cycle_started,floors=self.floors[:],prisoners=copy.deepcopy(self.prisoners),notes=self.notes,log_len=len(self.log),maze_version=self.maze_version,party_checkpoint=copy.deepcopy(self.party_checkpoint),completed_floors=self.completed_floors[:],route=self.route[:])
    def _prune_maze_versions(self):
        used=sorted({x['maze_version'] for x in self.history}|{self.maze_version})
        if len(used)==len(self.maze_versions):return
        mapping={x:i for i,x in enumerate(used)};self.maze_versions=[self.maze_versions[i] for i in used]
        for x in self.history:x['maze_version']=mapping[x['maze_version']]
        self.maze_version=mapping[self.maze_version]
    def _record_history(self):
        self.history.append(self._history_snapshot())
        if len(self.history)>HISTORY_MINUTES+1:self.history.pop(0);self._prune_maze_versions()
    def checkpoint_current(self):
        snap=self._history_snapshot()
        if self.history:self.history[-1]=snap
        else:self.history=[snap]
    def reset_history(self):
        self.maze_versions=[self.maze_data];self.maze_version=0;self.history=[self._history_snapshot()]
    def rewind(self,minutes=60):
        minutes=max(1,int(minutes))
        if len(self.history)<=minutes:return False
        idx=len(self.history)-1-minutes;s=copy.deepcopy(self.history[idx])
        for k in ('elapsed','cycle','cycle_started','floors','prisoners','notes','maze_version','party_checkpoint','completed_floors','route'):setattr(self,k,s[k])
        self.log=self.log[:s['log_len']];self.maze_data=self.maze_versions[self.maze_version];self.history=self.history[:idx+1]
        self._prune_maze_versions();self.log_event(f'Откат на {minutes} мин.');self.checkpoint_current();return True
    def save(self):
        self.checkpoint_current()
        return dict(schema_version=SCHEMA_VERSION,seed=self.seed,maze_versions=self.maze_versions,history=self.history,log=self.log,**self._history_snapshot())
    def load(self,data):
        version=int(data.get('schema_version',1))
        if version==SCHEMA_VERSION and valid_saved_maps(data.get('maze_versions')):
            self.seed=int(data['seed']);self.maze_versions=copy.deepcopy(data['maze_versions']);self.history=copy.deepcopy(data['history']);self.log=list(data['log'])
            for k in ('elapsed','cycle','cycle_started','floors','prisoners','notes','maze_version','party_checkpoint','completed_floors','route'):setattr(self,k,copy.deepcopy(data[k]))
            self.maze_data=self.maze_versions[self.maze_version]
            return
        if version>SCHEMA_VERSION:raise ValueError('Сохранение создано более новой версией.')
        # Миграция 1.2: ID комнат/этажей и память сохраняются, прежние карты и история несовместимы.
        self.__init__()
        self.seed=int(data.get('seed',self.seed))
        self.elapsed=int(data.get('elapsed',int(data.get('minutes',0))%1440))%1440
        self.cycle=max(1,int(data.get('cycle',int(data.get('minutes',0))//1440+1)))
        self.cycle_started=bool(data.get('cycle_started',self.elapsed>0))
        floors=list(data.get('floors',INITIAL_FLOORS));floors=floors[::-1] if version<6 else floors
        if len(floors)==7 and set(floors)==set(FLOORS) and floors[3]=='Г':self.floors=floors
        self.prisoners=copy.deepcopy(data.get('prisoners',[]));self.notes=data.get('notes','');self.log=list(data.get('log',[]))
        for p in self.prisoners:
            p.setdefault('escaped',False);p.setdefault('memory','');p.setdefault('group','')
            p.setdefault('start_floor',self.floors[4]);p.setdefault('start_layer',3);p.setdefault('start_room',4)
            p.setdefault('layer',int(p.get('start_layer',3)));p.setdefault('room',int(p.get('start_room',4)))
        cp=copy.deepcopy(data.get('party_checkpoint'))
        if cp:
            cp.setdefault('layer',3)
        self.party_checkpoint=cp
        self.completed_floors=list(data.get('completed_floors',[]))
        base=cp['floor'] if cp else (self.prisoners[0]['start_floor'] if self.prisoners else self.floors[4])
        old_route=data.get('route')
        self.route=list(old_route) if isinstance(old_route,list) and old_route and all(f in FLOORS for f in old_route) else self._route_from(base)
        self._reconstruct(full=True);self.reset_history()
        self.log_event('Миграция 1.5.3: несовместимые карты заменены; переходы С3–С2 и С2–С1 только через мини-боссов; уникальные входы на обоих кольцах; четыре независимые пары бонус–босс. История отката начата заново.')
        self.checkpoint_current()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"НАГАШАР — магическая тюрьма · Gothic Edition v{VERSION}")
        self.geometry("1600x940")
        if sys.platform == "win32":
            self.state("zoomed")
        self.minsize(1280, 800)
        self.configure(bg=C["bg"])
        try:
            self.iconbitmap(str(Path(getattr(sys, "_MEIPASS", self.app_dir())) / "nagashar.ico"))
        except Exception:
            pass
        self.e = Engine()
        self.level = tk.IntVar(value=5)
        self.running = False
        self.after_id = None
        self.real_seconds_accum = 0.0
        self.last_tick_monotonic = None
        self.floor_var = tk.StringVar()
        self.next_labels = {}
        self.floor_board_rects = {}
        self.room_hitboxes = []
        self.token_hitboxes = []
        self.dragging_prisoner = None
        self.drag_preview_items = []
        self.art = {}
        for name in ("citadel", "arcane"):
            try:
                self.art[name] = tk.PhotoImage(file=str(Path(getattr(sys, "_MEIPASS", self.app_dir())) / (name + ".png")))
            except tk.TclError:
                pass
        self._style()
        self._ui()
        self._load()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def app_dir(self):
        return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=("Segoe UI", 9))
        s.configure("TFrame", background=C["bg"])
        s.configure("Panel.TFrame", background=C["panel"], relief="flat")
        s.configure("FrameBorder.TFrame", background=C["panel"], borderwidth=2, relief="ridge", bordercolor="#815b59", lightcolor="#815b59", darkcolor="#3b242b")
        s.configure("TLabel", background=C["bg"], foreground=C["text"], font=("Segoe UI", 9))
        s.configure("Muted.TLabel", background=C["panel"], foreground=C["muted"], font=("Segoe UI", 8))
        s.configure("Head.TLabel", background=C["bg"], foreground="#f5e6df",
                    font=("Georgia", 23, "bold"))
        s.configure("Timer.TLabel", background=C["panel"], foreground=C["gold"],
                    font=("Georgia", 38, "bold"))
        s.configure("TimerMeta.TLabel", background=C["panel"], foreground=C["muted"],
                    font=("Segoe UI", 9, "bold"))
        s.configure("PanelHead.TLabel", background=C["panel"], foreground=C["gold"],
                    font=("Georgia", 10, "bold"))
        s.configure("TButton", background="#33202a", foreground=C["text"],
                    bordercolor="#80505a", lightcolor="#80505a", darkcolor="#1a1016",
                    padding=(6, 4), font=("Segoe UI", 9))
        s.map("TButton",
              background=[("pressed", "#6a2738"), ("active", "#4b2632"), ("disabled", "#21161d")],
              foreground=[("disabled", "#806f73")],
              bordercolor=[("active", C["gold"])])
        s.configure("Accent.TButton", background="#49311f", foreground="#ffe1a3",
                    bordercolor="#d1a35c", lightcolor="#9e7540", darkcolor="#23150d",
                    padding=(8, 7), font=("Georgia", 9, "bold"))
        s.map("Accent.TButton",
              background=[("pressed", "#70502c"), ("active", "#624529")],
              bordercolor=[("active", "#e0b46f")])
        s.configure("Danger.TButton", background="#4b1423", foreground="#fff0e8",
                    bordercolor="#b84660", lightcolor="#8c2c43", darkcolor="#210a12",
                    padding=(8, 7), font=("Georgia", 8, "bold"))
        s.map("Danger.TButton",
              background=[("pressed", "#8d233d"), ("active", "#6a1d32")],
              bordercolor=[("active", "#e0b46f")])
        s.configure("TCombobox", fieldbackground="#120c12", background="#39232c",
                    foreground=C["text"], arrowcolor=C["gold"], bordercolor=C["line"],
                    lightcolor=C["line"], darkcolor=C["deep"], padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", "#120c12")],
              foreground=[("readonly", C["text"])])
        s.configure("TRadiobutton", background=C["panel"], foreground=C["text"],
                    font=("Segoe UI", 8))
        s.map("TRadiobutton", background=[("active", C["panel"])],
              foreground=[("selected", C["gold"])])
        s.configure("TSeparator", background="#5a303b")
        s.configure("TNotebook", background=C["panel"], borderwidth=1, bordercolor="#815b59", lightcolor="#815b59", darkcolor="#38232c", tabmargins=(2, 2, 2, 0))
        s.configure("TNotebook.Tab", background="#281720", foreground=C["muted"],
                    padding=(9, 6), bordercolor="#815b59", lightcolor="#815b59", darkcolor="#38232c", font=("Georgia", 8, "bold"))
        s.map("TNotebook.Tab",
              background=[("selected", "#67283a"), ("active", "#44232e")],
              foreground=[("selected", "#fff0e8"), ("active", C["gold"])])
        s.configure("Treeview", background="#120b11", fieldbackground="#120b11",
                    foreground=C["text"], rowheight=27, bordercolor="#56313b",
                    lightcolor="#56313b", darkcolor="#120b11", font=("Segoe UI", 9))
        s.configure("Treeview.Heading", background="#3a202a", foreground=C["gold"],
                    relief="flat", font=("Georgia", 8, "bold"))
        s.map("Treeview",
              background=[("selected", "#702a40")],
              foreground=[("selected", "#fff4ec")])

    def panel(self, parent, title):
        frame = ttk.Frame(parent, style="FrameBorder.TFrame", padding=10)
        ttk.Label(frame, text=title, style="PanelHead.TLabel").pack(anchor="w", pady=(0, 8))
        return frame

    def _ui(self):
        head = ttk.Frame(self, padding=(14, 5, 14, 5))
        head.pack(fill="x")
        emblem = ttk.Label(head, text="✥", foreground=C["gold"],
                           background=C["bg"], font=("Georgia", 28, "bold"))
        emblem.pack(side="left", padx=(0, 10))
        title_box = ttk.Frame(head)
        title_box.pack(side="left")
        ttk.Label(title_box, text="НАГАШАР  —  МАГИЧЕСКАЯ ТЮРЬМА", style="Head.TLabel",
                  foreground=C["gold"], font=("Georgia", 20, "bold")).pack(anchor="w")
        ttk.Label(title_box, text=f"СИСТЕМА УПРАВЛЕНИЯ ЛАБИРИНТОМ  /  D&D  /  GOTHIC EDITION {VERSION}",
                  foreground=C["muted"], font=("Segoe UI", 8)).pack(anchor="w", pady=(1, 0))
        if "citadel" in self.art:
            art = tk.Canvas(head, height=60, bg=C["bg"], highlightthickness=0)
            art.pack(side="left", fill="x", expand=True, padx=8)
            art.bind("<Configure>", lambda ev: (art.delete("all"), art.create_image(ev.width/2, ev.height/2, image=self.art["citadel"])))
        ttk.Separator(self).pack(fill="x", padx=12)

        body = ttk.Frame(self, padding=(10, 0, 10, 10))
        body.pack(fill="both", expand=True)

        left = self.panel(body, "◈  ВРЕМЯ И УПРАВЛЕНИЕ")
        left.pack(side="left", fill="y", padx=(0, 7))
        left.configure(width=270)
        left.pack_propagate(False)

        timer_box = ttk.Frame(left, style="Panel.TFrame")
        timer_box.pack(fill="x", pady=(0, 5))
        self.time_label = ttk.Label(timer_box, text="00:00", style="Timer.TLabel")
        self.time_label.pack(anchor="center", pady=(2, 0))
        self.timer_meta_label = ttk.Label(timer_box, text="ЦИКЛ 01 · ДО СБРОСА 24:00",
                                          style="TimerMeta.TLabel")
        self.timer_meta_label.pack(anchor="center")
        self.timer_seconds_label = ttk.Label(timer_box, text="РЕАЛЬНОЕ ВРЕМЯ · 1:1",
                                             style="Muted.TLabel")
        self.timer_seconds_label.pack(anchor="center", pady=(2, 6))

        self.run_btn = ttk.Button(left, text="▶ Запустить цикл", style="Accent.TButton", command=self.toggle)
        self.run_btn.pack(fill="x", pady=(2, 4))
        ttk.Label(left, text="1 игровая минута = 1 реальная минута",
                  style="Muted.TLabel", wraplength=245).pack(anchor="center", pady=(0, 5))

        ttk.Label(left, text="РУЧНОЕ УПРАВЛЕНИЕ ВРЕМЕНЕМ", style="PanelHead.TLabel").pack(anchor="w", pady=(3, 3))
        jumps = ttk.Frame(left, style="Panel.TFrame")
        jumps.pack(fill="x")
        for i, (label, mins) in enumerate([
            ("+1 мин", 1), ("+1 час", 60), ("+4 часа", 240), ("+8 часов", 480)
        ]):
            ttk.Button(jumps, text=label, command=lambda m=mins: self.step(m)).grid(
                row=i//2, column=i%2, sticky="ew", padx=2, pady=2
            )
        jumps.columnconfigure(0, weight=1); jumps.columnconfigure(1, weight=1)
        ttk.Button(left, text="↶  Назад на 1 час", command=self.rewind_hour).pack(fill="x", pady=(4, 2))
        ttk.Button(left, text="+24 часа · следующий цикл", command=lambda: self.step(1440)).pack(fill="x", pady=2)
        ttk.Button(left, text="↻  Суточный сброс", style="Accent.TButton",
                   command=self.manual_reset).pack(fill="x", pady=(5, 2))
        ttk.Button(left, text="ПОЛНЫЙ СБРОС ЛАБИРИНТА", style="Danger.TButton",
                   command=self.full_reset).pack(fill="x", pady=(3, 1))
        ttk.Label(left, text="Стирает прогресс, память и журнал.",
                  style="Muted.TLabel", wraplength=245).pack(anchor="w", pady=(0, 4))

        ttk.Separator(left).pack(fill="x", pady=6)
        ttk.Label(left, text="ВЫБОР ЭТАЖА", style="PanelHead.TLabel").pack(anchor="w")
        self.floor_select = ttk.Combobox(left, textvariable=self.floor_var, state="readonly")
        self.floor_select.pack(fill="x", pady=(4, 3))
        self.floor_select.bind("<<ComboboxSelected>>", self.on_floor_select)
        self.floor_label = ttk.Label(left, text="", style="Muted.TLabel", wraplength=245)
        self.floor_label.pack(anchor="w", pady=(2, 5))

        ttk.Separator(left).pack(fill="x", pady=5)
        ttk.Label(left, text="РЕКОНФИГУРАЦИЯ СЛОЁВ", style="PanelHead.TLabel").pack(anchor="w")
        self.next_labels = {}
        for layer, color, desc in [
            (1, C["s1"], "С1 · 8 секций · 1 час"),
            (2, C["s2"], "С2 · 16 секций · 4 часа"),
            (3, C["s3"], "С3 · 24 секции · 8 часов")
        ]:
            row = ttk.Frame(left, style="Panel.TFrame")
            row.pack(fill="x", pady=2)
            tk.Label(row, bg=color, width=2).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=desc, style="Muted.TLabel").pack(side="left")
            label = ttk.Label(left, text="", style="Muted.TLabel")
            label.pack(anchor="w", padx=(26, 0))
            self.next_labels[layer] = label

        ttk.Separator(left).pack(fill="x", pady=5)
        self.cycle_status = ttk.Label(left, text="До общего сброса: 24:00",
                                      style="Muted.TLabel", wraplength=245)
        self.cycle_status.pack(anchor="w")
        ttk.Label(left, text="4-й этаж неподвижен; специальных стартовых комнат нет.",
                  style="Muted.TLabel", wraplength=245).pack(anchor="w", pady=(5, 0))

        center = ttk.Frame(body, style="FrameBorder.TFrame", padding=7)
        center.pack(side="left", fill="both", expand=True, padx=7)
        bar = ttk.Frame(center, style="Panel.TFrame")
        bar.pack(fill="x", pady=(0, 8))
        self.map_title = ttk.Label(bar, text="◈  ТЕКУЩИЙ ЭТАЖ", style="PanelHead.TLabel")
        self.map_title.pack(side="left")
        ttk.Label(bar, text="Б — босс · мБ — мини-босс · + — бонус",
                  style="Muted.TLabel").pack(side="right")
        self.canvas = tk.Canvas(center, bg="#0d080d", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.draw())
        self.canvas.bind("<ButtonPress-1>", self.on_canvas_press)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)

        right = ttk.Frame(body, style="FrameBorder.TFrame", padding=7, width=350)
        right.pack(side="right", fill="y", padx=(7, 0))
        right.pack_propagate(False)
        ptab = ttk.Frame(right, style="Panel.TFrame", padding=7)
        ptab.pack(fill="both", expand=True)
        ltab = ttk.Frame(right, style="FrameBorder.TFrame", padding=5)
        ltab.pack(fill="both", expand=True, pady=(6,3))
        ntab = ttk.Frame(right, style="FrameBorder.TFrame", padding=5)
        ntab.pack(fill="both", expand=True, pady=(3,0))

        ttk.Label(ptab, text="Список заключённых", style="PanelHead.TLabel").pack(anchor="w")
        self.tree = ttk.Treeview(ptab, columns=("name", "start", "now", "group"),
                                 show="headings", height=4)
        for col, title, width in [
            ("name", "Имя", 82), ("start", "Возврат", 75),
            ("now", "Сейчас", 90), ("group", "Группа", 62)
        ]:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="center")
        self.tree.pack(fill="both", expand=True, pady=7)
        actions = ttk.Frame(ptab, style="Panel.TFrame")
        actions.pack(fill="x")
        for i, (title, command) in enumerate([
            ("+ Добавить", self.add_prisoner), ("Переместить", self.move_prisoner),
            ("Точка возврата", self.assign_return_point), ("Контрольная точка партии", self.secure_party_checkpoint),
            ("Активировать центр ↓", self.activate_center), ("Смерть / возврат", self.return_selected_prisoner),
            ("Память заключённого", self.edit_prisoner_memory), ("Удалить", self.delete_prisoner)
        ]):
            ttk.Button(actions, text=title, command=command).grid(row=i//2,column=i%2,sticky="ew",padx=1,pady=1)
        actions.columnconfigure(0,weight=1); actions.columnconfigure(1,weight=1)
        self.party_info = ttk.Label(ptab, text="", style="Muted.TLabel", wraplength=320)
        self.party_info.pack(anchor="w", pady=(4,0))
        self.prisoner_info = ttk.Label(ptab, text="Выбери заключённого.",
                                       style="Muted.TLabel", wraplength=295)
        self.prisoner_info.pack(anchor="w", pady=7)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.show_prisoner_info())

        ttk.Label(ltab, text="◈  ИСТОРИЯ СОБЫТИЙ", style="PanelHead.TLabel").pack(anchor="w")
        self.logbox = tk.Text(ltab, bg="#100a10", fg="#eadbd7", relief="flat",
                              height=5, wrap="word", font=("Consolas", 9), insertbackground=C["gold"],
                              selectbackground="#702a40", highlightthickness=1,
                              highlightbackground="#58313b", highlightcolor=C["gold"])
        self.logbox.pack(fill="both", expand=True, pady=7)
        self.logbox.configure(state="disabled")
        ttk.Button(ltab, text="Очистить журнал", command=self.clear_log).pack(fill="x")

        ttk.Label(ntab, text="◈  ЗАМЕТКИ ВЕДУЩЕГО", style="PanelHead.TLabel").pack(anchor="w")
        ttk.Label(ntab, text="Память сохраняется между суточными циклами.",
                  style="Muted.TLabel", wraplength=295).pack(anchor="w", pady=(0, 6))
        self.notes_box = tk.Text(ntab, bg="#100a10", fg="#eadbd7", relief="flat",
                                 height=4, wrap="word", font=("Segoe UI", 10), insertbackground=C["gold"],
                                 selectbackground="#702a40", highlightthickness=1,
                                 highlightbackground="#58313b", highlightcolor=C["gold"])
        self.notes_box.pack(fill="both", expand=True)
        self.notes_box.bind("<KeyRelease>", self.notes_changed)

        foot = ttk.Frame(self, padding=(12, 0, 12, 7))
        foot.pack(fill="x")
        self.status = ttk.Label(foot, text="Готово", foreground=C["muted"])
        self.status.pack(side="left")
        ttk.Button(foot, text="Сохранить", command=self.save).pack(side="right", padx=3)
        ttk.Button(foot, text="Загрузить", command=self.load_dialog).pack(side="right", padx=3)

    def _room_position(self, layer, room):
        if layer == 0:
            return (3, 3)
        return self.e.current_layout(self.e.floors[self.level.get()-1])[1][f"С{layer}-{room:02d}"]

    def _room_id_at(self, x, y):
        pos_to_room, _ = self.e.current_layout(self.e.floors[self.level.get()-1])
        return pos_to_room[(x, y)]

    def draw(self):
        c = self.canvas
        c.delete("all")
        self.floor_board_rects = {}
        self.room_hitboxes = []
        self.token_hitboxes = []

        w = max(c.winfo_width(), 420)
        h = max(c.winfo_height(), 420)
        if "arcane" in self.art:
            c.create_image(w/2, h/2, image=self.art["arcane"])

        level = self.level.get()
        floor_id = self.e.floors[level-1]
        completed = floor_id in self.e.completed_floors
        title = f"ЭТАЖ {level} · {floor_id}"
        if level == 4:
            title += " · НЕПОДВИЖНЫЙ"
        if completed:
            title += " · ПРОЙДЕН"
        self.map_title.configure(text=f"◈  {title}")

        margin_x = 24
        top = 18
        bottom = 34
        board = max(260, min(w-2*margin_x, h-top-bottom-12))
        cell = board / 7
        gx = (w-board)/2
        gy = top + max(0, (h-top-bottom-board)/2)
        wall_width = max(2, int(cell*0.045))
        self.floor_board_rects[level] = (gx, gy, gx+board, gy+board)

        c.create_rectangle(2, 2, w-3, h-3, outline="#69454d", width=1)
        c.create_rectangle(gx-10, gy-10, gx+board+10, gy+board+10,
                           fill="#201219", outline=C["gold"], width=2)
        c.create_rectangle(gx-5, gy-5, gx+board+5, gy+board+5,
                           outline="#674043", width=1)

        pos_to_room, room_to_pos = self.e.current_layout(floor_id)
        active = self.e.active_passages(floor_id)
        maze_entry = self.e.maze_data[FLOORS.index(floor_id)]
        has_starts = bool(maze_entry.get("has_starts", floor_id != "Г"))

        for (x, y), rid in pos_to_room.items():
            x0, y0 = gx+x*cell, gy+y*cell
            x1, y1 = x0+cell, y0+cell
            self.room_hitboxes.append((x0, y0, x1, y1, floor_id, rid, level))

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

            cp = self.e.party_checkpoint
            if cp and cp.get("floor") == floor_id:
                cp_layer = int(cp.get("layer", 3))
                cp_room = int(cp.get("room", 0))
                cp_id = CENTER if cp_layer == 0 else f"С{cp_layer}-{cp_room:02d}"
                if rid == cp_id:
                    c.create_rectangle(x0+3, y0+3, x1-3, y1-3,
                                       outline="#f2d27b", width=max(2, int(cell*0.035)))

            if rid == CENTER:
                dest = self.e.next_floor(floor_id)
                label = "ВЫХОД" if dest is None else f"↓ {self.e.floor_number(dest)}"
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
        for prisoner_index, prisoner in enumerate(self.e.prisoners):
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
            is_selected = bool(self.tree.selection() and self.tree.selection()[0] == str(prisoner_index))
            outline = "#ffffff" if is_selected else "#2b220c"
            c.create_oval(px-radius, py-radius, px+radius, py+radius,
                          fill=C["prisoner"], outline=outline, width=2 if is_selected else 1,
                          tags=("prisoner_token", f"prisoner_{prisoner_index}"))
            c.create_text(px, py, text=prisoner["name"][:1].upper(),
                          fill="#241c0a",
                          font=("Segoe UI", max(7, int(radius*1.05)), "bold"),
                          tags=("prisoner_token", f"prisoner_{prisoner_index}"))
            hit_radius = radius + 6
            self.token_hitboxes.append({
                "index": prisoner_index,
                "x1": px-hit_radius, "y1": py-hit_radius,
                "x2": px+hit_radius, "y2": py+hit_radius
            })

        reachable, center_open, active_count = self.e.floor_route_status(floor_id)
        if not has_starts:
            status = f"ПРОХОДЫ {active_count} · ЦЕНТР {'ДОСТУПЕН' if center_open else 'ЗАКРЫТ'} · СТАРТОВЫХ КОМНАТ НЕТ"
        else:
            status = (f"СТАРТОВЫХ ТОЧЕК {reachable}/4 · БОССЫ 4 · "
                      f"ПОДХОДЫ {self.e.boss_approach_summary(floor_id)} · ПРОХОДЫ {active_count}")
        c.create_text(w/2, h-14, text=f"v{VERSION} · {status}", fill="#e2c9b0",
                      font=("Segoe UI", max(8, min(11, int(cell*0.13))), "bold"))

    def on_canvas_press(self, event):
        """Выбирает токен под курсором и начинает его перетаскивание."""
        for hit in reversed(self.token_hitboxes):
            if hit["x1"] <= event.x <= hit["x2"] and hit["y1"] <= event.y <= hit["y2"]:
                index = hit["index"]
                if index >= len(self.e.prisoners):
                    break
                self.dragging_prisoner = index
                if self.tree.exists(str(index)):
                    self.tree.selection_set(str(index))
                    self.tree.focus(str(index))
                self.draw()
                self.canvas.configure(cursor="fleur")
                p = self.e.prisoners[index]
                radius = 11
                self.drag_preview_items = [
                    self.canvas.create_oval(
                        event.x-radius, event.y-radius, event.x+radius, event.y+radius,
                        fill=C["prisoner"], outline="#ffffff", width=2,
                        stipple="gray50", tags=("drag_preview",)
                    ),
                    self.canvas.create_text(
                        event.x, event.y, text=p["name"][:1].upper(),
                        fill="#241c0a", font=("Segoe UI", 9, "bold"),
                        tags=("drag_preview",)
                    )
                ]
                self.status.configure(
                    text=f'Перемещение {p["name"]}: отпусти токен в нужной комнате.'
                )
                return
        self.select_floor_at(event)

    def on_canvas_drag(self, event):
        """Визуально ведёт токен за курсором."""
        if self.dragging_prisoner is None or not self.drag_preview_items:
            return
        radius = 11
        self.canvas.coords(
            self.drag_preview_items[0],
            event.x-radius, event.y-radius, event.x+radius, event.y+radius
        )
        self.canvas.coords(self.drag_preview_items[1], event.x, event.y)

    def on_canvas_release(self, event):
        """Фиксирует ручное перемещение токена в комнате под курсором."""
        if self.dragging_prisoner is None:
            return
        index = self.dragging_prisoner
        self.dragging_prisoner = None
        for item_id in self.drag_preview_items:
            self.canvas.delete(item_id)
        self.drag_preview_items = []
        self.canvas.configure(cursor="")

        destination = None
        for box in reversed(self.room_hitboxes):
            x1, y1, x2, y2, floor_id, room_id, level = box
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                destination = (floor_id, room_id, level)
                break

        if destination is None or index >= len(self.e.prisoners):
            self.status.configure(text="Перемещение отменено: отпусти токен внутри комнаты.")
            return

        prisoner = self.e.prisoners[index]
        floor_id, room_id, level = destination
        if room_id == CENTER:
            new_layer, new_room = 0, 0
        else:
            new_layer = int(room_id[1])
            new_room = int(room_id[3:])

        old_place = f'{prisoner["floor"]}/' + (
            "ЦЕНТР" if int(prisoner["layer"]) == 0
            else f'С{int(prisoner["layer"])}-{int(prisoner["room"]):02d}'
        )
        new_place = f'{floor_id}/' + (
            "ЦЕНТР" if new_layer == 0 else f'С{new_layer}-{new_room:02d}'
        )

        if old_place != new_place:
            prisoner.update({
                "floor": floor_id,
                "layer": new_layer,
                "room": new_room
            })
            self.e.log_event(
                f'{prisoner["name"]}: ведущий перетащил токен {old_place} → {new_place}.'
            )
            if self.e.can_secure(prisoner):
                self.e.secure_checkpoint(prisoner)
            self.level.set(level)
            self.refresh()
            self.autosave()
            if new_layer == 0:
                self.activate_center(prisoner)
        else:
            self.status.configure(text=f'{prisoner["name"]}: токен остался в той же комнате.')

    def on_floor_select(self, _event=None):
        value = self.floor_var.get()
        try:
            number = int(value.split("·", 1)[0].replace("Этаж", "").strip())
        except (ValueError, IndexError):
            return
        if 1 <= number <= 7 and number != self.level.get():
            self.level.set(number)
            self.refresh()

    def select_floor_at(self, event):
        # На карте отображается только выбранный этаж; переключение выполняется списком слева.
        return

    def refresh(self):
        self.time_label.configure(text=self.e.clock)
        remaining = self.e.remaining
        self.timer_meta_label.configure(
            text=f"ЦИКЛ {self.e.cycle:02d} · ДО СБРОСА {remaining//60:02d}:{remaining%60:02d}"
        )
        self.update_real_time_label()

        level = self.level.get()
        floor_id = self.e.floors[level-1]
        choices = [f"Этаж {i+1} · {fid}" for i, fid in enumerate(self.e.floors)]
        self.floor_select.configure(values=choices)
        self.floor_var.set(choices[level-1])
        suffix = " · центральный, неподвижный" if level == 4 else ""
        starts_suffix = " · без стартовых комнат" if floor_id == "Г" else ""
        dest = self.e.next_floor(floor_id)
        route = "Выход из тюрьмы" if dest is None else f"Центр → этаж {self.e.floor_name(dest)}"
        self.floor_label.configure(
            text=f"{self.e.floor_name(floor_id)}{suffix}{starts_suffix}\n{route}"
        )
        for layer, interval in INTERVALS.items():
            rem = interval - (self.e.elapsed % interval)
            self.next_labels[layer].configure(
                text=f"Следующая генерация через {rem//60:02d}:{rem%60:02d}"
            )
        self.cycle_status.configure(
            text=f"До общего сброса: {remaining//60:02d} ч {remaining%60:02d} мин"
        )
        self.draw()
        self.refresh_prisoners()
        self.refresh_log()
        self.refresh_notes()
        if not self.running:
            self.run_btn.configure(
                text="▶ Продолжить цикл" if self.e.cycle_started else "▶ Запустить цикл"
            )
        self.status.configure(
            text="Симуляция идёт · 1:1 с реальным временем" if self.running
            else "Пауза · изменения сохраняются автоматически"
        )

    def update_real_time_label(self):
        if self.running:
            seconds = int(self.real_seconds_accum)
            self.timer_seconds_label.configure(
                text=f"РЕАЛЬНОЕ ВРЕМЯ 1:1 · следующая минута через {60-seconds:02d} сек."
            )
        else:
            self.timer_seconds_label.configure(text="ПАУЗА · 1 игровая минута = 1 реальная минута")

    def refresh_prisoners(self):
        cp = self.e.party_checkpoint
        if cp:
            layer = int(cp.get("layer", 3))
            room = CENTER if layer == 0 else f"С{layer}-{int(cp['room']):02d}"
            point = f"{self.e.floor_name(cp['floor'])}/{room}"
        else:
            point = "индивидуальные точки возврата"
        remaining = [f for f in self.e.route if f not in self.e.completed_floors]
        self.party_info.configure(
            text=f"Общая точка: {point} · пройдено {len(self.e.completed_floors)}/6\n"
                 f"Маршрут: " + " → ".join(self.e.floor_name(f) for f in remaining)
        )
        old = self.tree.selection()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for i, p in enumerate(self.e.prisoners):
            now = "На свободе" if p.get("escaped") else self.e.floor_name(p["floor"]) + "/" + (
                CENTER if int(p["layer"]) == 0 else f'С{p["layer"]}-{int(p["room"]):02d}'
            )
            f, layer, n = self.e.respawn_location(p)
            start_room = CENTER if layer == 0 else f'С{layer}-{n:02d}'
            start = f'{self.e.floor_name(f)}/{start_room}'
            self.tree.insert("", "end", iid=str(i),
                             values=(p["name"], start, now, p.get("group", "")))
        if old and self.tree.exists(old[0]):
            self.tree.selection_set(old[0])
        self.show_prisoner_info()

    def selected_prisoner(self):
        sel = self.tree.selection()
        return self.e.prisoners[int(sel[0])] if sel else None

    def show_prisoner_info(self):
        p = self.selected_prisoner()
        if not p:
            self.prisoner_info.configure(text="Выбери заключённого.")
            return
        now = CENTER if int(p["layer"]) == 0 else f'С{int(p["layer"])}-{int(p["room"]):02d}'
        place = "На свободе" if p.get("escaped") else f'{self.e.floor_name(p["floor"])}/{now}'
        return_floor, return_layer, return_number = self.e.respawn_location(p)
        return_room = CENTER if return_layer == 0 else f'С{return_layer}-{return_number:02d}'
        self.prisoner_info.configure(
            text=f'{p["name"]}\nТочка возврата: {self.e.floor_name(return_floor)}/{return_room}'
                 f'\nСейчас: {place}\nГруппа: {p.get("group", "—") or "—"}'
        )

    def refresh_log(self):
        self.logbox.configure(state="normal")
        self.logbox.delete("1.0", "end")
        self.logbox.insert("end", "\n".join(reversed(self.e.log[-180:])))
        self.logbox.configure(state="disabled")

    def refresh_notes(self):
        current = self.notes_box.get("1.0", "end-1c")
        if current != self.e.notes:
            self.notes_box.delete("1.0", "end")
            self.notes_box.insert("1.0", self.e.notes)

    def notes_changed(self, _event=None):
        self.e.notes = self.notes_box.get("1.0", "end-1c")
        self.autosave()

    def toggle(self):
        self.running = not self.running
        if self.running:
            if not self.e.cycle_started:
                self.e.cycle_started = True
                self.e.log_event("Начался общий 24-часовой цикл.")
            self.last_tick_monotonic = time.monotonic()
            self.run_btn.configure(text="Ⅱ Пауза")
            self.tick()
        else:
            self.run_btn.configure(text="▶ Продолжить цикл")
            self.last_tick_monotonic = None
            if self.after_id:
                self.after_cancel(self.after_id)
                self.after_id = None
        self.refresh()

    def tick(self):
        if not self.running:
            return
        now = time.monotonic()
        if self.last_tick_monotonic is None:
            self.last_tick_monotonic = now
        delta = max(0.0, now - self.last_tick_monotonic)
        self.last_tick_monotonic = now
        self.real_seconds_accum += delta

        # Exact 1:1 pacing: 60 real seconds advance one in-game minute.
        minutes = int(self.real_seconds_accum // 60)
        if minutes:
            self.real_seconds_accum -= minutes * 60
            self.e.advance(minutes)
            self.refresh()
            self.autosave()
        else:
            self.update_real_time_label()

        self.after_id = self.after(1000, self.tick)

    def step(self, minutes):
        if self.running:
            return
        self.e.advance(minutes)
        self.refresh()
        self.autosave()

    def rewind_hour(self):
        """Останавливает симуляцию и возвращает все игровые изменения на 60 минут."""
        if self.running:
            self.running = False
            self.last_tick_monotonic = None
            if self.after_id:
                self.after_cancel(self.after_id)
                self.after_id = None
        if len(self.e.history) <= 60:
            messagebox.showinfo(
                "Откат времени",
                "В истории ещё нет полного часа для отката. Минимум 60 игровых минут должны быть записаны.",
                parent=self
            )
            self.refresh()
            return
        if not messagebox.askyesno(
            "Откат на один час",
            "Вернуть симуляцию ровно на 60 игровых минут назад?\n\n"
            "Будут восстановлены часы, этажи, кольца, порталы, конфигурация лабиринта, "
            "положения заключённых, контрольная точка, прогресс, заметки и журнал событий. Все изменения после выбранного момента отменятся.",
            icon="warning", parent=self
        ):
            self.refresh()
            return
        if not self.e.rewind(60):
            messagebox.showwarning("Откат времени", "Не удалось восстановить предыдущий час.", parent=self)
            return
        self.refresh()
        self.autosave()
        messagebox.showinfo(
            "Откат выполнен",
            f"Симуляция возвращена на один час назад.\nТекущий момент: цикл {self.e.cycle} · {self.e.clock}.",
            parent=self
        )

    def full_reset(self):
        warning = (
            "Это полный необратимый сброс симулятора.\n\n"
            "Будут созданы новые схемы, восстановлен исходный порядок этажей; "
            "таймер и номер цикла вернутся к 00:00 и циклу 1.\n\n"
            "Контрольная точка и прогресс будут удалены. Все заключённые вернутся к своим индивидуальным точкам возврата, их память будет очищена. "
            "Заметки и прежний журнал событий будут удалены.\n\n"
            "Список заключённых сохранится. Продолжить?"
        )
        if not messagebox.askyesno("ПОЛНЫЙ СБРОС ЛАБИРИНТА", warning, icon="warning", parent=self):
            return

        if self.running:
            self.running = False
            if self.after_id:
                self.after_cancel(self.after_id)
                self.after_id = None

        self.e.full_reset()
        self.real_seconds_accum = 0.0
        self.last_tick_monotonic = None
        self.level.set(5)
        self.refresh()
        self.autosave()
        messagebox.showinfo(
            "Нагашар",
            "Полный сброс выполнен. Лабиринт возвращён к исходному состоянию.",
            parent=self
        )

    def manual_reset(self):
        if messagebox.askyesno("Суточный сброс", "Начать следующий 24-часовой цикл сейчас? Шесть этажей перемешаются, комнаты перестроятся, заключённые вернутся к последней общей контрольной точке. Память сохранится."):

            if self.running:
                self.running = False
                self.last_tick_monotonic = None
                if self.after_id:
                    self.after_cancel(self.after_id)
                    self.after_id = None
            self.real_seconds_accum = 0.0
            self.e.reset_cycle(automatic=False)
            self.run_btn.configure(text="▶ Продолжить цикл")
            self.refresh()
            self.autosave()

    def test_floor_shift(self):
        if messagebox.askyesno(
            "Тест перестановки этажей",
            "Перемешать шесть этажей, оставив 4-й этаж неподвижным? "
            "Только положение этажей изменится; маршрут текущей попытки сохранится."
        ):
            self.e.shift_floors_for_test()
            self.refresh()
            self.autosave()

    def activate_center(self, prisoner=None):
        p = prisoner if prisoner is not None else self.selected_prisoner()
        if not p or p.get("escaped") or int(p["layer"]) != 0:
            messagebox.showinfo("Нагашар", "Выбери заключённого в центральной комнате.", parent=self)
            return
        # Пока выбирается угол, часы не должны менять положение этажей.
        if self.running:
            self.toggle()
        dest = self.e.next_floor(p["floor"])
        corner = None
        if dest is None:
            if not messagebox.askyesno("Выход из Нагашара", f'Подтвердить побег: {p["name"]}?', parent=self):
                return
        else:
            layout, _ = self.e.current_layout(dest)
            labels = ("верхний левый", "верхний правый", "нижний правый", "нижний левый")
            options = "\n".join(f"{i+1} — {label}: {layout[CORNERS[i]]}" for i, label in enumerate(labels))
            corner = simpledialog.askinteger("Переход через центр", f"Этаж {self.e.floor_name(dest)}. Выбери угол:\n{options}", minvalue=1, maxvalue=4, parent=self)
            if corner is None:
                return
        result = self.e.center_transition(p, corner)
        if result is not None:
            self.level.set(self.e.floor_number(result[0]))
        self.refresh()
        self.autosave()

    def ask_location(self, title, default_floor, default_layer=3, default_room=4):
        floor = self.ask_floor(title + " · этаж", default_floor)
        if not floor:
            return None
        layer = simpledialog.askinteger(
            title, "Слой: 0 — центральная комната, 1 — внутренний, 2 — средний, 3 — внешний.",
            initialvalue=int(default_layer), minvalue=0, maxvalue=3, parent=self
        )
        if layer is None:
            return None
        if layer == 0:
            return floor, 0, 0
        room = simpledialog.askinteger(
            title, f"Номер комнаты С{layer} (1–{SIZES[layer]}):",
            initialvalue=max(1, min(SIZES[layer], int(default_room))),
            minvalue=1, maxvalue=SIZES[layer], parent=self
        )
        if room is None:
            return None
        return floor, layer, room

    def secure_party_checkpoint(self):
        p = self.selected_prisoner()
        if not p:
            messagebox.showinfo("Контрольная точка", "Выбери заключённого для задания общей точки партии.", parent=self)
            return
        location = self.ask_location(
            "Контрольная точка партии", p["floor"], int(p["layer"]), int(p["room"])
        )
        if location is None:
            return
        floor, layer, room = location
        label = CENTER if layer == 0 else f"С{layer}-{room:02d}"
        if messagebox.askyesno(
            "Ручная контрольная точка",
            f"Установить общую точку возврата для всей партии: {self.e.floor_name(floor)}/{label}?\n"
            "Ограничений по этажу и комнате нет. Таймер не сбрасывается.",
            parent=self
        ):
            self.e.set_party_checkpoint(floor, layer, room, actor="Ведущий", automatic=False)
            self.refresh()
            self.autosave()

    def assign_return_point(self):
        p = self.selected_prisoner()
        if not p:
            messagebox.showinfo("Точка возврата", "Сначала выбери заключённого.", parent=self)
            return
        location = self.ask_location(
            f"Точка возврата · {p['name']}",
            p["start_floor"], int(p.get("start_layer", 3)), int(p["start_room"])
        )
        if location is None:
            return
        floor, layer, room = location
        p.update(return_floor=floor, return_layer=layer, return_room=room)
        label = CENTER if layer == 0 else f"С{layer}-{room:02d}"
        self.e.log_event(f'{p["name"]}: ведущий назначил индивидуальную точку возврата {self.e.floor_name(floor)}/{label}.')
        self.refresh()
        self.autosave()

    def ask_floor(self, title, default):
        mapping = " · ".join(f"{i+1}={f}" for i,f in enumerate(self.e.floors))
        raw = simpledialog.askstring(title, "Номер сверху вниз (1–7) или буква этажа:\n" + mapping,
                                     initialvalue=str(self.e.floor_number(default)), parent=self)
        if raw is None:
            return None
        raw = raw.strip().upper()
        if raw in FLOORS:
            return raw
        if raw in tuple(str(i) for i in range(1,8)):
            return self.e.floors[int(raw)-1]
        messagebox.showerror("Нагашар", "Неверный номер или буква этажа.", parent=self)
        return None

    def add_prisoner(self):
        name = simpledialog.askstring("Новый заключённый", "Имя заключённого:", parent=self)
        if not name or not name.strip():
            return
        default_floor = self.e.floors[self.level.get()-1]
        location = self.ask_location("Начальная позиция заключённого", default_floor, 3, 4)
        if location is None:
            return
        floor, layer, room = location
        group = simpledialog.askstring("Группа", "Название группы (необязательно):", parent=self) or ""
        self.e.set_initial_route(floor)
        self.e.prisoners.append({
            "name": name.strip(), "start_floor": floor, "start_layer": layer,
            "start_room": room, "floor": floor, "layer": layer, "room": room,
            "group": group.strip(), "memory": "", "escaped": False
        })
        place = CENTER if layer == 0 else f"С{layer}-{room:02d}"
        self.e.log_event(
            f"{name.strip()} добавлен: начальная позиция {self.e.floor_name(floor)}/{place}. "
            "Ведущий может назначить ему любую точку возврата."
        )
        self.refresh()
        self.autosave()

    def return_selected_prisoner(self):
        p = self.selected_prisoner()
        if not p:
            messagebox.showinfo("Нагашар", "Сначала выбери заключённого.")
            return
        if messagebox.askyesno("Возврат", f'Вернуть {p["name"]} к общей контрольной точке (или к его индивидуальной точке возврата)? Общий таймер продолжится.'):
            self.e.reset_prisoner(p, "смерть / возврат ведущим")
            self.refresh()
            self.autosave()

    def move_prisoner(self):
        p = self.selected_prisoner()
        if not p:
            messagebox.showinfo("Нагашар", "Сначала выбери заключённого.")
            return
        location = self.ask_location(
            f"Перемещение · {p['name']}", p["floor"], int(p["layer"]), int(p["room"])
        )
        if location is None:
            return
        floor, layer, room = location
        old_place = f'{self.e.floor_name(p["floor"])}/' + (
            CENTER if int(p["layer"]) == 0 else f'С{p["layer"]}-{int(p["room"]):02d}'
        )
        p.update({"floor": floor, "layer": layer, "room": room, "escaped": False})
        new_place = f'{self.e.floor_name(floor)}/' + (
            CENTER if layer == 0 else f"С{layer}-{room:02d}"
        )
        self.e.log_event(f'{p["name"]}: ведущий переместил {old_place} → {new_place}.')
        if self.e.can_secure(p):
            self.e.secure_checkpoint(p)
        self.level.set(self.e.floor_number(floor))
        self.refresh()
        self.autosave()
        if layer == 0:
            self.activate_center(p)

    def edit_prisoner_memory(self):
        p = self.selected_prisoner()
        if not p:
            messagebox.showinfo("Нагашар", "Сначала выбери заключённого.")
            return
        win = tk.Toplevel(self)
        win.title(f'Память: {p["name"]}')
        win.geometry("520x420")
        win.configure(bg=C["bg"])
        ttk.Label(win, text=f'Заметки о памяти — {p["name"]}', style="Head.TLabel").pack(anchor="w", padx=12, pady=7)
        box = tk.Text(win, bg="#111823", fg=C["text"], insertbackground="white",
                      height=4, wrap="word", font=("Segoe UI", 10))
        box.pack(fill="both", expand=True, padx=12, pady=5)
        box.insert("1.0", p.get("memory", ""))
        def save_memory():
            p["memory"] = box.get("1.0", "end-1c")
            self.e.log_event(f'Обновлены заметки памяти заключённого {p["name"]}.')
            self.autosave()
            win.destroy()
            self.refresh()
        ttk.Button(win, text="Сохранить заметки", command=save_memory).pack(fill="x", padx=12, pady=7)

    def delete_prisoner(self):
        p = self.selected_prisoner()
        if p and messagebox.askyesno("Удалить", f'Удалить {p["name"]} из списка заключённых?'):
            self.e.prisoners.remove(p)
            self.e.log_event(f'{p["name"]}: удалён из списка.')
            self.refresh()
            self.autosave()

    def clear_log(self):
        if messagebox.askyesno("Журнал", "Очистить журнал событий?"):
            self.e.log = []
            self.e.reset_history()
            self.refresh_log()
            self.autosave()

    def save_path(self):
        return self.app_dir() / "nagashar_save.json"

    def autosave(self):
        self.e.checkpoint_current()
        path = self.save_path()
        temp = path.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(self.e.save(), ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(path)
            return True
        except OSError as ex:
            self.status.configure(text=f"Ошибка сохранения: {ex}")
            return False

    def save(self):
        try:
            if self.autosave():
                messagebox.showinfo("Нагашар", f"Состояние сохранено:\n{self.save_path()}")
            else:
                messagebox.showerror("Нагашар", "Не удалось сохранить состояние. Проверьте права на папку приложения.")
        except Exception as ex:
            messagebox.showerror("Нагашар", f"Не удалось сохранить состояние:\n{ex}")

    def _load(self):
        path = self.save_path()
        if path.exists():
            try:
                self.e.load(json.loads(path.read_text(encoding="utf-8")))
            except Exception as ex:
                messagebox.showwarning("Нагашар", f"Не удалось загрузить сохранение: {ex}")

    def load_dialog(self):
        self._load()
        self.refresh()
        messagebox.showinfo("Нагашар", "Сохранение загружено.")

    def close(self):
        self.autosave()
        self.last_tick_monotonic = None
        if self.after_id:
            self.after_cancel(self.after_id)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
