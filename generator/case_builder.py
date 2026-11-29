
import math

from generator.seed import make_rng, get_case_id, get_scenario
from generator.config import GROUP_NUMBER
from generator.tier_config import get_case_tier, get_case_sizes

from generator.modules.radio import count_overlapping
from generator.modules.locations import generate_locations
from generator.modules.roads import generate_roads
from generator.modules.crates import generate_crates, calculate_capacity
from generator.modules.waves import generate_waves
from generator.modules.radio import (
    generate_radio_log,
    join_radio_log,
    generate_radio_patterns,
    generate_radio_reports,
)
from generator.modules.windows import generate_windows
from generator.modules.incidents import generate_incidents
from generator.modules.sites import generate_sites, generate_tour, tour_length
from generator.modules.pipeline import generate_pipeline_dimensions
from generator.modules.drums import generate_drum_prices
from generator.modules.sensors import generate_sensor_graph
from generator.modules.safety import generate_safety
from generator.modules.rations import generate_rations

from generator.scenarios import apply_scenario
from generator.traps import apply_trap, apply_global_challenges


def build_case(case_no, group_seed=GROUP_NUMBER):
    if not 0 <= case_no <= 49:
        raise ValueError("Case number must be between 0 and 49")

    scenario = get_scenario(case_no)
    tier = get_case_tier(case_no)

    size_rng = make_rng(group_seed, case_no, "sizes")
    sizes = get_case_sizes(case_no, size_rng)

    # Use a separate deterministic random stream for each module.
    location_rng = make_rng(group_seed, case_no, "locations")
    road_rng = make_rng(group_seed, case_no, "roads")
    crate_rng = make_rng(group_seed, case_no, "crates")
    wave_rng = make_rng(group_seed, case_no, "waves")
    radio_rng = make_rng(group_seed, case_no, "radio")
    window_rng = make_rng(group_seed, case_no, "windows")
    incident_rng = make_rng(group_seed, case_no, "incidents")
    site_rng = make_rng(group_seed, case_no, "sites")
    pipeline_rng = make_rng(group_seed, case_no, "pipeline")
    drum_rng = make_rng(group_seed, case_no, "drums")
    sensor_rng = make_rng(group_seed, case_no, "sensors")
    safety_rng = make_rng(group_seed, case_no, "safety")
    ration_rng = make_rng(group_seed, case_no, "rations")

    # Locations and roads.
    locations = generate_locations(
        location_rng,
        sizes["locations"],
    )

    if scenario == 5 or case_no == 48:
        # A chain gives a long fewest-road distance and degree <= 2.
        roads = [
            {
                "road_no": index,
                "u": index,
                "v": index + 1,
                "minutes": 1,
                "cable": road_rng.randint(1, 100),
            }
            for index in range(len(locations) - 1)
        ]
    else:
        node_count = len(locations)
        minimum_edges = node_count - 1
        maximum_edges = min(
            3 * node_count,
            node_count * (node_count - 1) // 2,
        )

        if scenario == 1:
            edge_count = min(maximum_edges, max(minimum_edges, math.ceil(1.1 * node_count)))
        elif scenario == 4:
            edge_count = min(
                maximum_edges,
                max(minimum_edges, math.ceil(1.75 * node_count)),
            )
        else:
            edge_count = road_rng.randint(
                minimum_edges,
                min(maximum_edges, 2 * node_count),
            )

        roads = generate_roads(
            locations,
            road_rng,
            edge_count,
        )

    # Crates and capacity.
    crates = generate_crates(
        crate_rng,
        sizes["crates"],
        scenario,
    )

    capacity_rng = make_rng(group_seed, case_no, "capacity")
    capacity = calculate_capacity(crates, capacity_rng)

    # Closure waves.
    wave_count = wave_rng.randint(3, 5) if scenario in (1, 3, 5) else wave_rng.randint(2, 5)
    waves = generate_waves(
        roads,
        wave_rng,
        wave_count,
        scenario,
    )

    # Radio log, patterns and reports.
    repeated_block = "A" if case_no == 49 else None
    radio_log = generate_radio_log(
        radio_rng,
        sizes["radio_symbols"],
        repeated_block,
    )
    log_text = join_radio_log(radio_log)

    radio_patterns = generate_radio_patterns(
        radio_rng,
        log_text,
    )

    radio_reports = generate_radio_reports(
        radio_rng,
        sizes["report_length"],
    )

    # Windows, incidents, sites and tour.
    windows = generate_windows(
        window_rng,
        sizes["windows"],
        scenario,
    )

    incidents = generate_incidents(
        incident_rng,
        sizes["alarms"],
        scenario,
        tier,
    )

    sites = generate_sites(
        site_rng,
        sizes["sites"],
    )

    tour = generate_tour(site_rng, sites)
    tour_order = [x["site_no"] for x in tour]
    closed_tour_length = tour_length(sites, tour_order)

    # Pipeline and drum pricing.
    pipeline_dims = generate_pipeline_dimensions(
        pipeline_rng,
        sizes["pipeline_stages"],
    )

    drum_prices = generate_drum_prices(
        drum_rng,
        sizes["drum_length"],
    )

    # Sensors, safety and rations.
    sensor_edges, sensor_cover = generate_sensor_graph(
        sensor_rng,
        sizes["sensor_nodes"],
    )

    safety_rules, safety_planted = generate_safety(
        safety_rng,
        sizes["safety_vars"],
    )

    rations, rations_target = generate_rations(
        ration_rng,
        sizes["rations"],
    )

    # Three distinct targets, all shelter/hospital locations.
    target_candidates = [
        x["loc_id"]
        for x in locations
        if x["type"] in ("S", "H") and x["loc_id"] != 0
    ]

    if len(target_candidates) < 3:
        raise ValueError("At least three shelter/hospital targets are required")

    targets = target_candidates[:3]

    case_row = {
        "case_id": get_case_id(group_seed, case_no),
        "group_seed": group_seed,
        "case_no": case_no,
        "tier": tier,
        "scenario": scenario,
        "capacity": capacity,
        "target_0": targets[0],
        "target_1": targets[1],
        "target_2": targets[2],
        "edit_bound": radio_reports["edit_bound"],
        "tour_length": closed_tour_length,
        "sensor_nodes": sizes["sensor_nodes"],
        "sensor_k": len(sensor_cover),
        "safety_vars": sizes["safety_vars"],
        "rations_target": rations_target,
    }

    case_data = {
        "cases": case_row,
        "crates": crates,
        "locations": locations,
        "roads": roads,
        "waves": waves,
        "radio_log": radio_log,
        "radio_patterns": radio_patterns,
        "radio_reports": radio_reports,
        "windows": windows,
        "incidents": incidents,
        "sites": sites,
        "tour": tour,
        "pipeline_dims": pipeline_dims,
        "drum_prices": drum_prices,
        "sensor_edges": sensor_edges,
        "sensor_cover": sensor_cover,
        "safety_rules": safety_rules,
        "safety_planted": safety_planted,
        "rations": rations,
    }

    case_data = apply_scenario(case_data, scenario)

    if case_no >= 46:
        case_data = apply_trap(case_no, case_data)

    # Delta Flood's average degree is 2.2-3.2. Case 48 also has a planted
    # expensive shortcut; add unrelated edges away from its endpoints.
    if scenario == 1 and case_no == 48:
        existing = {tuple(sorted((r["u"], r["v"]))) for r in case_data["roads"]}
        target = math.ceil(1.1 * len(locations))
        candidates = [(u, v) for u in range(3, len(locations)) for v in range(u + 1, len(locations)) if (u, v) not in existing]
        road_rng.shuffle(candidates)
        for u, v in candidates[:max(0, target - len(existing))]:
            case_data["roads"].append({"road_no": len(case_data["roads"]), "u": u, "v": v, "minutes": road_rng.randint(10, 120), "cable": road_rng.randint(1, 100)})

    case_data = apply_global_challenges(case_no, case_data)

    # Scenario and trap modifications can change the radio log.
    # Recalculate all overlapping pattern counts from the final log.
    final_log = join_radio_log(case_data["radio_log"])

    for pattern in case_data["radio_patterns"]:
        pattern["count"] = count_overlapping(
            final_log,
            pattern["pattern"],
        )
        
    return case_data

