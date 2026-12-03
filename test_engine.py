import copy
import json
import unittest

from nagashar import (
    Engine, FLOORS, CENTER, STARTS, SIZES, INTERVALS, BOSS_ROOMS,
    MINIBOSS_ROOMS, INITIAL_FLOORS, BONUS_ROOMS, PASSAGE_COUNT
)


def player(name="А", floor="В", layer=3, room=4):
    return {
        "name": name, "start_floor": floor, "start_layer": layer, "start_room": room,
        "floor": floor, "layer": layer, "room": room, "memory": "память",
        "group": "", "escaped": False
    }


class Engine150Tests(unittest.TestCase):
    def test_one_floor_at_a_time_geometry_and_floor_four_has_no_starts(self):
        e = Engine(seed=42)
        for floor in FLOORS:
            entry = e.maze_data[FLOORS.index(floor)]
            edges = e.active_passages(floor)
            graph = e._graph_from_edges(edges)
            pos_to_room, room_to_pos = e.current_layout(floor)
            self.assertEqual(len(pos_to_room), 49)
            self.assertEqual(len(room_to_pos), 49)
            self.assertEqual(len(edges), PASSAGE_COUNT)
            self.assertEqual(e.floor_route_status(floor)[1:], (True, PASSAGE_COUNT))
            self.assertEqual(graph[CENTER], set(BOSS_ROOMS))
            self.assertEqual(entry["has_starts"], floor != "Г")
            self.assertEqual(e.floor_route_status(floor)[0], 0 if floor == "Г" else 4)
            self.assertLessEqual(sum(len(ns) == 1 for v, ns in graph.items() if v != CENTER), 4)

            for boss_room in BOSS_ROOMS:
                same_ring = [n for n in graph[boss_room] if n.startswith("С1-")]
                self.assertEqual(len(same_ring), 1)

            for layer, numbers in MINIBOSS_ROOMS.items():
                for number in numbers:
                    room = f"С{layer}-{number:02d}"
                    neighbors = graph[room]
                    self.assertEqual(sum(n.startswith(f"С{layer}-") for n in neighbors), 2)
                    self.assertEqual(sum(n.startswith(f"С{layer-1}-") for n in neighbors), 1)
                    self.assertEqual(len(neighbors), 3)
                    next_special = BOSS_ROOMS if layer == 2 else tuple(
                        f"С2-{n:02d}" for n in MINIBOSS_ROOMS[2]
                    )
                    self.assertFalse(any(n in next_special for n in neighbors if n.startswith(f"С{layer-1}-")))

            for a, b in edges:
                pa, pb = room_to_pos[a], room_to_pos[b]
                self.assertEqual(abs(pa[0]-pb[0]) + abs(pa[1]-pb[1]), 1)

    def test_four_independent_routes(self):
        e = Engine(seed=2026)
        for h in range(24):
            for f in FLOORS:
                g=e._graph_from_edges(e.active_passages(f))
                minis={f"С2-{n:02d}" for n in MINIBOSS_ROOMS[2]}
                for bonus in BONUS_ROOMS:
                    ns=g[bonus]
                    self.assertEqual(len(ns),2)
                    self.assertEqual(len(ns & set(BOSS_ROOMS)),1)
                    self.assertEqual(len(ns & minis),1)
                for b in BOSS_ROOMS:
                    self.assertEqual(g[b]-{CENTER},g[b]&set(BONUS_ROOMS))
                    self.assertEqual(len(g[b]),2)
                for n in range(1,17):
                    self.assertEqual(len(g[f"С2-{n:02d}"] & set(BONUS_ROOMS)),int(n in MINIBOSS_ROOMS[2]))
                seen={"С3-01"};q=list(seen)
                while q:
                    for v in g[q.pop()]-seen-minis:seen.add(v);q.append(v)
                self.assertFalse(seen & set(BONUS_ROOMS));self.assertNotIn(CENTER,seen)
            e.advance(60)

    def test_no_bypass_on_either_border(self):
        e=Engine(seed=152)
        for hour in range(48):
            for f in FLOORS:
                g=e._graph_from_edges(e.active_passages(f))
                for r in (2,3):
                    for n in range(1,SIZES[r]+1):
                        inward={x for x in g[f"С{r}-{n:02d}"] if x.startswith(f"С{r-1}-")}
                        self.assertEqual(len(inward),int(n in MINIBOSS_ROOMS[r]))
                # Remove all S3 minibosses: no ordinary S3 room can reach S2.
                blocked={f"С3-{n:02d}" for n in MINIBOSS_ROOMS[3]}
                for n in range(1,25):
                    start=f"С3-{n:02d}"
                    if start in blocked:continue
                    seen={start};q=[start]
                    while q:
                        for v in g[q.pop()]-seen-blocked:seen.add(v);q.append(v)
                    self.assertTrue(all(v.startswith('С3-') for v in seen))
            e.advance(60)

    def test_unique_destinations_at_both_borders(self):
        for seed in range(8):
            e=Engine(seed=seed)
            for hour in range(48):
                for f in FLOORS:
                    g=e._graph_from_edges(e.active_passages(f))
                    for r in (2,3):
                        destinations=[]
                        for n in MINIBOSS_ROOMS[r]:
                            inward=[v for v in g[f'С{r}-{n:02d}'] if v.startswith(f'С{r-1}-')]
                            self.assertEqual(len(inward),1)
                            destinations.extend(inward)
                        self.assertEqual(len(set(destinations)),4)
                e.advance(60)

    def test_schedule(self):
        e = Engine(seed=11)
        original = copy.deepcopy(e.maze_data)
        e.advance(59)
        self.assertEqual(e.maze_data, original)
        e.advance(1)
        for floor in FLOORS:
            self.assertNotEqual(
                e.maze_data[FLOORS.index(floor)]["layout"][1],
                original[FLOORS.index(floor)]["layout"][1]
            )
        before_240 = copy.deepcopy(e.maze_data)
        e.advance(180)
        for floor in FLOORS:
            self.assertNotEqual(
                e.maze_data[FLOORS.index(floor)]["layout"][2],
                before_240[FLOORS.index(floor)]["layout"][2]
            )
        before_480 = copy.deepcopy(e.maze_data)
        e.advance(240)
        for floor in FLOORS:
            self.assertNotEqual(
                e.maze_data[FLOORS.index(floor)]["layout"][3],
                before_480[FLOORS.index(floor)]["layout"][3]
            )

    def test_manual_group_checkpoint_any_floor_layer_and_center(self):
        e = Engine(seed=13)
        p, q = player(), player("Б", "А", 2, 8)
        e.prisoners = [p, q]
        e.set_party_checkpoint("Г", 2, 13)
        self.assertEqual(e.party_checkpoint, {"floor": "Г", "layer": 2, "room": 13})
        self.assertEqual(e.respawn_location(p), ("Г", 2, 13))
        self.assertEqual(e.respawn_location(q), ("Г", 2, 13))
        e.reset_prisoner(p)
        e.reset_prisoner(q)
        self.assertEqual((p["floor"], p["layer"], p["room"]), ("Г", 2, 13))
        self.assertEqual((q["floor"], q["layer"], q["room"]), ("Г", 2, 13))

        e.set_party_checkpoint("А", 0, 0)
        self.assertEqual(e.respawn_location(p), ("А", 0, 0))
        self.assertEqual(e.route[0], "А")

    def test_individual_return_override_and_shared_point(self):
        e = Engine(seed=4)
        p, q = player(), player("Б")
        e.prisoners = [p, q]
        e.set_party_checkpoint("Б", 3, 10)
        self.assertEqual(e.respawn_location(q), ("Б", 3, 10))
        p.update(return_floor="Д", return_layer=1, return_room=6)
        self.assertEqual(e.respawn_location(p), ("Д", 1, 6))
        self.assertEqual(e.respawn_location(q), ("Б", 3, 10))
        e.reset_prisoner(p)
        self.assertEqual((p["floor"], p["layer"], p["room"]), ("Д", 1, 6))

    def test_automatic_checkpoint_only_on_s3_start_and_not_floor_four(self):
        e = Engine(seed=9)
        p, q = player(), player("Б")
        e.prisoners = [p, q]
        e.route = e._route_from("В")
        p.update(floor="В", layer=3, room=4)
        self.assertTrue(e.can_secure(p))
        self.assertTrue(e.secure_checkpoint(p))
        self.assertEqual(e.party_checkpoint, {"floor": "В", "layer": 3, "room": 4})
        self.assertEqual(e.respawn_location(q), ("В", 3, 4))
        p.update(floor="Г", layer=3, room=10)
        self.assertFalse(e.can_secure(p))

    def test_daily_shuffle_keeps_center_floor_and_checkpoint(self):
        e = Engine(seed=6)
        p, q = player(), player("Б")
        e.prisoners = [p, q]
        e.set_party_checkpoint("Б", 2, 7)
        e.advance(1440)
        self.assertEqual(e.cycle, 2)
        self.assertEqual(e.elapsed, 0)
        self.assertEqual(e.floors[3], "Г")
        self.assertEqual(set(e.floors), set(FLOORS))
        self.assertEqual(e.route[0], "Б")
        self.assertEqual((p["floor"], p["layer"], p["room"]), ("Б", 2, 7))
        self.assertEqual((q["floor"], q["layer"], q["room"]), ("Б", 2, 7))

    def test_rewind_restores_checkpoint_and_floor_order(self):
        e = Engine(seed=8)
        p = player()
        e.prisoners = [p]
        e.advance(1)
        original = copy.deepcopy(e.maze_data)
        original_floors = e.floors[:]
        e.advance(30)
        e.set_party_checkpoint("Г", 1, 5)
        e.advance(30)
        self.assertTrue(e.rewind(60))
        self.assertEqual(e.elapsed, 1)
        self.assertIsNone(e.party_checkpoint)
        self.assertEqual(e.floors, original_floors)
        self.assertEqual(e.maze_data, original)

    def test_save_reload_and_schema_migration(self):
        e = Engine(seed=5)
        p = player()
        e.prisoners = [p]
        e.set_party_checkpoint("Г", 0, 0)
        saved = json.loads(json.dumps(e.save()))
        loaded = Engine(seed=1)
        loaded.load(saved)
        self.assertEqual(loaded.party_checkpoint, e.party_checkpoint)
        self.assertEqual(loaded.respawn_location(loaded.prisoners[0]), ("Г", 0, 0))

        old = Engine(seed=2)
        old.prisoners = [player()]
        old.party_checkpoint = {"floor": "Б", "room": 10}
        old_data = old.save()
        old_data["schema_version"] = 11
        for prisoner in old_data["prisoners"]:
            prisoner.pop("start_layer", None)
        migrated = Engine(seed=3)
        migrated.load(old_data)
        self.assertEqual(migrated.prisoners[0]["start_layer"], 3)
        self.assertEqual(migrated.party_checkpoint, {"floor": "Б", "room": 10, "layer": 3})
        self.assertFalse(migrated.maze_data[FLOORS.index("Г")]["has_starts"])

    def test_incompatible_current_schema_maps_are_rebuilt(self):
        e=Engine(seed=123)
        e.prisoners=[player()]
        e.advance(61)
        e.set_party_checkpoint('В',3,10)
        saved=json.loads(json.dumps(e.save()))
        # Same schema, invalid connection in historical map.
        saved['maze_versions'][0][0]['passages_by_room_ids'].append(['С1-01','С1-02'])
        # Choose a guaranteed extra connection if it already exists.
        saved['maze_versions'][0][0]['passages_by_room_ids'].append(['С1-01','С1-04'])
        loaded=Engine(seed=456);loaded.load(saved)
        self.assertEqual(loaded.elapsed,61)
        self.assertEqual(loaded.party_checkpoint,e.party_checkpoint)
        self.assertEqual(loaded.prisoners,e.prisoners)
        self.assertEqual(len(loaded.history),1)
        for f in FLOORS:
            g=loaded._graph_from_edges(loaded.active_passages(f))
            self.assertEqual(len(loaded.active_passages(f)),54)
            for b in BONUS_ROOMS:
                self.assertEqual(len(g[b] & set(BOSS_ROOMS)),1)

    def test_full_reset_keeps_roster_but_clears_manual_returns(self):
        e = Engine(seed=7)
        p = player()
        e.prisoners = [p]
        e.set_party_checkpoint("Г", 2, 13)
        p.update(return_floor="А", return_layer=1, return_room=2)
        e.full_reset()
        self.assertEqual(e.elapsed, 0)
        self.assertIsNone(e.party_checkpoint)
        self.assertEqual(len(e.prisoners), 1)
        self.assertNotIn("return_floor", e.prisoners[0])
        self.assertEqual((e.prisoners[0]["floor"], e.prisoners[0]["layer"], e.prisoners[0]["room"]), ("В", 3, 4))
        self.assertFalse(e.maze_data[FLOORS.index("Г")]["has_starts"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
