# FALCON Sea Network

Sea routes between any two of 3,806 ports, along real shipping lanes, with K
alternative routes. Draw areas of denial (circles or polygons) and the routes
find their way around them. It contains a worldwide port and shipping-lane
data model for Neo4j, plus a small map to show it working.

![Busan to Subic Bay with two denial areas: the original route (dashed) is blocked, and the new routes go around](docs/area-denial.jpg)

## Run it

Needs Python 3.8 or later and nothing else (standard library only).

```bash
python server.py
```

Then open http://localhost:8100.

1. Type or pick an origin port and a destination port, choose K (1 to 5) and a
   method, and select **Find routes**.
2. Under **Areas of denial**, choose **Circle** (press and drag) or **Polygon**
   (click the corners, then double-click or press Enter). Routes recompute as
   soon as an area is finished.
3. Draw as many areas as you like; remove one with its ×, or **Clear all**.

The mouse wheel zooms and dragging pans. Routes take milliseconds.

## Areas of denial

Every link whose real path enters an area is closed, and the search runs on
what is left. Routes bend around the area rather than losing whole port-to-port
lanes, because the closure applies to stretches of water, not to lanes between
ports.

- **A circle** is a true circle on the globe. Its radius is in nautical miles,
  measured along the earth's surface.
- **A polygon's sides** are straight in latitude and longitude, which is exactly
  how they look on this map.
- **Every stretch of a lane is tested,** at most 10 nm apart, plus an exact check
  on each straight piece, so even a 3 nm circle catches a lane passing through it.
- **A port inside an area is closed.** If the origin or destination is inside,
  the result says so.
- **The map shows the original route dashed in grey,** next to the new routes,
  with the extra distance. Extra days use a nominal 18 knots, for a rough sense
  only.

| Busan to Subic Bay | Best route | Via |
|---|---|---|
| No areas | 1,450 nm | Korea Strait, Taiwan Strait |
| Polygon over the Taiwan Strait | 1,453 nm | Korea Strait, Luzon Strait |
| That polygon, plus a 239 nm circle over the Luzon Strait | 1,969 nm | Korea Strait, San Bernardino Strait |
| 239 nm circle over the Luzon Strait only | 1,450 nm (unchanged) | The original route never goes near Luzon |

## How routing works

The data does not store port-to-port lanes. It stores the **shipping-lane
network itself**: 4,525 sea junctions joined by 9,686 lane segments, built from
Eurostat's MARNET maritime network. Each port is linked to the lane beside it.
A route is the shortest path through that network, so any port can reach any
other, and every route follows real water around land and through real straits.

Ports are only a route's start and end, never a stop in between.

### Two ways to get K routes

| Method | What you get | When to use it |
|---|---|---|
| **Yen's K shortest** | The exact 1st, 2nd, ... Kth shortest routes | When you need the true ranking |
| **Distinct corridors** | The shortest route through each separate stretch of water | When you need alternatives a planner would recognise |

On a mesh of shipping lanes, Yen's algorithm finds thousands of nearly identical
routes, the same track nudged a few miles around one junction. Busan to Subic Bay
with K=3 gives 1,449.6, 1,450.0 and 1,450.9 nm, all through the Taiwan Strait,
drawn on top of each other.

Distinct corridors uses the via-point method. It works out the shortest distance
from the origin to every point in the network, and from every point to the
destination. With those two, the best route through any point X is known at once.
Points are taken cheapest first, and a route is kept only if X lies at least 10%
of the route's length (50 nm minimum) from every route already kept. Routes that
detour out and back are rejected. Each kept route is the shortest route through
its own waters.

| Busan to Subic Bay | Yen's K shortest | Distinct corridors |
|---|---|---|
| #1 | 1,450 nm, Taiwan Strait | 1,450 nm, Taiwan Strait |
| #2 | 1,450 nm, Taiwan Strait | 1,453 nm, Luzon Strait, east of Taiwan |
| #3 | 1,451 nm, Taiwan Strait | 1,587 nm, Luzon Strait, across the East China Sea |
| #4 | 1,451 nm, Taiwan Strait | 1,643 nm, Luzon Strait, east of the Ryukyu Islands |

![Busan to Subic Bay, four distinct corridors](docs/distinct-corridors.jpg)

