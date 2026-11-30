"""
The planner screen's comparisons (Planner screen spec, step 2). Python 3, stdlib only.

    from comparisons import compare
    result = compare(planner, "mode", scenario)

A scenario is one move in one situation:

    {"origin": port_id, "goal": port_id, "cargo": [{"class": "I", "short_tons": 500}, ...],
     "denial": [DenialArea], "wez": [DenialArea], "countries": [handover country names] | None}

A lens turns the scenario into the variants to compare: the columns of a grid
whose rows are the classes of supply. Every cell has the same shape, whatever
the lens, so the screen draws any lens the same way:

    {"available": bool, "why": text or None,     why it can't go, or why it goes the way it does
     "days": float or None,                      port to port, handling included
     "mode": "sea" | "air" | "air_sea" | "sea_air",
     "plan": "commercial" | "military" | "commercial_military" | ...,
     "legs": ["mode|carrier|from|to", ...],      keys into the result's "legs"
     "handover": {...} or None, "transfer": {...} or None,
     "sorties": {"commercial": n, "military": n},
     "flags": [{"level", "code", "name", "text"}],
     "closure": float or None,                   when the last ton arrives, with the lift on hand (lift.py)
     "lift": {...}, "limit": {...} or None}      what carries it, and what sets the closure (fields, see lift.py)

"days" is the first arrival. A column is one way of moving all the cargo, so
classes in it share ships, aircraft, ports and airfields (see lift.py).

A lens compares; it never ranks or picks. The screen marks which cells make the
arrive-by date. Plan is one column with every single change tested. The
side-by-side lenses (Sea vs air, Nearby ports) run the same plan once per
column with one thing changed, so every column is a whole plan and they all
read the same way (_column). To add one, write lens(planner, scenario)
returning _side_by_side(...) and add it to LENSES.
"""
import copy
import math

from cargo_movement import FLAG_NAMES, nm_inside
from falcon_data import STORE
from lift import Lift
from sea_routing import densify, great_circle_nm

LIFT = Lift.load()

POD_RADIUS_NM = 300          # alternate ports of debarkation: within this distance of the destination ...
POD_ALTERNATES = 3           # ... the nearest few Medium or Large harbors
POD_SIZES = ("Medium", "Large")


def leg_key(leg):
    return "%s|%s|%s|%s" % (leg["mode"], leg["carrier"], leg["from"], leg["to"])


def _flags(flags):
    return [dict(f, name=FLAG_NAMES.get(f["code"], f["code"])) for f in flags]


def _ways(P, s, goal):
    """Each class's way by sea and way by air from the scenario's origin to goal:
    ([(item, sea_cell, air_cell)], legs). Both use the planner's own rules. The sea
    way is planned with every class economic: the planner flies an urgent class, and
    that flight is the class's air way, not its sea way."""
    g, den, wez, countries = P.g, s["denial"], s["wez"], s["countries"]
    by_sea = [{k: v for k, v in item.items() if k != "priority"} for item in s["cargo"]]
    out = P.plan(s["origin"], goal, by_sea, den, wez, countries, "economic")
    dc = g.links_in_areas(den) if den else frozenset()
    closed = {"military": dc, "commercial": dc | (g.links_in_areas(wez) if wez else frozenset())}
    legs, full = {}, {leg_key(x): x for x in out["legs"]}
    payload = {k: v["payload_st"] for k, v in P.air_rules["aircraft"].items() if not k.startswith("_")}

    def keep(ls):
        for x in ls:
            legs[leg_key(x)] = x
        return [leg_key(x) for x in ls]

    direct, cache, rows = {}, {}, []
    for item, c in zip(s["cargo"], out["classes"]):
        blocked = c["plan"] == "blocked"
        sea = {"available": not blocked, "why": out["blocked"] if blocked else None, "days": None if blocked else c["days"],
               "mode": "sea", "plan": c["plan"], "legs": keep([full[leg_key(x)] for x in c["legs"]]),
               "handover": c["handover"], "transfer": None, "sorties": {}, "flags": _flags(c["flags"]), "alt": None}
        opt, reason = P.air_way(out, c["class"], den, wez, countries, closed, direct, cache)
        if opt is None:
            air = {"available": False, "why": reason[0].upper() + reason[1:] + ".", "days": None, "mode": "air",
                   "plan": None, "legs": [], "handover": None, "transfer": None, "sorties": {}, "flags": [], "alt": None}
        else:
            tons = item.get("short_tons") or 0
            sorties = {}
            for x in opt["legs"]:
                if x["mode"] == "air" and tons:
                    sorties[x["carrier"]] = math.ceil(tons / payload[x["carrier"]])
            why = None
            if opt["mode"] != "air":
                why = "No flight the whole way: %s." % opt["why"]
            elif P.air_rules["classes"][c["class"]] == "military":
                why = "Military aircraft only."
            air = {"available": True, "why": why, "days": opt["days"], "mode": opt["mode"], "plan": opt["plan"],
                   "legs": keep(opt["legs"]), "handover": opt.get("handover"), "transfer": opt.get("transfer"),
                   "sorties": sorties, "flags": [], "alt": None}
        rows.append((item, sea, air))
    return rows, legs


