"""
Prepositioned stock postures (cargo/stock_sites.json). Python 3, stdlib only.

    from stock import STOCK, compare_postures
    result = compare_postures(planner, need, ["concentrated", "spread_ashore"], denial, wez)

A posture is where the stock for a need is held: a share at each stock site, every
class in the same shares. A need is a destination port and short tons by class
(the screen's What's moving, or one named in the file). A site inside an area of
denial is cut off, and its share with it. For each posture and class,
every site holding the class is planned to the destination as its own move
(comparisons.plan_cells: the class's normal mode, the lift on hand, port and
airfield rates), and the need is drawn by one stated rule: the site whose cargo
starts arriving first gives what it holds, then the next. Tons from a site arrive
evenly from its first arrival to its closure (when its last ton is in).

The answer is the share of the need in by each check day, the day the need is
complete (None if the stock can't cover it), and each site's draw. It compares
postures; it doesn't choose one.

The sites a posture draws on share one fleet: each type of aircraft is split
over them in proportion to the tons each sends. Not modelled yet: ships aren't
split (each site's move has the ships on hand), and classes are planned one at a
time, each with the whole fleet, as in the comparisons.
"""
from comparisons import LIFT, plan_cells
from falcon_data import STORE, _public

CHECK_DAYS = (3, 7, 14)


def _split(total, weights):
    """total whole aircraft split in proportion to weights, largest remainder first, at least one each
    while there are enough to go round."""
    n = len(weights)
    if not n:
        return []
    if total >= n:
        out = [1] * n
        rest = total - n
    else:
        out, rest = [0] * n, total
    w = sum(weights) or 1
    exact = [rest * x / w for x in weights]
    base = [int(e) for e in exact]
    out = [o + b for o, b in zip(out, base)]
    order = sorted(range(n), key=lambda i: exact[i] - base[i], reverse=True)
    for i in order[:rest - sum(base)]:
        out[i] += 1
    return out


class Stock:
    def __init__(self, data):
        self.sites = _public(data["sites"])
        self.postures = _public(data.get("postures", {}))
        self.needs = _public(data.get("needs", {}))

    @classmethod
    def load(cls):
        return cls(STORE.rules("stock"))


STOCK = Stock.load()


def _in_by(draw, day):
    """Short tons of a draw in by day: none before its first arrival, all by its closure, evenly between."""
    first, last, tons = draw["first"], draw["closure"], draw["tons"]
    if first is None or last is None or day < first:
        return 0.0
    if day >= last or last <= first:
        return float(tons)
    return tons * (day - first) / (last - first)


def _arrival(P, port, goal, cls, tons, denial, wez, lift, cache):
    """(first arrival, closure, cell) for tons of cls from port to goal, or Nones if it can't get there."""
    key = (port, goal, cls, tons, tuple(sorted((lift or {}).items())))
    if key not in cache:
        if port == goal:
            cache[key] = (0.0, 0.0, {"mode": "here", "available": True, "why": None, "limit": None})
        else:
            s = {"origin": port, "goal": goal, "cargo": [{"class": cls, "short_tons": tons}], "denial": list(denial),
                 "wez": list(wez), "countries": None, "lift": lift, "modes": None, "port_rates": None}
            c = plan_cells(P, s)[0][0][2]
            ok = c["available"] and c["closure"] is not None
            cache[key] = (c["days"] if ok else None, c["closure"] if ok else None, c)
    return cache[key]


def cut_off(P, stock, sid, denial):
    """Is the site inside an area of denial?"""
    return any(a.contains(P.g.coords[stock.sites[sid]["port"]]) for a in denial)


def _class_draw(P, stock, posture, cls, need_st, goal, denial, wez, lift, cache):
    held = [(sid, share * need_st) for sid, share in sorted(_public(posture["share"]).items()) if share > 0]
    options, cannot = [], []
    for sid, tons in held:
        site = stock.sites[sid]
        if cut_off(P, stock, sid, denial):
            cannot.append({"site": sid, "short": site["short"], "why": "Inside an area of denial: cut off."})
            continue
        first, last, c = _arrival(P, site["port"], goal, cls, min(tons, need_st), denial, wez, lift, cache)
        if first is None:
            cannot.append({"site": sid, "short": site["short"], "why": c.get("why") or "No way there with the lift on hand."})
        else:
            options.append((first, last, sid, tons))
    options.sort()
    takes, left = [], need_st
    for _, _, sid, tons in options:
        if left <= 0:
            break
        takes.append((sid, min(tons, left)))
        left -= takes[-1][1]
    # The sites share one fleet: each type of aircraft is split over the sites in proportion to the tons each
    # sends (at least one each, while there are enough). Ships aren't split yet (see the module note).
    planes = {t: n for t, n in LIFT.counts(lift).items() if t in LIFT.aircraft}
    split = {t: _split(n, [tons for _, tons in takes]) for t, n in planes.items()}
    draws = []
    for i, (sid, take) in enumerate(takes):
        site = stock.sites[sid]
        mine = dict(lift or {}, **{t: split[t][i] for t in planes})
        first, last, c = _arrival(P, site["port"], goal, cls, take, denial, wez, mine, cache)
        draws.append({"site": sid, "name": site["name"], "short": site["short"], "port": site["port"], "tons": take,
                      "first": first, "closure": last, "mode": c["mode"], "aircraft": {t: split[t][i] for t in planes},
                      "limit": c.get("limit")})
        if first is None:
            draws[-1]["tons"], left = 0, left + take
            cannot.append({"site": sid, "short": site["short"], "why": c.get("why") or "No way there with its share of the lift."})
    unmet = max(left, 0)
    share = {d: round(sum(_in_by(x, d) for x in draws) / need_st, 3) for d in CHECK_DAYS}
    complete = None if unmet or not draws else max(x["closure"] for x in draws)
    return {"class": cls, "need_st": need_st, "draws": draws, "unmet_st": unmet, "cannot": cannot,
            "share": share, "complete": complete}


def compare_postures(P, need, posture_ids, denial=(), wez=(), lift=None, stock=None):
    """The need met from each posture, side by side, with the same areas and lift. need is
    a need id from the file, or {"name", "goal", "cargo": {class: short tons}}."""
    stock = stock or STOCK
    need_id = need if isinstance(need, str) else None
    need = stock.needs[need] if need_id else need
    cargo = {c: t for c, t in _public(need["cargo"]).items() if t}
    total = sum(cargo.values())
    cache, out = {}, []
    for pid in posture_ids:
        posture = stock.postures[pid]
        classes = [_class_draw(P, stock, posture, c, t, need["goal"], denial, wez, lift, cache)
                   for c, t in sorted(cargo.items())]
        share = {d: round(sum(x["share"][d] * x["need_st"] for x in classes) / total, 3) for d in CHECK_DAYS}
        done = [x["complete"] for x in classes]
        lost = sorted(sid for sid in _public(posture["share"]) if cut_off(P, stock, sid, denial))
        out.append({"id": pid, "name": posture["name"], "short": posture["short"], "classes": classes,
                    "share": share, "complete": None if None in done else max(done),
                    "held": {sid: v for sid, v in _public(posture["share"]).items()},
                    "cut_off": [{"site": sid, "short": stock.sites[sid]["short"],
                                 "share": _public(posture["share"]).get(sid, 0)} for sid in lost]})
    return {"need": {"id": need_id, "name": need.get("name"), "goal": need["goal"], "cargo": cargo, "short_tons": total},
            "check_days": list(CHECK_DAYS), "postures": out}