Both methods respect areas of denial.

## Scenario tests

`scenarios/` holds test scenarios, one JSON file each: an origin, a
destination, any areas of denial, and what the answer should be. One command
runs them all and writes a report with two map snapshots per scenario, the whole
route and a close-up of the areas of denial (or the destination).

```bash
python run_scenarios.py
```

| Scenario | Move | What it shows |
|---|---|---|
| S01 | San Diego to Subic Bay | Basic logic: across the Pacific and into the Philippines through the San Bernardino Strait, 6,733 nm |
| S02 | The same, with a 150 nm area of denial over the San Bernardino Strait | The route moves to the Luzon Strait, 6,768 nm (+35 nm) |
| S03 | Yokosuka to Singapore, with the Luzon Strait denied | The route moves from east of Taiwan to the Taiwan Strait, 2,977 nm (+26 nm) |
| S04 | Guam to Manila, with the Luzon and San Bernardino Straits both denied | The route goes south, in through the Surigao Strait and up through the Mindoro Strait, 1,864 nm (+165 nm) |
| S05 | Honolulu to Kao-Hsiung, with an area of denial around all of Taiwan | No route is possible, because the destination is inside the area, and the report says so |
| S06 | Colombo to Yokosuka, with the Strait of Malacca denied | The route moves south of Sumatra and through the Sunda Strait, 5,183 nm (+588 nm) |
| S07 | Diego Garcia to Yokosuka, with the Malacca, Sunda and Lombok Straits all denied | The route goes past Western Australia and Timor and up through the Molucca Sea, 6,567 nm (+1,208 nm) |
| S08 | Singapore to Manila, with the central South China Sea denied | The route goes around Borneo and through the Makassar Strait, 2,150 nm (+808 nm) |
| S09 | Sasebo to Guam, with the Ryukyu Islands and the waters south of Kyushu denied | The route goes north around Kyushu and down its east coast, 1,659 nm (+115 nm) |
| S10 | Manila to Puerto Princesa, with the Mindoro Strait denied | The route goes east of Mindoro and across the Sulu Sea, 672 nm (+265 nm) |

Each run writes a new report to `reports/<date>_<time>/`, for example
`reports/2026-10-29_151023/`, and the report shows the same time with its
time zone. Reports are kept in the repository, so every run has a record:

- `report.html` is one file with the maps inside, ready to send as it is.
- `results.json` holds the same results for other tools.
- `snapshots/` holds each map as SVG, plus PNG when Edge or Chrome is installed.

Each report compares the best route with the previous run's, so a change
in the data or the routing shows up. The command exits with 1 if any check
fails, so it can run in CI. To add a scenario, copy a file in `scenarios/`;
[scenarios/README.md](scenarios/README.md) lists every field and expectation.

## Cargo: LOGCAP commercial contractors and the military

The same moves can carry cargo, one class of supply at a time (I to IX).
Every leg is carried by a **LOGCAP commercial contractor** or by the
**military**. Commercial contractors do not operate inside a **weapons
engagement zone (WEZ)**: they carry each class to the nearest port outside it
that can take that class, and the military carries it on. An area of denial
still closes the water to everyone.

```bash
python run_cargo_scenarios.py
```

runs the ten cargo scenarios in `cargo_scenarios/`, one built on each route
scenario, and writes a report to `reports/cargo/<date>_<time>/`: who carries
each class, where it changes hands, how far the military carries it and how
much of that is inside the WEZ, and the bottlenecks each class runs into. A
`movements.csv` alongside has one row per scenario and class for planners.

On the web map, choose **Cargo**, pick a scenario or your own ports, and draw
areas as **Area of denial** or **WEZ**.

**Economic or urgent.** Each class has a priority (on the map, **Economic
(cheapest)** or **Urgent (fastest)**; `priority` in a scenario, for all the
cargo or one item). Economic cargo goes by sea. Urgent cargo takes the soonest
way it may: sea, air (commercial freighters to the nearest airfield outside
the WEZ, then military airlift in, with refuelling stops where a flight is too
long or would cross a closed area), or **air, then sea** when no flight
reaches the destination: it flies to the airfield nearest a port close to the
destination and goes on by sea from there. The results show door-to-door days
for sea and for air, and the sorties it takes. There is no cost model yet, so
"cheapest" means by sea, and the sortie count is the cost of flying. Aircraft
figures and their sources are in `cargo/air_rules.json`.