def _row(P, item, cells):
    cid = item["class"]
    return {"class": cid, "name": P.classes[cid]["name"], "short_tons": item.get("short_tons"), "cells": cells}


def _closed(P, s):
    g = P.g
    dc = g.links_in_areas(s["denial"]) if s["denial"] else frozenset()
    return {"military": dc, "commercial": dc | (g.links_in_areas(s["wez"]) if s["wez"] else frozenset())}


def _run_plan(P, s, rows, legs, closed, modes, lift, rates, fallback=True):
    """Each class on its mode in modes, all sharing lift, ports and airfields:
    ([(class_id, short_tons, cell)], {"usage", "figures"}). Each cell adds "chosen"
    (the mode asked for), "fallback" (why it went the other way, when the mode asked
    for can't be used and fallback is on) and "switch" (the other mode, when it's
    available)."""
    picked = []
    for item, sea, air in rows:
        want = modes.get(item["class"], "sea")
        c, other = (air, sea) if want == "air" else (sea, air)
        why = None
        if fallback and not c["available"] and other["available"]:
            why = "%s, so it goes by %s." % ((c["why"] or "No way by " + want).rstrip("."),
                                             "sea" if other["mode"] == "sea" else "air")
            c, other = other, c
        c = dict(copy.deepcopy(c), chosen=want, fallback=why, switch=other["mode"] if other["available"] else None)
        picked.append((item["class"], item.get("short_tons"), c))
    used = LIFT.close(P, {"plan": picked}, legs, lift, closed, rates)["plan"]
    return picked, used


def plan_cells(P, s, modes=None):
    """One whole plan for scenario s, each class on its mode in modes (default: its
    normal mode), sharing the lift on hand: ([(class_id, short_tons, cell)], {"usage", "figures"})."""
    rows, legs = _ways(P, s, s["goal"])
    return _run_plan(P, s, rows, legs, _closed(P, s), dict(LIFT.normal_mode, **(modes or {})), s.get("lift"),
                     dict(s.get("port_rates") or {}))


def _last(picked):
    """The day the last ton is in, or None if some class can't get there with the lift on hand."""
    days = [c["closure"] for _, _, c in picked]
    return None if any(d is None for d in days) else max(days, default=0.0)


