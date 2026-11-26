"""
Which landmass a place is on, so the planner knows whether cargo can go on
by land between two places at all. Python 3, stdlib only.

    from falcon_data import STORE
    land = STORE.land()
    land.connected((120.97, 14.59), (120.27, 14.81))   # (lon, lat): Manila, Subic Bay -> True

The outline is Natural Earth's 1:50m land (web/land-50m.json, the map's own
outline). Each polygon of it is one landmass: an island, or a continent with
the islands joined to it at this scale. Two places are connected when they are
on the same one. A port sits on the water's edge, often just off the outline,
so a place up to snap_nm off the coast counts as on the nearest landmass.
Lakes are ignored (a place in one is on the land around it).

This answers "is there land between them", not "is there a road": a coarse
test, enough to rule out driving across a sea. Road distance and speed are
planning factors (lift_rules.json "road").
"""
import json
import math

NM_PER_DEG = 60.0


def _decode(topo):
    """TopoJSON arcs, quantized and delta-encoded, as lists of (lon, lat)."""
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    return arcs


def _ring(arcs, idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a[1:] if pts else a)
    return pts


class Land:
    def __init__(self, topo, snap_nm):
        arcs = _decode(topo)
        self.snap_nm = snap_nm
        self.rings = []                      # one outer ring per landmass
        for geom in topo["objects"]["land"]["geometries"]:
            polys = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]]
            for poly in polys:
                ring = _ring(arcs, poly[0])
                xs, ys = [p[0] for p in ring], [p[1] for p in ring]
                self.rings.append((ring, (min(xs), min(ys), max(xs), max(ys))))
        self._cache = {}

    @classmethod
    def load(cls, path, snap_nm):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f), snap_nm)

    @staticmethod
    def _inside(ring, x, y):
        inside = False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
        return inside

    @staticmethod
    def _off(ring, x, y):
        """Nearest distance in nm from (x, y) to the ring's edge (flat earth: fine over a few nm)."""
        k = math.cos(math.radians(y))
        best = math.inf
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            ax, ay, bx, by = (x1 - x) * k, y1 - y, (x2 - x) * k, y2 - y
            dx, dy = bx - ax, by - ay
            t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(ax + t * dx, ay + t * dy))
        return best * NM_PER_DEG

    def mass(self, lonlat):
        """The index of the landmass a place is on, or None when it's further than snap_nm off any."""
        key = (round(lonlat[0], 4), round(lonlat[1], 4))
        if key not in self._cache:
            x, y = key
            pad = self.snap_nm / NM_PER_DEG
            padx = pad / max(0.05, math.cos(math.radians(y)))
            near, hit = [], None
            for i, (ring, (x0, y0, x1, y1)) in enumerate(self.rings):
                if x0 - padx <= x <= x1 + padx and y0 - pad <= y <= y1 + pad:
                    if x0 <= x <= x1 and y0 <= y <= y1 and self._inside(ring, x, y):
                        hit = i
                        break
                    near.append(i)
            if hit is None:
                off = [(self._off(self.rings[i][0], x, y), i) for i in near]
                d, i = min(off, default=(math.inf, None))
                hit = i if d <= self.snap_nm else None
            self._cache[key] = hit
        return self._cache[key]

    def connected(self, a, b):
        """True when a and b, (lon, lat), are on the same landmass."""
        m = self.mass(a)
        return m is not None and m == self.mass(b)