| Scenario | Move | What it shows |
|---|---|---|
| C01 | San Diego to Subic Bay, no WEZ | Control case: commercial carries every class the whole way |
| C02 | San Diego to Subic Bay, Subic Bay inside a WEZ | Handover on Mindanao for eight classes; ammunition hands over in Australia |
| C03 | Yokosuka to Singapore, WEZ over the Taiwan Strait | No handover, but commercial carriers sail 315 nm further |
| C04 | Guam to Manila, Manila inside a WEZ | Handover on Mindanao; the military carries ammunition the whole way from Guam |
| C05 | Honolulu to Kao-Hsiung, Taiwan a WEZ instead of S05's area of denial | S05 was blocked; now commercial hands over at Mokpo and the military goes in |
| C06 | Colombo to Yokosuka, WEZ | Commercial carriers sail 249 nm further |
| C07 | Diego Garcia to Yokosuka, WEZ | 98 nm further; the World Port Index cannot say if Diego Garcia can load anything |
| C08 | Singapore to Manila, Manila inside a WEZ | Container-only classes hand over further away than breakbulk classes |
| C09 | Retrograde, Sasebo to Guam, Sasebo inside a WEZ | The military carries cargo out to Kure; commercial takes it on |
| C10 | Manila to Puerto Princesa, Manila inside a WEZ | The military carries everything; Puerto Princesa is too shallow for most classes' usual ship |
| C11 | Honolulu to Kao-Hsiung, WEZ, everything urgent | Six classes fly via Jeju; ammunition and major end items fly on military aircraft via Wake and Iwo Jima; fuel cannot fly and is a bottleneck |
| C12 | Jacksonville to San Juan, base camp package urgent | The camp package flies by commercial freighter; food and fuel are economic and follow by sea |
| C13 | Guam to Rabaul, everything urgent, no airfield at Rabaul | Six classes fly to Port Moresby, then by military airlift to Lae's airfield, and go on to Rabaul by sea: 3.8 days instead of 5.4 |

The main finding: **ammunition (Class V) is the bottleneck wherever cargo
changes hands**, because the World Port Index confirms very few ports for it.
That is a data gap, and the report names the nearest port a planner could
confirm. [cargo_scenarios/README.md](cargo_scenarios/README.md) explains the
rules, every flag, the scenario format, and each assumption with who made it.

## API

`server.py` answers these requests:

- `GET /api/ports` returns every port: `id`, `name`, `country`, `lat`, `lon`, `size`.
- `POST /api/routes` takes a JSON body and returns the routes:

```json
{
  "from": "WPI-60390",
  "to": "WPI-58395",
  "k": 3,
  "method": "distinct",
  "areas": [
    {"type": "circle", "center": [124.2, 22.43], "radius_nm": 239},
    {"type": "polygon", "points": [[118.5, 26.5], [121.8, 25.6], [121.0, 21.8], [119.0, 22.2]]}
  ]
}
```

Points are `[longitude, latitude]`. The response holds `original` (the best route
with no areas), `routes` (ranked, each with `length_nm`, `passages` and the
`line` to draw), `closed_links`, whether the areas `affected` the original
route, `extra_nm`, and `blocked` with a reason when no route is possible.

- `GET /api/cargo/meta` returns the supply classes, the carrier names, the
  default handover countries and the cargo scenarios.
- `POST /api/cargo` takes `from`, `to`, `areas` (areas of denial), `wez` (the
  same shapes) and optionally `cargo` (`[{"class": "V", "short_tons": 800}]`)
  and `handover_countries`, and `priority`, `economic` or `urgent` (for all the
  cargo, or on an item). It returns `legs` (each with its `mode`, sea, air or road, its `carrier`,
  `length_nm`, `wez_nm` and `line`), `classes`, each with its `plan`, its
  `handover` port, its distances and its `flags`, and `routes`: the classes
  that travel the same legs, gathered into one, with their flags merged.

## What's here