def _column(cid, label, sub, picked, used, **extra):
    """One column of a side-by-side lens: a whole plan's answer, as fields.
      "last"      the day the last ton is in (None: some class can't get there);
      "held_by"   the class that sets it (or the first that can't get there);
      "limit"     what holds that class (lift.py); "why" when it has no way at all;
      "tons"      {"sea", "air"} short tons each way ("air" includes air then sea);
      "ships"     ships that sail (each type: the fewer of its loads and ships on hand);
      "sorties"   {aircraft type: sorties};
      "usage", "figures" as lift.close gives them."""
    last = _last(picked)
    if last is None:
        held = next((x for x in picked if x[2]["closure"] is None), None)
    else:
        held = max(picked, key=lambda x: x[2]["closure"], default=None)
    hc = held[2] if held else None
    tons = {"sea": 0, "air": 0}
    for _, t, c in picked:
        if c["available"]:
            tons["sea" if c["mode"] == "sea" else "air"] += t or 0
    usage = used["usage"]
    return dict({"id": cid, "label": label, "sub": sub, "last": last,
                 "held_by": held[0] if held else None, "limit": hc["limit"] if hc else None,
                 "why": hc["why"] if hc and not hc["available"] else None, "tons": tons,
                 "ships": sum(min(u["count"], u["loads"]) for u in usage if u["kind"] == "ships"),
                 "sorties": {u["type"]: u["sorties"] for u in usage if u["kind"] == "aircraft" and u["sorties"]},
                 "usage": usage, "figures": used["figures"]}, **extra)


def _figures(ids):
    figures = STORE.figures()
    return [figures[f] for f in sorted(ids) if f in figures]


def _side_by_side(P, rows, columns, picks, legs):
    """The result of a side-by-side lens: columns (each a _column), rows by class
    with each column's cell, legs, and every figure any column rests on."""
    cells = {}
    for col, picked in zip(columns, picks):
        for k, _, c in picked:
            cells.setdefault(k, {})[col["id"]] = c
    return {"columns": columns, "rows": [_row(P, item, cells[item["class"]]) for item, _, _ in rows], "legs": legs,
            "figures": _figures({f for col in columns for f in col["figures"]})}


def by_plan(P, s):
    """The baseline movement plan: each class on its normal mode (lift_rules.json), or
    the mode a what-if sets in s["modes"]; all classes share ships, aircraft, ports and
    airfields. One column, "plan"; each cell as _run_plan makes it.

    Besides the grid it returns:
      "last"     the day the last ton of the whole plan is in (None if some class
                 can't get there with the lift on hand);
      "changes"  the same plan re-run with one change each, every one tested, so
                 the screen shows what would move the answer without choosing:
                 {"id", "kind": "mode", "class", "to", "lift", "last"}       a class on its other mode
                 {"id", "kind": "lift", "type", "name", "add": 1, "last"}    one more of a lift type, at the origin
                 {"id", "kind": "port_rate", "port_id", "place", "work",     a port at the next harbor size's rate
                  "from", "to", "size", "last"}
                 sorted soonest first;
      "usage"    each port's work and each pool of ships or aircraft (lift.py);
      "figures"  the figures the answer rests on, each with its value, unit and
                 source (falcon_data.py)."""
    rows, legs = _ways(P, s, s["goal"])
    closed = _closed(P, s)
    modes = dict(LIFT.normal_mode, **(s.get("modes") or {}))
    rates = dict(s.get("port_rates") or {})

    def run(modes, lift, rates=rates):
        return _run_plan(P, s, rows, legs, closed, modes, lift, rates)[0]

    plan, used = _run_plan(P, s, rows, legs, closed, modes, s.get("lift"), rates)
    usage, figure_ids = used["usage"], used["figures"]
    changes = []
    for cid, _, c in plan:
        if c["switch"]:
            flipped = run(dict(modes, **{cid: "sea" if c["mode"] != "sea" else "air"}), s.get("lift"))
            alt = next(x for x in flipped if x[0] == cid)[2]
            changes.append({"id": "mode:" + cid, "kind": "mode", "class": cid, "to": alt["mode"], "lift": alt["lift"],
                            "last": _last(flipped)})
    for t in sorted({c["lift"]["type"] for _, _, c in plan if c.get("lift")}):
        groups = LIFT.groups(s.get("lift"))
        groups[t] = groups[t] + [{"count": 1, "at": None, "ready": 0.0}]
        name = (LIFT.ships.get(t) or LIFT.aircraft[t])["name"]
        changes.append({"id": "lift:" + t, "kind": "lift", "type": t, "name": name, "add": 1,
                        "last": _last(run(modes, groups))})
    for u in usage:
        up = LIFT.next_rate(u["rate_st_per_day"]) if u["kind"] == "port" else None
        if up and not any(x.get("port_id") == u["port_id"] for x in changes):
            changes.append({"id": "port_rate:" + u["port_id"], "kind": "port_rate", "port_id": u["port_id"],
                            "place": u["place"], "work": u["work"], "from": u["rate_st_per_day"], "to": up[1],
                            "size": up[0], "last": _last(run(modes, s.get("lift"), dict(rates, **{u["port_id"]: up[1]})))})
    changes.sort(key=lambda x: (x["last"] is None, x["last"] or 0, x["id"]))
    by_class = {cid: c for cid, _, c in plan}
    return {"columns": [{"id": "plan", "label": "Plan", "sub": "each class on its normal mode"}],
            "rows": [_row(P, item, {"plan": by_class[item["class"]]}) for item, _, _ in rows], "legs": legs,
            "modes": modes, "port_rates": rates, "last": _last(plan), "changes": changes, "usage": usage,
            "figures": _figures(figure_ids)}


