"""Independent, read-only checks for the exported workbook."""

from pathlib import Path
import sys

from openpyxl import load_workbook

from generator.export_excel import SHEETS


def validate_workbook(path):
    path = Path(path)
    errors = {f"V{i}": [] for i in range(1, 9)}
    try:
        wb = load_workbook(path, read_only=False, data_only=False)
    except Exception as exc:
        errors["V1"].append(f"Cannot open workbook: {exc}")
        return errors
    expected = list(SHEETS)
    if wb.sheetnames != expected:
        errors["V1"].append(f"Sheet names/order mismatch: {wb.sheetnames}")
    tables = {}
    for name, headers in SHEETS.items():
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        actual = [c.value for c in ws[1]]
        if actual != headers:
            errors["V1"].append(f"{name}: expected headers {headers}, found {actual}")
        if ws.merged_cells.ranges:
            errors["V1"].append(f"{name}: merged cells are not allowed")
        rows = list(ws.iter_rows(values_only=True))
        if any(all(v is None for v in row) for row in rows[1:]):
            errors["V1"].append(f"{name}: empty row found")
        if any(c.data_type == "f" for row in ws.iter_rows() for c in row):
            errors["V1"].append(f"{name}: formulas are not allowed")
        tables[name] = [dict(zip(headers, row)) for row in rows[1:] if any(v is not None for v in row)]
    cases = tables.get("cases", [])
    ids = [r["case_id"] for r in cases]
    expected_ids = [f"19-{n:02d}" for n in range(50)]
    if ids != expected_ids:
        errors["V1"].append("Expected sorted case IDs 19-00 through 19-49")
    if len(cases) != 50:
        errors["V1"].append(f"Expected 50 case rows, found {len(cases)}")
    case_map = {r["case_id"]: r for r in cases}
    for name, rows in tables.items():
        if name == "cases":
            continue
        keys = [(r.get("case_id"), next((v for k, v in r.items() if k != "case_id"), None)) for r in rows]
        if keys != sorted(keys, key=lambda x: (str(x[0]), x[1] if isinstance(x[1], (int, float)) else str(x[1]))):
            errors["V1"].append(f"{name}: rows are not sorted by case ID and second column")
        if any(r.get("case_id") not in case_map for r in rows):
            errors["V3"].append(f"{name}: unknown case reference")

    by_case = {name: {} for name in tables if name not in ("cases", "claims", "radio_reports")}
    for name, rows in tables.items():
        if name in by_case:
            for row in rows:
                by_case[name].setdefault(row["case_id"], []).append(row)
    for expected_no, case in enumerate(cases):
        cid = case["case_id"]
        if case["case_no"] != expected_no or case["tier"] != ("S" if expected_no < 20 else "M" if expected_no < 40 else "L" if expected_no < 46 else "X") or case["scenario"] != expected_no % 6 + 1:
            errors["V1"].append(f"{cid}: case number, tier, or scenario mismatch")
        crates = by_case.get("crates", {}).get(cid, [])
        locs = by_case.get("locations", {}).get(cid, [])
        roads = by_case.get("roads", {}).get(cid, [])
        waves = by_case.get("waves", {}).get(cid, [])
        if len({x["crate_id"] for x in crates}) != len(crates) or sorted(x["crate_id"] for x in crates) != list(range(1, len(crates)+1)):
            errors["V3"].append(f"{cid}: crate IDs are not unique and consecutive")
        weights = sum(x["weight"] for x in crates)
        if any(not (0 <= x["cat"] <= 4 and 1 <= x["weight"] <= 20 and 10 <= x["value"] <= 100 and 0 <= x["expiry"] <= 999 and 10_000_000 <= x["serial"] <= 99_999_999) for x in crates):
            errors["V2"].append(f"{cid}: crate range violation")
        if len({x["serial"] for x in crates}) != len(crates):
            errors["V3"].append(f"{cid}: duplicate crate serial")
        if not (0.1 * weights <= case["capacity"] <= 0.7 * weights):
            errors["V2"].append(f"{cid}: cargo capacity outside 10%-70% of crate weight")
        nloc = len(locs)
        if any(not 0 <= x["u"] < nloc or not 0 <= x["v"] < nloc or x["u"] == x["v"] for x in roads):
            errors["V3"].append(f"{cid}: invalid road endpoint")
        if len({x["road_no"] for x in roads}) != len(roads):
            errors["V3"].append(f"{cid}: duplicate road ID")
        wave_roads = [x["road_no"] for x in waves]
        if len(set(wave_roads)) != len(wave_roads) or any(x not in {r["road_no"] for r in roads} for x in wave_roads):
            errors["V4"].append(f"{cid}: invalid or repeated closure road")
        wave_ids = {x["wave_no"] for x in waves}
        wave_limit = max(1, len(roads) // 4)
        if not wave_ids or wave_ids != set(range(1, max(wave_ids) + 1)) or any(sum(x["wave_no"] == wave for x in waves) > wave_limit for wave in wave_ids):
            errors["V4"].append(f"{cid}: closure wave IDs or sizes invalid")
        # Original graph connectivity, before closures.
        adjacency = [[] for _ in locs]
        for road in roads:
            if 0 <= road["u"] < nloc and 0 <= road["v"] < nloc:
                adjacency[road["u"]].append(road["v"]); adjacency[road["v"]].append(road["u"])
        seen = {0} if locs else set(); stack = list(seen)
        while stack:
            for nxt in adjacency[stack.pop()]:
                if nxt not in seen: seen.add(nxt); stack.append(nxt)
        if len(seen) != nloc:
            errors["V4"].append(f"{cid}: road graph is disconnected")
        if case["scenario"] == 5 and wave_roads:
            closed = set(wave_roads)
            remaining_adj = [[] for _ in locs]
            for road in roads:
                if road["road_no"] not in closed and 0 <= road["u"] < nloc and 0 <= road["v"] < nloc:
                    remaining_adj[road["u"]].append(road["v"]); remaining_adj[road["v"]].append(road["u"])
            reached={0} if nloc else set(); todo=list(reached)
            while todo:
                for nxt in remaining_adj[todo.pop()]:
                    if nxt not in reached: reached.add(nxt); todo.append(nxt)
            if all(case[f"target_{i}"] in reached for i in range(3)):
                errors["V7"].append(f"{cid}: Landslide closures leave every target reachable")
        log = by_case.get("radio_log", {}).get(cid, [])
        log.sort(key=lambda x: x["part"])
        text = "".join(x["text"] for x in log)
        patterns = by_case.get("radio_patterns", {}).get(cid, [])
        alphabet = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
        if any(len(x["text"]) > 10000 or any(c not in alphabet for c in x["text"]) for x in log):
            errors["V5"].append(f"{cid}: radio log part length or alphabet violation")
        if len(patterns) != 6 or any(len(x["pattern"]) != n for x, n in zip(sorted(patterns, key=lambda p:p["pattern_no"]), [2,4,8,12,20,40])):
            errors["V5"].append(f"{cid}: radio pattern count/length violation")
        for p in patterns:
            count = sum(1 for i in range(len(text)-len(p["pattern"])+1) if text.startswith(p["pattern"], i))
            if p["count"] != count: errors["V5"].append(f"{cid}: stale count for radio pattern {p['pattern_no']}")
        if patterns and (not any(p["count"] for p in patterns) or not any(not p["count"] for p in patterns)):
            errors["V5"].append(f"{cid}: patterns must include present and absent examples")
        windows = by_case.get("windows", {}).get(cid, [])
        if any(not (0 <= w["start"] < w["finish"] <= 1440 and 5 <= w["finish"]-w["start"] <= 480 and 1 <= w["value"] <= 100) for w in windows):
            errors["V2"].append(f"{cid}: window range violation")
        for sheet, field, limit in [("incidents", "priority", (1,10)), ("sites","x",(0,999)), ("sites","y",(0,999)), ("pipeline_dims","dim",(2,100)), ("drum_prices","price",(1,500)), ("rations","value",(1,1000))]:
            if any(not limit[0] <= row[field] <= limit[1] for row in by_case.get(sheet, {}).get(cid, [])):
                errors["V2"].append(f"{cid}: {sheet} range violation")
        # Verify planted tour, sensor cover, 3-SAT assignment, and ration target.
        tour = sorted(by_case.get("tour", {}).get(cid, []), key=lambda x:x["step"])
        site_ids = {x["site_no"] for x in by_case.get("sites", {}).get(cid, [])}
        if len(tour) != len(site_ids) or (tour and (tour[0]["site_no"] != 0 or {x["site_no"] for x in tour} != site_ids)):
            errors["V6"].append(f"{cid}: planted tour invalid")
        cover = {x["node"] for x in by_case.get("sensor_cover", {}).get(cid, [])}
        sensor_edges = by_case.get("sensor_edges", {}).get(cid, [])
        if len({(x["u"], x["v"]) for x in sensor_edges}) != len(sensor_edges) or any(x["u"] == x["v"] or not (0 <= x["u"] < case["sensor_nodes"] and 0 <= x["v"] < case["sensor_nodes"]) for x in sensor_edges) or len(cover) != case["sensor_k"]:
            errors["V3"].append(f"{cid}: sensor IDs/edges/cover size invalid")
        if any(e["u"] not in cover and e["v"] not in cover for e in sensor_edges):
            errors["V6"].append(f"{cid}: planted sensor cover invalid")
        assign = {x["switch"]: x["value"] for x in by_case.get("safety_planted", {}).get(cid, [])}
        for rule in by_case.get("safety_rules", {}).get(cid, []):
            if not any((assign.get(abs(lit)) == 1 if lit > 0 else assign.get(abs(lit)) == 0) for lit in (rule["lit_1"],rule["lit_2"],rule["lit_3"])):
                errors["V6"].append(f"{cid}: planted safety assignment violates rule {rule['rule_no']}"); break
        if sum(x["value"] for x in by_case.get("rations", {}).get(cid, []) if x["planted"] == 1) != case["rations_target"]:
            errors["V6"].append(f"{cid}: ration target mismatch")
    claims = tables.get("claims", [])
    if {x["case_id"] for x in claims} != {x["case_id"] for x in cases if x["tier"] == "S"}:
        errors["V5"].append("Claims must exist for Tier S cases only")
    # V7: scenario signatures and dataset-wide invariants.
    module_names = ["crates", "locations", "roads", "waves", "radio_log", "radio_patterns", "windows", "incidents", "sites", "pipeline_dims", "drum_prices", "sensor_edges", "safety_rules", "rations"]
    seen = {name: set() for name in module_names}
    greedy_suboptimal = 0
    expensive_hop_examples = 0
    for case in cases:
        cid, scenario = case["case_id"], case["scenario"]
        get = lambda sheet: by_case.get(sheet, {}).get(cid, [])
        crates, locs, roads, waves, windows = get("crates"), get("locations"), get("roads"), get("waves"), get("windows")
        cats = [x["cat"] for x in crates]
        degree = [0] * len(locs)
        for road in roads:
            if 0 <= road["u"] < len(locs) and 0 <= road["v"] < len(locs):
                degree[road["u"]] += 1; degree[road["v"]] += 1
        if scenario == 1 and (sum(x in (0,1) for x in cats) < .55*len(cats) or sum(x["penalty"] >= 2 for x in locs) < .4*len(locs) or len({x["wave_no"] for x in waves}) < 3 or not (2.2 <= sum(degree)/max(1,len(degree)) <= 3.2)):
            errors["V7"].append(f"{cid}: Delta Flood signature failed")
        if scenario == 2 and (sum(x in (2,3) for x in cats) < .45*len(cats) or sum(x["priority"] for x in get("incidents"))/max(1,len(get("incidents"))) < 6):
            errors["V7"].append(f"{cid}: Mountain Earthquake signature failed")
        if scenario == 3 and (sum(x["type"] == "S" for x in locs) < .25*len(locs) or len({x["wave_no"] for x in waves}) < 3 or len(set("".join(x["text"] for x in get("radio_log")))) < 30 or not any(a["start"] < b["finish"] and b["start"] < a["finish"] for i,a in enumerate(windows) for b in windows[i+1:])):
            errors["V7"].append(f"{cid}: Coastal Cyclone signature failed")
        if scenario == 4 and (sum(degree)/max(1,len(degree)) < 3.5 or (case["tier"] in ("M","L","X") and cats.count(4) < .1*len(cats))):
            errors["V7"].append(f"{cid}: Urban Flash Flood signature failed")
        if scenario == 5 and (sum(degree)/max(1,len(degree)) > 2.4 or max(degree, default=0) > 4 or len({x["wave_no"] for x in waves}) < 3):
            errors["V7"].append(f"{cid}: Landslide Corridor signature failed")
        if scenario == 6 and (sum(x in (1,2) for x in cats) < .55*len(cats) or sum(x["expiry"] <= 300 for x in crates) < .5*len(crates) or max(("".join(x["text"] for x in get("radio_log")).count(c) for c in set("".join(x["text"] for x in get("radio_log")))), default=0) < .25*sum(len(x["text"]) for x in get("radio_log"))):
            errors["V7"].append(f"{cid}: Outbreak Camp signature failed")
        for module in module_names:
            module_rows = get(module)
            if len(module_rows) >= 8:
                fp = tuple(tuple(sorted(row.items())) for row in module_rows)
                if fp in seen[module]: errors["V7"].append(f"{cid}: repeated {module} module")
                seen[module].add(fp)
        if case["tier"] == "S":
            cap = case["capacity"]
            greedy_value, remaining = 0, cap
            for crate in sorted(crates, key=lambda x: x["value"]/max(1, x["weight"]), reverse=True):
                if crate["weight"] <= remaining:
                    greedy_value += crate["value"]; remaining -= crate["weight"]
            dp=[0]*(cap+1)
            for crate in crates:
                for c in range(cap,crate["weight"]-1,-1): dp[c]=max(dp[c],dp[c-crate["weight"]]+crate["value"])
            greedy_suboptimal += greedy_value < dp[cap]
        if 5 <= case["case_no"] <= 9:
            edge_lookup={frozenset((r["u"],r["v"])):r for r in roads}
            direct=edge_lookup.get(frozenset((0,2)))
            first=edge_lookup.get(frozenset((0,1)))
            second=edge_lookup.get(frozenset((1,2)))
            if direct and first and second and direct["minutes"] >= 1.5*(first["minutes"]+second["minutes"]):
                expensive_hop_examples += 1
    if greedy_suboptimal < 5:
        errors["V7"].append(f"Only {greedy_suboptimal} Tier S cases have suboptimal value/kg greedy")
    if expensive_hop_examples < 5:
        errors["V7"].append(f"Only {expensive_hop_examples} Tier S cases have an expensive fewest-road route")
    densities = [len(by_case.get("safety_rules", {}).get(c["case_id"], []))/c["safety_vars"] for c in cases if c["tier"] in ("M","L")]
    if len(densities) != 26 or any(not 2.5 <= x <= 6.0 for x in densities):
        errors["V7"].append("M/L safety density distribution/count invalid")
    # V8: deliberate trap checks.
    def shortest_route(cid, use_minutes):
        n = len(by_case.get("locations", {}).get(cid, [])); graph = [[] for _ in range(n)]
        for edge in by_case.get("roads", {}).get(cid, []):
            cost = edge["minutes"] if use_minutes else 1
            graph[edge["u"]].append((edge["v"],cost)); graph[edge["v"]].append((edge["u"],cost))
        import heapq
        dist=[10**18]*n
        if n: dist[0]=0
        heap=[(0,0)] if n else []
        while heap:
            d,u=heapq.heappop(heap)
            if d != dist[u]: continue
            for v,w in graph[u]:
                if d+w<dist[v]: dist[v]=d+w; heapq.heappush(heap,(d+w,v))
        return dist
    for case_no in range(46,50):
        cid=f"19-{case_no:02d}"
        if case_no == 46:
            crates=by_case.get("crates",{}).get(cid,[])
            fields=["cat","weight","value","expiry","serial"]
            monotonic=sum(all(a[k]<=b[k] for a,b in zip(crates,crates[1:])) or all(a[k]>=b[k] for a,b in zip(crates,crates[1:])) for k in fields)
            if monotonic < 3: errors["V8"].append("19-46: dock-order trap not satisfied")
        elif case_no == 47:
            crates=by_case.get("crates",{}).get(cid,[]); cap=case_map[cid]["capacity"]
            greedy=0; left=cap
            for x in sorted(crates,key=lambda x:x["value"]/max(1,x["weight"]),reverse=True):
                if x["weight"]<=left: greedy+=x["value"]; left-=x["weight"]
            dp=[0]*(cap+1)
            for x in crates:
                for c in range(cap,x["weight"]-1,-1): dp[c]=max(dp[c],dp[c-x["weight"]]+x["value"])
            if not dp[cap] or greedy/dp[cap] > .6000001: errors["V8"].append("19-47: greedy ratio exceeds 60% of optimum")
        elif case_no == 48:
            hops, costs=shortest_route(cid,False), shortest_route(cid,True)
            n=len(hops); graph=[[] for _ in range(n)]
            for edge in by_case.get("roads",{}).get(cid,[]):
                graph[edge["u"]].append((edge["v"],edge["minutes"])); graph[edge["v"]].append((edge["u"],edge["minutes"]))
            # Lexicographic Dijkstra computes minimum minutes among routes
            # that use the fewest roads.
            import heapq
            best=[(10**18,10**18)]*n
            if n: best[0]=(0,0)
            heap=[(0,0,0)] if n else []
            while heap:
                h,t,u=heapq.heappop(heap)
                if (h,t)!=best[u]: continue
                for v,w in graph[u]:
                    candidate=(h+1,t+w)
                    if candidate<best[v]: best[v]=candidate; heapq.heappush(heap,(candidate[0],candidate[1],v))
            if not any(costs[i] < 10**18 and costs[i] > 0 and best[i][1] >= 1.5*costs[i] for i in range(1,n)):
                errors["V8"].append("19-48: fewest-road route is not at least 1.5x a cheapest route")
        elif case_no == 49:
            text="".join(x["text"] for x in sorted(by_case.get("radio_log",{}).get(cid,[]),key=lambda x:x["part"]))
            pats=by_case.get("radio_patterns",{}).get(cid,[])
            if not text or max((text.count(ch) for ch in set(text)),default=0)<.25*len(text) or sum(p["count"]==0 for p in pats)<1:
                errors["V8"].append("19-49: near-miss radio trap missing")
    return errors


def main():
    path = Path(__file__).resolve().parents[1] / "data" / "cases.xlsx"
    results = validate_workbook(path)
    lines = [f"Workbook checked: {path}"]
    for name, failures in results.items():
        lines.append(f"{name}: {'FAILED' if failures else 'PASSED'}")
        lines.extend(f"  - {item}" for item in failures)
    passed = not any(results.values())
    lines.append("Overall: " + ("PASSED" if passed else "FAILED"))
    report = Path(__file__).resolve().parents[1] / "validation_report.txt"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

