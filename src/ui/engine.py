"""Back end of the LIFELINE interface: loads cases and runs the modules.

Everything here calls the same decision modules and campaign coordinator as
the command line; nothing is re-implemented. Results are shaped for display
(route paths for the map, chosen windows for the timeline, and so on) and
every module runs on its own, so one failing module gives one clear message
instead of stopping the run.
"""

from __future__ import annotations

import csv
import io
from collections import Counter, OrderedDict
from pathlib import Path
from threading import Lock
from time import perf_counter
from zipfile import ZipFile

from src.campaign import CALENDAR, DEFAULT_DATASET, day_world, seven_day_campaign
from src.data_loader import GROUP_SEED, iter_master_cases, load_workbook_cases, seed_sample_ids
from src.decisions.alarms import fifo_alarms, linear_scan_alarms, prioritize_alarms
from src.decisions.cable import kruskal, prim
from src.decisions.cargo import greedy_value_per_weight, solve_knapsack
from src.decisions.operations import (
    assignment_satisfies, greedy_rations, greedy_vertex_cover, is_vertex_cover,
    nearest_neighbor_tour, solve_safety_rules, solve_tour, solve_vertex_cover, subset_sum_rations,
)
from src.decisions.pipeline import matrix_chain_order, rod_cut
from src.decisions.radio import apply_script, edit_script, fixed_length_code, huffman_code, is_prefix_free, kmp_search, naive_search
from src.decisions.routing import dijkstra, fewest_roads
from src.decisions.scheduling import compatible, earliest_finish_greedy, weighted_interval_schedule
from src.decisions.serials import closest_pair, grade_school_multiply, karatsuba_multiply, serial_numbers
from src.validation import validate_dataset

ROOT = Path(__file__).resolve().parents[2]
MODULES = {
    "A": "Relief inventory (cargo)", "B": "Route planning", "C": "Rescue scheduling",
    "D": "Emergency queue (alarms)", "E": "Radio log", "F": "Cable layout",
    "G": "Pipeline and drums", "H": "Hard questions", "I": "Nearest sites and long numbers",
}
CATEGORY = {0: "Food", 1: "Water", 2: "Medicine", 3: "Tool", 4: "Shelter"}
MAP_NODE_LIMIT = 600


class UserError(ValueError):
    """An input problem the interface reports to the user as a message."""