def by_mode(P, s):
    """The plan against everything by sea and everything that can fly by air. Each
    column is a whole plan (_run_plan): the same lift, ports and airfields, shared
    by every class in it. A class that can't go the column's way goes the other
    (its cell's "fallback" says why), as in the plan."""
    rows, legs = _ways(P, s, s["goal"])
    closed = _closed(P, s)
    rates = dict(s.get("port_rates") or {})
    ids = [item["class"] for item, _, _ in rows]
    plan = dict(LIFT.normal_mode, **(s.get("modes") or {}))
    sets = [("plan", "Plan", "this what-if's modes" if s.get("modes") else "normal modes", plan),
            ("sea", "All by sea", "every class", {c: "sea" for c in ids}),
            ("air", "All by air", "every class that can fly", {c: "air" for c in ids})]
    columns, picks = [], []
    for cid, label, sub, modes in sets:
        picked, used = _run_plan(P, s, rows, legs, closed, modes, s.get("lift"), rates)
        columns.append(_column(cid, label, sub, picked, used, modes=modes))
        picks.append(picked)
    return _side_by_side(P, rows, columns, picks, legs)


def alternate_ports(P, s, radius_nm=POD_RADIUS_NM, n=POD_ALTERNATES):
    """The nearest Medium or Large harbors within radius_nm of the destination,
    outside the areas of denial: [(port_id, nm from the destination)]."""
    g, goal = P.g, s["goal"]
    here = g.coords[goal]
    near = []
    for p, port in g.ports.items():
        if p in (goal, s["origin"]) or port["harbor_size"] not in POD_SIZES:
            continue
        d = great_circle_nm(here, g.coords[p])
        if d <= radius_nm and not g.port_in_areas(p, s["denial"]):
            near.append((d, p))
    return [(p, d) for d, p in sorted(near)[:n]]


def _road(P, s, port, goal, carrier):
    """Going on by land from port to goal: (leg, None), or (None, reason) when it can't:
    "no_land" (not on the same landmass, land.py) or "denied" (the straight line
    between them enters an area of denial)."""
    g = P.g
    a, b = g.coords[port], g.coords[goal]
    if not STORE.land().connected(a, b):
        return None, "no_land"
    if s["denial"]:
        pts = densify([a, b], 2.0)
        if any(area.crosses(p, q) for area in s["denial"] for p, q in zip(pts, pts[1:])):
            return None, "denied"
    nm = great_circle_nm(a, b) * LIFT.road["detour_factor"]
    hours = nm / P.air_rules["handling"]["road_kt"]
    return {"mode": "road", "carrier": carrier, "carrier_label": P.rules["carriers"][carrier]["label"],
            "from": port, "to": goal, "from_name": g.ports[port]["name"], "to_name": g.ports[goal]["name"],
            "length_nm": round(nm, 1), "hours": round(hours, 1), "days": round(hours / 24, 2), "passages": [],
            "stops": [], "wez_nm": round(nm_inside([a, b], s["wez"]), 1), "line": [list(a), list(b)]}, None


