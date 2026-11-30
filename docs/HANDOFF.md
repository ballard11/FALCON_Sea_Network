# FALCON handoff (30 Nov 2026)

For whoever picks up the cargo build next. The demo is in about a week (around 7 Dec 2026), for Joe, Mike and Sean.

## Where the code is

- GitHub: `ballard11/FALCON_Sea_Network`, branch `stock-sites`. It builds on `air-factors`, which builds on `phase2-cargo`. Don't push to `main`.
- Locally: `C:\Users\bengb\FALCON_Phase2_Cargo` is a git worktree of the same repo. The sea-only demo from 24 Nov is in `C:\Users\bengb\FALCON_v1_TestKit`.
- Python 3, standard library only.

## Run it

```powershell
$env:SEA_NETWORK_PORT = "8110"; python server.py
```

Then open http://localhost:8110. Loading the sea network takes about 10 seconds. It opens on "Cargo plan", Stock tab.

## Tests

All four must pass before calling anything done. They passed at commit 82bd7c9.

```powershell
python falcon_data.py
python run_scenarios.py
python run_cargo_scenarios.py
python run_cargo_checks.py
```

- `falcon_data.py` checks every data file: each figure has a source (sourced, unverified or illustrative), and the files agree.
- `run_scenarios.py` runs 10 routing scenarios; `run_cargo_scenarios.py` runs 13 cargo scenarios.
- `run_cargo_checks.py` runs about 7,700 property checks over random moves.

## The product question

> I have a need in theater. Where does it come from, how does it get there around the threat, where does it land, and what breaks when I lose something?

The screen asks it in that order:

| Part of the question | On screen |
|---|---|
| The need | Left panel: What's moving (classes, short tons), destination, arrive by D+. Only the need, nothing else. |
| Where from | Stock tab, the first tab: each stock posture side by side. |
| How | Plan tab (a class's mode is set in its row) and Sea vs air. |
| Where it lands | Nearby ports. |
| What if | The turns bar: Start, + Add what-if. A new what-if carries the areas and lift forward, not mode tries. |

FALCON compares options. It doesn't predict, optimise or give probabilities.

## Where it came from

- Joe: the differentiator is tying transport to prepositioned stock ("pull from various nodes"). Pursuits: MSC, Marine Corps prepositioning.
- Mike: a TRANSCOM-type planning tool; wargame tools today aren't logistics tools.
- Sean: "What happens when we lose Guam?"; would it discriminate us on proposals.
- The posture idea comes from Kidd, Olsen and Bharathwaj, "Shattering the Strike", The Defence Horizon Journal, 2 Nov 2026: spread prepositioned stock so no single strike degrades it.

## Key files

| File | What it does |
|---|---|
| `stock.py` | Stock postures: plans each site to the need, draws from the site whose cargo arrives first, and gives the share in by day 3, 7 and 14. A site inside an area of denial is cut off. The sites in a posture share one aircraft fleet. |
| `cargo/stock_sites.json` | Stock sites (each location sourced or unverified), postures (shares at each site) and a named need. |
| `web/js/stock.js` | The Stock tab and its map layer. |
| `comparisons.py` | The Plan, Sea vs air and Nearby ports tabs. `plan_cells` gives one whole plan. |
| `lift.py` | Closure: when the last ton arrives, with ships, aircraft, port and airfield rates. |
| `falcon_data.py` | The only reader of data files; every figure's source. |
| `cargo/lift_rules.json` | Ships, aircraft (C-17 figures from AFPAM 10-1403), port rates, roads. |
| `cargo/movement_rules.json` | Carrier speeds (military 24 kt, the LMSR's speed in the MSC Handbook 2026; commercial 18 kt nominal). |
| `server.py` | The API, including `GET /api/stock/meta` and `POST /api/postures`. |
| `web/stock.html` (`/stock`) | An earlier standalone view of the postures. The Stock tab is the product. |

## Built and checked in the browser

- Stock tab, first in the row, reading the need from the left panel.
- Lose Guam: add a what-if and draw an area of denial over Guam. The concentrated posture never arrives; the spread posture gets 75% at most. Both are shown against Start.
- The left panel stays the same when switching tabs; mode is set in the Plan tab.

## Next, for the demo

1. Done: three demo scenarios at the top of the scenario list (`cargo_scenarios/D1` to `D3`): a Marine force at Cagayan de Oro; Lose Guam; your pick. Each sets arrive by D+7 and opens on the Stock tab.
2. A warning-time setting on a loss: with warning, the prepositioning ships sail out first and still deliver.
3. Click through all three turns as Joe, Mike and Sean would. Fix anything that surprises.
4. The closing slide, "what another 3 months unlocks", is in the Program Hub (2026 plan tab).

## Limits to say out loud

- Tons, stock sites and postures are illustrative. Only the MPSRON-2 (Diego Garcia) location is sourced.
- Ships aren't shared between stock sites.
- Each supply class is planned on its own with the whole fleet.
- Saipan joins the sea network only through Guam's waters, so closing Guam cuts Saipan off for a data reason.
- Most planning figures are illustrative; the screen's "Figures used" shows which.