class Engine:
    def __init__(self, dataset=DEFAULT_DATASET):
        self.dataset = Path(dataset)
        self.is_master = self.dataset.suffix.lower() == ".zip"
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._lock = Lock()
        self._index = None
        self._validation = None

    # ------------------------------------------------------------ dataset
    def info(self):
        if self._validation is None:
            errors = validate_dataset(self.dataset)
            self._validation = [msg for msgs in errors.values() for msg in msgs] if isinstance(errors, dict) else list(errors)
        index = self.index()
        tiers = Counter(row["tier"] for row in index)
        samples = {}
        if self.is_master:
            samples = seed_sample_ids(self.dataset, 4, GROUP_SEED)
        return {
            "dataset": "master_release_v1" if self.is_master else "phase1_workbook",
            "file": self.dataset.name, "valid": not self._validation, "errors": self._validation[:10],
            "case_count": len(index), "tiers": {t: tiers[t] for t in ("S", "M", "L", "X") if t in tiers},
            "seed": GROUP_SEED, "samples": samples, "modules": MODULES,
            "calendar": [{"day": d["day"], "event": d["event"]} for d in CALENDAR],
        }

    def index(self):
        if self._index is None:
            if self.is_master:
                with ZipFile(self.dataset) as archive, archive.open("cases.csv") as raw:
                    reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
                    self._index = [{"case_id": r["case_id"], "tier": r["tier"], "scenario": int(r["scenario"]),
                                    "group_no": r.get("group_no")} for r in reader]
            else:
                self._index = [{"case_id": c["case"]["case_id"], "tier": c["case"]["tier"], "scenario": c["case"]["scenario"],
                                "group_no": None} for c in load_workbook_cases(self.dataset)]
        return self._index

    def case(self, case_id):
        case_id = (case_id or "").strip()
        if not case_id:
            raise UserError("Choose a case first.")
        with self._lock:
            if case_id in self._cache:
                self._cache.move_to_end(case_id)
                return self._cache[case_id]
        if case_id not in {row["case_id"] for row in self.index()}:
            raise UserError(f"Case '{case_id}' is not in {self.dataset.name}. Case IDs look like 1-05 (group-case).")
        if self.is_master:
            found = next(iter_master_cases(self.dataset, case_ids=[case_id]), None)
        else:
            found = next((c for c in load_workbook_cases(self.dataset) if c["case"]["case_id"] == case_id), None)
        if found is None:
            raise UserError(f"Case '{case_id}' could not be loaded.")
        with self._lock:
            self._cache[case_id] = found
            while len(self._cache) > 6:
                self._cache.popitem(last=False)
        return found

    # ----------------------------------------------------------- overview
    def overview(self, case_id):
        case = self.case(case_id)
        meta = case["case"]
        waves = {}
        for row in case["waves"]:
            waves.setdefault(row["wave_no"], []).append(row["road_no"])
        sizes = {name: len(rows) for name, rows in case.items() if isinstance(rows, list)}
        sizes["radio_log symbols"] = sum(len(r["text"]) for r in case["radio_log"])
        network = None
        if len(case["locations"]) <= MAP_NODE_LIMIT:
            network = {
                "nodes": [{"id": l["loc_id"], "type": l["type"], "penalty": l["penalty"]} for l in case["locations"]],
                "edges": [{"road_no": r["road_no"], "u": r["u"], "v": r["v"], "minutes": r["minutes"], "cable": r["cable"]} for r in case["roads"]],
            }
        return {
            "case": meta, "provenance": case.get("provenance"), "claims": case.get("claims"), "sizes": sizes,
            "targets": [meta[f"target_{i}"] for i in range(3)], "waves": {str(k): v for k, v in sorted(waves.items())},
            "network": network, "map_limit": MAP_NODE_LIMIT,
            "sites": [{"site_no": s["site_no"], "x": s["x"], "y": s["y"]} for s in case["sites"][:3000]],
        }

    # ------------------------------------------------------------ modules
    def run(self, case_id, modules, day=1):
        case = self.case(case_id)
        if not modules:
            raise UserError("Select at least one module to run.")
        unknown = [m for m in modules if m not in MODULES]
        if unknown:
            raise UserError(f"Unknown module(s): {', '.join(unknown)}")
        if not 1 <= int(day) <= 7:
            raise UserError("Day must be between 1 and 7.")
        spec = CALENDAR[int(day) - 1]
        world = day_world(case, spec)
        results = {}
        for module in modules:
            started = perf_counter()
            try:
                body = getattr(self, f"_module_{module}")(case, world, spec)
                results[module] = {"ok": True, **body}
            except Exception as error:  # reported per module, never a crash
                results[module] = {"ok": False, "error": f"{type(error).__name__}: {error}"}
            results[module]["seconds"] = round(perf_counter() - started, 4)
        return {"case_id": case_id, "day": spec["day"], "event": spec["event"], "world": {
            "destination": world["destination"], "closed_roads": world["closed"], "wave": world["wave"],
            "unavailable_windows": world["unavailable_windows"], "added_alarm": world["added_alarm"],
        }, "results": results}

    def _module_A(self, case, world, spec):
        capacity = case["case"]["capacity"]
        if spec.get("no_loading"):
            return {"messages": ["Day 7 is the evacuation: no loading. Showing the day-1 crate values."], **self._cargo(case["crates"], capacity)}
        return {"messages": [], **self._cargo(world["crates"], capacity)}

    @staticmethod
    def _cargo(crates, capacity):
        if not crates:
            return {"messages": ["This case has no crates: nothing to load."], "capacity": capacity}
        exact = solve_knapsack(crates, capacity)
        greedy = greedy_value_per_weight(crates, capacity)
        lookup = {c["crate_id"]: c for c in crates}
        chosen = set(exact["crate_ids"])
        rows = sorted(crates, key=lambda c: (c["crate_id"] not in chosen, -c["value"] / c["weight"]))[:60]
        messages = []
        if exact["weight"] > capacity:
            messages.append("Invariant broken: load exceeds capacity.")
        if not exact["crate_ids"]:
            messages.append("No crate fits in the truck (insufficient capacity).")
        return {
            "capacity": capacity, "crate_count": len(crates),
            "primary": {"name": "0/1 knapsack DP", "value": exact["value"], "weight": exact["weight"], "crates": len(exact["crate_ids"]), "ops": exact["ops"]},
            "baseline": {"name": "value/weight greedy", "value": greedy["value"], "weight": greedy["weight"], "crates": len(greedy["crate_ids"]), "ops": greedy["ops"]},
            "gap": exact["value"] - greedy["value"],
            "table": [{"crate": c["crate_id"], "category": CATEGORY.get(c["cat"], c["cat"]), "weight": c["weight"], "value": c["value"],
                       "dp": c["crate_id"] in chosen, "greedy": c["crate_id"] in set(greedy["crate_ids"])} for c in rows],
            "messages": messages, "chosen_ids": sorted(lookup.keys() & chosen)[:400],
        }

    def _module_B(self, case, world, spec):
        locations, roads, closed = world["locations"], world["roads"], world["closed"]
        best = dijkstra(locations, roads, 0, closed)
        hops = fewest_roads(locations, roads, 0, closed)
        targets, messages = [], []
        for i in range(3):
            target = case["case"][f"target_{i}"]
            a, b = best["paths"][target], hops["paths"][target]
            if a["cost"] is None:
                messages.append(f"Target {target} cannot be reached from the HQ on day {spec['day']}: no open route.")
            targets.append({"label": f"target_{i}", "target": target, "cost": a["cost"], "path": a["path"], "road_nos": a["road_nos"],
                            "fewest_cost": b["cost"], "fewest_roads": b.get("roads"), "fewest_path": b["path"], "fewest_road_nos": b["road_nos"]})
        return {"destination": world["destination"], "closed": closed, "reachable": len(best["reachable"]), "locations": len(locations),
                "targets": targets, "ops": {"dijkstra": best["ops"], "bfs": hops["ops"]}, "messages": messages,
                "unreachable": sorted(set(range(len(locations))) - set(best["reachable"]))[:200]}

    def _module_C(self, case, world, spec):
        windows = world["windows"]
        if not windows:
            return {"messages": ["No rescue windows are available today."], "available": 0}
        by_value = weighted_interval_schedule(windows, "value")
        by_count = weighted_interval_schedule(windows, "count")
        greedy = earliest_finish_greedy(windows)
        lookup = {w["window_id"]: w for w in windows}
        if not compatible([lookup[i] for i in by_value["window_ids"]]):
            raise AssertionError("chosen windows overlap")
        return {
            "available": len(windows), "unavailable": world["unavailable_windows"],
            "primary": {"name": "weighted interval DP (value)", "value": by_value["value"], "count": by_value["count"], "ops": by_value["ops"]},
            "count_dp": {"name": "interval DP (count)", "count": by_count["count"], "value": by_count["value"]},
            "baseline": {"name": "earliest-finish greedy", "value": greedy["value"], "count": greedy["count"], "ops": greedy["ops"]},
            "timeline": [{"id": w["window_id"], "start": w["start"], "finish": w["finish"], "value": w["value"],
                          "dp": w["window_id"] in set(by_value["window_ids"]), "greedy": w["window_id"] in set(greedy["window_ids"])}
                         for w in sorted(windows, key=lambda w: (w["start"], w["finish"]))[:120]],
            "messages": [],
        }

    def _module_D(self, case, world, spec):
        incidents = world["incidents"]
        if not incidents:
            return {"messages": ["The alarm queue is empty: nothing to release."], "count": 0}
        heap, scan, fifo = prioritize_alarms(incidents), linear_scan_alarms(incidents), fifo_alarms(incidents)
        lookup = {a["alarm_id"]: a for a in incidents}
        first = [{"release_tick": t, "alarm": a, "arrived": lookup[a]["tick"], "priority": lookup[a]["priority"]}
                 for a, t in zip(heap["release_order"][:40], heap["release_ticks"][:40])]
        return {
            "count": heap["count"], "added_alarm": world["added_alarm"], "same_order": heap["release_order"] == scan["release_order"],
            "rows": [{"name": "binary heap", "weighted_wait": heap["priority_weighted_wait"], "max_wait": heap["max_wait"], "ops": heap["ops"]},
                     {"name": "linear scan", "weighted_wait": scan["priority_weighted_wait"], "max_wait": scan["max_wait"], "ops": scan["ops"]},
                     {"name": "FIFO (reference)", "weighted_wait": fifo["priority_weighted_wait"], "max_wait": fifo["max_wait"], "ops": fifo["ops"]}],
            "first": first, "messages": [],
        }

    def _module_E(self, case, world, spec):
        text = "".join(r["text"] for r in sorted(case["radio_log"], key=lambda r: r["part"]))
        patterns = []
        for row in sorted(case["radio_patterns"], key=lambda r: r["pattern_no"]):
            kmp = kmp_search(text, row["pattern"])
            naive = naive_search(text, row["pattern"])
            patterns.append({"pattern_no": row["pattern_no"], "pattern": row["pattern"][:40], "declared": row["count"], "found": len(kmp["positions"]),
                             "positions": kmp["positions"][:8], "kmp_ops": kmp["ops"], "naive_ops": naive["ops"], "match": len(kmp["positions"]) == row["count"]})
        reports = case["radio_reports"]
        edits = edit_script(reports["report_a"], reports["report_b"])
        huffman, fixed = huffman_code(text), fixed_length_code(text)
        freq = Counter(text)
        messages = []
        if apply_script(reports["report_a"], edits["script"]) != reports["report_b"]:
            messages.append("Edit script does not reproduce report B.")
        if edits["distance"] > case["case"]["edit_bound"]:
            messages.append(f"Edit distance {edits['distance']} is above the edit bound {case['case']['edit_bound']}.")
        if not is_prefix_free(huffman["code"]):
            messages.append("Huffman code is not prefix-free.")
        return {
            "symbols": len(text), "patterns": patterns,
            "edit": {"distance": edits["distance"], "bound": case["case"]["edit_bound"], "script": edits["script"][:30],
                     "a": reports["report_a"][:300], "b": reports["report_b"][:300], "ops": edits["ops"]},
            "code": {"huffman_bits": huffman["total_bits"], "fixed_bits": fixed["total_bits"],
                     "table": [{"symbol": s, "count": freq[s], "code": huffman["code"][s]} for s, _ in freq.most_common(40)]},
            "messages": messages,
        }

    def _module_F(self, case, world, spec):
        count = len(world["locations"])
        a = kruskal(count, world["roads"], 0, world["closed"])
        b = prim(count, world["roads"], 0, world["closed"])
        messages = [] if a["cost"] == b["cost"] else ["Kruskal and Prim disagree on the cost."]
        if len(a["reachable"]) < count:
            messages.append(f"{count - len(a['reachable'])} locations are cut off from the HQ today; the cable covers the {len(a['reachable'])} reachable ones.")
        return {"primary": {"name": "Kruskal + union-find", "cost": a["cost"], "roads": len(a["road_nos"]), "ops": a["ops"]},
                "baseline": {"name": "Prim + binary heap", "cost": b["cost"], "roads": len(b["road_nos"]), "ops": b["ops"]},
                "reachable": len(a["reachable"]), "road_nos": a["road_nos"], "closed": world["closed"], "messages": messages}

    def _module_G(self, case, world, spec):
        chain = matrix_chain_order(case["pipeline_dims"])
        drums = rod_cut(case["drum_prices"])
        order = chain["order"]
        return {"chain": {"matrices": chain["matrix_count"], "cost": chain["cost"], "order": order if len(order) < 600 else order[:600] + " ...", "ops": chain["ops"]},
                "drum": {"length": drums["length"], "revenue": drums["revenue"], "cuts": drums["cuts"][:60], "ops": drums["ops"]},
                "claims": {k: (case.get("claims") or {}).get(k) for k in ("drum_opt",)}, "messages": []}

    def _module_H(self, case, world, spec):
        meta, messages = case["case"], []
        tour = solve_tour(case["sites"])
        nn = nearest_neighbor_tour(case["sites"])
        if not tour["optimal"]:
            messages.append(f"{len(case['sites'])} sites is above the exact limit of 12: the tour is a heuristic ({tour['method']}), not proven shortest.")
        cover = solve_vertex_cover(case["sensor_edges"], meta["sensor_nodes"], meta["sensor_k"], budget=200_000)
        greedy_cover = greedy_vertex_cover(case["sensor_edges"], meta["sensor_nodes"])
        if cover.get("decided") is False or cover["method"] != "bounded_search":
            messages.append("The exact cover search ran out of its node budget: the cover shown is the greedy heuristic.")
        elif not cover.get("within_k"):
            messages.append(f"No sensor cover with at most k = {meta['sensor_k']} nodes exists.")
        if cover["nodes"] and not is_vertex_cover(case["sensor_edges"], cover["nodes"]):
            raise AssertionError("cover misses an edge")
        safety = solve_safety_rules(case["safety_rules"], meta["safety_vars"])
        if not safety["satisfiable"]:
            messages.append("The safety rules cannot all be satisfied: no assignment exists.")
        elif not assignment_satisfies(case["safety_rules"], safety["assignment"]):
            raise AssertionError("assignment breaks a rule")
        rations = subset_sum_rations(case["rations"], meta["rations_target"])
        greedy = greedy_rations(case["rations"], meta["rations_target"])
        if not rations["feasible"]:
            messages.append(f"No ration selection sums exactly to {meta['rations_target']}.")
        return {
            "tour": {"method": tour["method"], "optimal": tour["optimal"], "length": tour["length"], "order": tour["order"],
                     "nn_length": nn["length"], "nn_order": nn["order"], "claim": (case.get("claims") or {}).get("tour_opt")},
            "cover": {"method": cover["method"], "size": cover["size"], "k": meta["sensor_k"], "nodes": cover["nodes"][:80],
                      "greedy_size": greedy_cover["size"], "edges": len(case["sensor_edges"]), "claim": (case.get("claims") or {}).get("cover_min")},
            "safety": {"satisfiable": safety["satisfiable"], "switches": meta["safety_vars"], "rules": len(case["safety_rules"]), "ops": safety["ops"],
                       "assignment": "".join(str(safety["assignment"][i]) for i in sorted(safety["assignment"]))[:200] if safety["satisfiable"] else ""},
            "rations": {"target": meta["rations_target"], "feasible": rations["feasible"], "items": rations["item_ids"][:60],
                        "greedy_feasible": greedy["feasible"], "greedy_total": greedy["total"], "ops": rations["ops"]},
            "messages": messages,
        }

    def _module_I(self, case, world, spec):
        pair = closest_pair(case["sites"])
        messages = []
        if pair["squared_distance"] is None:
            messages.append("Fewer than two sites: no closest pair.")
        numbers = serial_numbers(case["crates"])
        product = None
        if numbers:
            fast = karatsuba_multiply(*numbers)
            product = {"digits": [len(n) for n in numbers], "product_digits": len(fast["product"]), "head": fast["product"][:60],
                       "tail": fast["product"][-20:], "karatsuba_ops": fast["ops"]}
            if max(len(n) for n in numbers) <= 6000:
                slow = grade_school_multiply(*numbers)
                product["grade_school_ops"] = slow["ops"]
                if slow["product"] != fast["product"]:
                    messages.append("Karatsuba and grade-school products differ.")
        else:
            messages.append("Fewer than two crates: no long numbers to multiply.")
        return {"pair": pair, "product": product, "messages": messages}

    # ------------------------------------------------------------ campaign
    def campaign(self, case_id):
        case = self.case(case_id)
        return seven_day_campaign(case)


def load_results(root=ROOT / "results"):
    """Experiment outputs for the Experiments tab (empty lists if not run)."""
    def read(name):
        path = root / name
        if not path.is_file():
            return []
        with open(path, newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    plots = sorted(p.name for p in (root / "plots").glob("*.svg")) if (root / "plots").is_dir() else []
    return {"results": read("results.csv"), "fits": read("fits.csv"), "plots": plots}