def by_port(P, s):
    """The plan landing at the destination against the same plan landing its sea
    cargo at a nearby port instead and trucking it on (lift.py, "on by land").
    Air cargo still flies to the destination. Each column is a whole plan, so the
    last ton is always at the destination. A column whose port isn't joined to the
    destination by land (or only through an area of denial) has "onward"
    {"reachable": False, "reason"}, and its sea classes can't get there."""
    g, goal = P.g, s["goal"]
    rows, legs = _ways(P, s, goal)
    closed = _closed(P, s)
    modes = dict(LIFT.normal_mode, **(s.get("modes") or {}))
    rates = dict(s.get("port_rates") or {})

    def port(pid):
        rate, fid = LIFT.rate(g.ports[pid], pid, rates)
        return {"id": pid, "harbor_size": g.ports[pid]["harbor_size"] or "", "rate_st_per_day": rate, "figure": fid}

    picked, used = _run_plan(P, s, rows, legs, closed, modes, s.get("lift"), rates)
    columns = [_column(goal, g.ports[goal]["name"], "the destination", picked, used, port=port(goal), distance_nm=0,
                       onward=None)]
    picks = [picked]
    for p, d in alternate_ports(P, s):
        there, more = _ways(P, s, p)
        legs.update(more)
        onward, mixed = None, []
        for (item, sea, _), (_, _, air) in zip(there, rows):
            if sea["available"]:
                leg, reason = _road(P, s, p, goal, legs[sea["legs"][-1]]["carrier"])
                if leg:
                    legs[leg_key(leg)] = leg
                    onward = {"reachable": True, "nm": leg["length_nm"], "hours": leg["hours"]}
                    sea = dict(sea, legs=sea["legs"] + [leg_key(leg)], days=round(sea["days"] + leg["days"], 2),
                               onward={"from": p, "to": goal, "nm": leg["length_nm"], "hours": leg["hours"]})
                else:
                    onward = {"reachable": False, "reason": reason}
                    sea = dict(sea, available=False, days=None,
                               why="No way on by land from %s to %s." % (g.ports[p]["name"], g.ports[goal]["name"]))
            mixed.append((item, sea, air))
        reach = onward is None or onward["reachable"]
        picked, used = _run_plan(P, s, mixed, legs, closed, modes, s.get("lift"), rates, fallback=reach)
        if onward and onward["reachable"]:
            road = next((u for u in used["usage"] if u["kind"] == "road"), None)
            if road:
                onward.update(rate_st_per_day=road["rate_st_per_day"], demand_st=road["demand_st"])
        columns.append(_column(p, g.ports[p]["name"], "%s nm away" % format(round(d), ","), picked, used,
                               port=port(p), distance_nm=round(d), onward=onward))
        picks.append(picked)
    return _side_by_side(P, rows, columns, picks, legs)


LENSES = {
    "plan": {"label": "Plan", "short": "Plan", "run": by_plan,
             "note": "Each class on its normal mode, all sharing ships, aircraft, ports and airfields. Every single "
                     "change is tested and listed; none is chosen for you."},
    "mode": {"label": "Mode", "short": "Sea vs air", "run": by_mode,
             "note": "The plan against everything by sea, and everything that can fly by air. Same lift, same "
                     "ports. Nothing is chosen."},
    "pod": {"label": "Port of debarkation", "short": "Nearby ports", "run": by_port,
            "note": "The plan landing its sea cargo at the destination against the nearest %d Medium or Large "
                    "harbors within %d nm, trucked on from there. Nothing is chosen." % (POD_ALTERNATES, POD_RADIUS_NM)},
}


def compare(P, lens, s):
    if lens not in LENSES:
        raise ValueError("Unknown comparison %r; use one of %s." % (lens, ", ".join(LENSES)))
    return dict(LENSES[lens]["run"](P, s), lens=lens)