| Path | What it is |
|---|---|
| `neo4j-datamodel/` | The data, ready to load into Neo4j. Start with `START_HERE.md`. |
| `falcon_data.py` | The data layer: the one place that reads data files, gives each planning figure its source, and checks the files agree. `python falcon_data.py` checks them |
| `lift.py`, `comparisons.py` | Closure (when the last ton arrives, with the lift on hand) and the planner screen's views: Plan, Sea vs air, Nearby ports. Sea vs air and Nearby ports are the Plan run once per option |
| `land.py` | Which landmass a place is on (Natural Earth 1:50m), so cargo only goes on by road between places joined by land |
| `sea_routing.py` | Shortest path (A*), Yen's K shortest, and distinct corridors |
| `server.py` | A small web server for the map |
| `web/` | The map page, with d3-geo and the Natural Earth coastline |
| `run_scenarios.py` | Runs the scenarios, checks the answers, writes the report |
| `map_snapshot.py` | Draws a scenario's map as SVG (and PNG) |
| `scenarios/` | The test scenarios, one JSON file each |
| `cargo_capability.py`, `cargo/` | Rates each port for each class of supply. See [cargo/README.md](cargo/README.md) |
| `cargo_movement.py` | Moves cargo through a scenario: who carries each class, by sea or air, and where it changes hands |
| `air_routing.py` | Flights between airfields: great circles within an aircraft's range, with refuelling stops |
| `run_cargo_scenarios.py`, `cargo_scenarios/` | The cargo scenarios and their report. See [cargo_scenarios/README.md](cargo_scenarios/README.md) |

To use the data in Neo4j instead, follow `neo4j-datamodel/START_HERE.md`.
`neo4j-datamodel/ASSUMPTIONS.md` lists every filter, default and known gap.

### How the data is organised

There are two kinds of data, kept apart on purpose:

| Kind | What | Where | Changed by |
|---|---|---|---|
| Reference data | Ports, airfields, runways, sea lanes, passages | `neo4j-datamodel/` (the Neo4j data model; the app reads its CSV export) | Rebuilding the package from NGA, OurAirports and Eurostat |
| Planning factors | Ship and aircraft types, payloads, port rates, trucks and road detour, allowances, which class flies | `cargo/*.json`, `cargo/port_rates.csv` | Editing one line; no code change |

The app doesn't need a running Neo4j database: routing with closures runs in
memory (see `neo4j-datamodel/README.md`, "Sea routing"). Planning factors and the
land outline are read only through `falcon_data.STORE`, so reading from a Neo4j
database instead means writing one store with the same methods. Not yet: the sea
network, airfields and port capability files are still opened by their own
modules (`sea_routing.py`, `air_routing.py`, `cargo_capability.py`).

Every planning figure has a source, under `"_sources"` in the block that holds it:
`{"status", "source", "url", "checked"}`. The status is `sourced` (read from a
page that was opened), `unverified` (a source is named but its page wasn't
opened) or `illustrative` (chosen for the demo; not a planning factor). The
server won't start if a figure has no source or the files disagree, and the
Plan view lists the figures each answer rests on, with their status.

## Data sources and licences

| Data | Source | Licence |
|---|---|---|
| Ports | [NGA World Port Index (Pub 150)](https://msi.nga.mil/Publications/WPI) | U.S. government public data |
| Airfields and runways | [OurAirports](https://ourairports.com/data/) | Public domain |
| Aircraft figures | [Boeing freighters](https://www.boeing.com/commercial/freighters) and US Air Force C-17 fact sheets; see `cargo/air_rules.json` | |
| Shipping-lane network | [Eurostat searoute, MARNET network](https://github.com/eurostat/searoute), via [searoute-ts](https://github.com/mayurrawte/searoute-ts) | [EUPL-1.2](https://spdx.org/licenses/EUPL-1.2.html) |
| Coastline (map, and which places are joined by land) | [Natural Earth](https://www.naturalearthdata.com/) 1:50m land | Public domain |
| Map libraries | [d3-geo, d3-array](https://d3js.org/), [topojson-client](https://github.com/topojson/topojson-client) | ISC |

The sea network files in `neo4j-datamodel/` (`sea_nodes.csv`,
`sea_segments.csv` and the lane shapes in the port link files) are derived from
the Eurostat MARNET network and remain under EUPL-1.2.
