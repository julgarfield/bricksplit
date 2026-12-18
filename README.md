# BrickSplit

Split one stepped LDraw model among friends. The multiplayer app uses the Python planner, serves interactive 3D instructions and keeps the group in sync through a local server. The original single-screen reports are still available below.

## Start the multiplayer app

On this Mac, double-click **Open BrickSplit.command** in Finder. Or run one command from the project directory.

```sh
./launch.sh
```

Open [BrickSplit on this computer](http://localhost:8787). Keep the Mac awake and the server running. Stop a foreground server with Ctrl+C. Restarting preserves rooms. If a server is already running, just open the link. The HTML files under `plans/` are separate offline exports.

A new checkout needs [uv](https://docs.astral.sh/uv/), Node with npm, and curl. The script sets up Python 3.12, installs dependencies under `.venv` and `data/viewer`, builds the JavaScript, fetches the catalog and LDraw library and indexes the public OMR set list. Allow several minutes and several hundred MB on first use. Internet is needed for initial setup and uncached sources. OCR runs on the host. No API key, account or paid service is needed.

## Build from two or more phones

1. Connect the phones to the Mac's Wi-Fi. Visit the **Join from Wi-Fi** address printed by the server. Use the Mac's LAN IP on the phones. Guest Wi-Fi client isolation or the Mac firewall can block the connection.
2. Choose **Scan box**, **Upload photo**, a featured set or a search result. Frame the printed number clearly and check the proposed name, image, count and number. A wrong match can be corrected on the confirmation screen. Tap **Use this set**.
3. Choose 1–12 builders. The first is the host. Enter distinct names, optional paces and a mode. With **Already started?**, mark through each finished local step. Each mark includes its prerequisites and attached children. These numbers belong to the digital model. Cross-check against the physical build before creating the room.
4. Tap **Create room** then **Invite**. Each friend scans the QR, opens the link or uses **Join room** with the six digits. Everyone picks a different seat. Use separate devices or browser profiles for separate people.
5. **Build** shows your next ready step. Tap **Start step** to reserve it. Tick off collected groups and tap a part to isolate its placements. New pieces are colored. Use **New** to focus, **Fit all** to zoom back out and **Faded** to switch the earlier work between faded, solid and hidden. Drag, pinch or use the wheel. **Freeze** locks the current view. The arrows preview local steps without completing them.
6. Tap **Complete step** only after placing everything. This is final. The other devices update automatically. Label trays by assembly ID and pass the actual assembly to the named person. Keep the booklet available to check attachment direction and sticker placement. **Pieces** lists remaining picks and upcoming steps. There is no verified bag mapping.
7. **Crew** shows progress, readiness, upcoming transfers, builder status and predicted timing. A break removes a seat from scheduling. Return restores it. Rebalance and team changes preserve claimed tasks and completed work. Return loose parts to the tray before releasing an unfinished step.

### Connection and camera details

Return with the same browser, origin and storage to resume your seat. A change from localhost to an IP address creates a different browser identity. A guest who lost storage can ask the host to **Reset seat**, then rejoin by code. Reset revokes the old connection and preserves the task and checklist. A temporary disconnect keeps the reservation. There is no automatic takeover of abandoned work. Retain the host browser's storage. There is no host account recovery.

On localhost and trusted HTTPS, **Scan box** requests the rear camera. On plain HTTP over Wi-Fi it uses the operating system's photo picker with a rear-camera hint. Browser support varies. **Upload photo** accepts a saved photo. Prefer JPG or PNG under 18 MB. HEIC support depends on conversion by the phone. The photo goes to the Mac for RapidOCR and is not saved to the application database. Use a trusted network. Plain HTTP traffic is unencrypted. See [MDN's camera requirements](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia#privacy_and_security).

For live mobile camera preview, provide a TLS certificate trusted by the phone that includes your local hostname or IP. For example, with an existing certificate and key stored outside the repository, run the following with your own values.

```sh
BRICKSPLIT_URL=https://build.local:8787 ./launch.sh \
  --ssl-certfile /path/to/build.crt --ssl-keyfile /path/to/build.key
```

`HOST` defaults to all IPv4 interfaces, `PORT` to 8787. Set `BRICKSPLIT_URL` to override QR link detection on multi-network hosts. The manifest and service worker support adding the app to a home screen on compatible secure browsers. The worker caches shell assets only. Rooms need the server online.

## How the web app works

- **Catalog and recognition** — `app/catalog.py` searches the [Rebrickable CSV export](https://rebrickable.com/downloads/), scoring OCR number matches, names and counts. A check splits concatenated number/count strings. This snapshot includes 26,174 numeric editions. Product images are cached on demand.
- **Model sources** — `app/prepare.py` indexes public [OMR set pages](https://library.ldraw.org/omr/sets) (1,496 entries locally). `app/models.py` checks for a corresponding public main-model MPD, then curated Philo links for 10356, 10362 and 10366. A listed set may lack a downloadable stepped model. HTML layout and public asset names may change. To refresh the index, move the cached `data/web/pages` directory aside and run `.venv/bin/python -m app.prepare --index`.
- **Confidence** — Supported means the importer found a step sequence, geometry and no basic count or metadata warning. Partial models disclose discrepancies or limited parallelism. Missing geometry and single-step display models cannot start rooms. Upload self-contained UTF-8 LDR/MPD files up to 14 MB. The root title or filename must begin with the number. This association check cannot prove the edition or the model contents. Verify uploads yourself. Web limits include 3,000 tasks, 900 assemblies and approximately 20,000 expanded objects. Source files retain author and license headers.
- **Enterprise** — The app uses the hash-checked trial edition described in [the investigation](ENTERPRISE.md), with 689 tasks and 3,649 modeled picks versus 3,600 catalog pieces. It has 25 duplicate placements removed and a proposed Saucer20 correction. Both the original reference and edits remain local. If you are still opening numbered bags, see the separate booklet route in the investigation. Model order, estimates and physical fit remain unverified at the table.
- **Planning** — Speed chooses the shortest candidate from the existing planner. Balanced considers candidates within 5% of that time and scores duration plus half the builder busy-time spread plus 12 seconds per transfer. Paces are 0.8×, 1× and 1.2×. The dashboard scales predicted time by remaining weighted work. Savings compare to a unit-speed solo build at the last plan. Timings assume all planned seats participate. They do not measure actual assembly speed.
- **Live rooms** — `app/rooms.py` persists room snapshots in `data/web/rooms.sqlite3`. SQLite write transactions recheck the seat token, task owner, dependencies, active work and pause state. Each step owns unique physical instance IDs. The server filters the planned queue for ready work on every update. Explicit rebalancing or changing the active team reschedules unstarted tasks. In-progress tasks stay pinned. Their successors remain blocked until actual completion. FastAPI broadcasts changed snapshots over WebSockets with roughly half-second checks. One process tracks live connections. HTTP handles actions and model assets.
- **Viewer** — `app/ui.js` and `app/viewer.js` use bundled Three.js LDrawLoader, Lucide and Plus Jakarta Sans. The scene uses the selected assembly's coordinate system and source transformations. Large late joins can take time and GPU memory. Freeze is a locked rendering, not a separate printed instruction generator. The app requires WebGL for visualization.
- **Deployment** — This is a trusted LAN app. Before public use add stronger room access controls, rate limits, proxy request-size limits, isolated parsing of untrusted uploads, model and image redistribution review, retention controls, and backups. Run one Uvicorn worker behind TLS with WebSocket forwarding, set the public origin and persist `data/`. Multiple workers need shared presence and event delivery. Anyone with a code can see the roster and claim a free seat. Codes and files do not automatically expire. Keep database files, tokens and TLS keys private.

## Web verification

```sh
.venv/bin/python -m unittest -v
uv pip install playwright
.venv/bin/python web_smoke.py
.venv/bin/python camera_smoke.py
```

Run browser tests with Chrome installed and the server running. The first browser test downloads an [official box photograph](https://www.lego.com/cdn/cs/catalog/assets/blt342636e6b6f0823b/1/10356_Box1_v29.png), creates local test rooms and verifies two isolated browser contexts. The second passes that image through a prerecorded Chrome video device and the actual capture and OCR code. It does not test a physical phone. The full graph test requires a cached Enterprise and the original Enterprise tests require the local trial fixture. Resolve the Enterprise once before running the suite to include them. Browser smoke rooms remain in the local database.

---

## Original planner and single-screen reports

Python proof of concept for splitting a stepped LDraw model between builders. Start with the [Enterprise trial plan](plans/pair/index.html) and [model audit and performance results](ENTERPRISE.md). The trial uses an edited community model. Its schedule passed software checks. Assembly feasibility is untested.

## Try it at the table

1. If the bags are still numbered, use the booklet route in [the report](ENTERPRISE.md). If parts are sorted and accessible, try the generated schedule.
2. Open `plans/pair/index.html` in Chrome. Use **Already started?** to select a local assembly step you've finished. Confirm only when all its children are in place. Repeat for separate assemblies. There is no automatic conversion from booklet pages to model progress.
3. Use one shared screen. Select a builder, then **Next ready**. Keep a tray per assembly ID. A.5.25 and A.5.26 are separate copies. Click **3D step** for the current additions, orbit, hide earlier parts or restore solid colors. The title opens a whole MPD for context. Build only the listed task. Observe receive and pass instructions, even if a tray waits between steps.
4. Check off finished work. A blocked card lists missing task IDs. You can undo a completion after undoing any dependent completions. **Save progress** downloads JSON. Restore merges that file into the current page. Closing without saving loses changes. Browsers and tabs do not synchronize.
5. Replan between tasks when people change or speeds differ. Collect previously completed trays at the table. Paused tasks, split bags and ownership across sessions are not tracked.

## Setup

Use Python 3.11+ from this directory. Core code uses the standard library. Generated downloads and output stay local under ignored directories. A fresh checkout needs the first two commands to recreate the Enterprise plans.

```sh
python3 enterprise.py
python3 evaluate.py
python3 -m unittest -v
open plans/pair/index.html
```

For 3D, install the optional viewer tools with npm and regenerate. The resulting page uses local files and WebGL. The Python scheduler needs neither Node nor a web server.

```sh
npm install --prefix data/viewer --ignore-scripts --no-audit --no-fund three@0.180.0 esbuild@0.25.10
python3 evaluate.py --viewer data/viewer/node_modules
```

### Resume or change the team

```sh
python3 -m bricksplit data/trial.mpd --policy table --progress ~/Downloads/progress.json \
  --speeds 1 1.2 --library data/complete.zip --viewer data/viewer/node_modules -o plans/resumed
open plans/resumed/index.html
```

Here the second person is 20% faster. The length of `--speeds` overrides `-n`. Omit `--viewer` for plain HTML. Completed IDs must match the model digest and contain their prerequisites. `--built` expands whole assemblies including descendants. For example, if the support is complete and the first saucer step is done, use the following.

```sh
python3 -m bricksplit data/trial.mpd --built A.1 --done A.5:1 -n 3 -o plans/three
python3 -m bricksplit data/10356.mpd -n 2 --library data/complete.zip -o plans/source-audit
python3 -m bricksplit path/to/other.ldr -n 4 -o plans/other
```

Use a separate output directory per revision. The source audit includes coincident parts and is unsuitable for physical picking. The CLI prints the first available assignment for each active builder. `bricksplit.schedule.available(model, done)` lists the ready set for a validated checkpoint. JSON slot builders are zero-based. HTML and CSV are one-based. Each report includes a clickable timeline, task-level and per-person CSVs, plan.json, audit.json and local MPDs with original step delimiters and dependent definitions. MPD exports need an LDraw library in an external viewer. Shared descendants in multiple exports are context only. The CSV determines ownership.

## Design

- `model.py` parses type 1 references, positions, row-major matrices, color 16 inheritance, case-insensitive MPD sections, STEP and ROTSTEP. It retains metadata and raw section lines. Each occurrence gets a path, each part an occurrence and ordinal. Custom parts and shortcuts are atomic. LDCad path models count once per flexible element. Subparts, primitive sections and line types 2–5 do not create work. Supply `--library` to detect bare primitive names and get color and part labels.
- The same module expands each nonempty local step into a task. A task requires its previous nonempty step and the final step of each child attached there. This serializes access to each assembly, including the root. The only inferred freedom is preparing a child before its parent needs it. Existing joins and step order remain intact. A flat model stays serial.
- `schedule.py` uses an event queue of ready tasks and free builders. FIFO is the simple baseline. Critical ranks by longest remaining chain. Sticky adds a continuation bonus and penalizes transfers. Branches gives related work a preferred builder using a depth-first traversal weighted by speed and work. Preference never overrides prerequisites. Best considers the three baselines and nine branch splits with different allowances for the final serial work. It minimizes finish time, then transfers, then busy-time spread among candidates. Table minimizes transfers within 3% of the fastest candidate.
- `validate.py` checks topology, prerequisites, durations, transfers, builder and assembly intervals, and exactly-once coverage across completed and remaining work. It consumes each child once and reconstructs every final pose bottom-up against top-down expansion. The two paths share matrix math, so tests include a hand-calculated rotated and mirrored example.
- `inventory.py` compares counts to Rebrickable CSV without replacing source identities. `enterprise.py` isolates acquisition, trial corrections and candidate part/color mappings. `audit.py`, `output.py` and `viewer.py` generate inspection data, instructions and the optional Three.js LDrawLoader preview. `evaluate.py` runs both editions for 1–5 people. Enterprise tests skip if the fixture has not been downloaded.

## Boundaries and next work

Use self-contained UTF-8 LDR or MPD files. Pack external submodels first. Missing LDR references fail. Unresolved DAT names remain provisional picks and are flagged when the library is supplied. Metadata such as LPub callouts, buffer exchanges, substitutions, conditional geometry and camera instructions is not executed. Preassembled figures and stickered parts can have different counting conventions. Preview colors and visibility are approximate.

Confidence is high for source order and numeric reconstruction, provisional for off-model preparation and physical joins. Check access, alignment, unsupported parts and sticker orientation against LEGO instructions. If a child needs the parent as a jig, stop and follow the booklet. There is no collision, connectivity, gravity, bag availability or insertion-path proof.

Next, record actual task times and failed joins, add verified bag and booklet anchors, and constrain the DAG with observed fixture requirements. Then test connector and insertion checks before splitting flat models. A future session service should reserve active tasks and trays atomically. Set-number lookup currently covers the pinned example only.

## Three or four builders

Open the [three-person plan](plans/three/index.html) or [four-person plan](plans/four/index.html). Each starts with an illustrated-booklet route for numbered bags. The interactive cards below use the separate loose-parts schedule. These plans use `--policy few`, which minimizes handoffs within 5% of the fastest simulated completion. Both have seven transfers. The [three-person speed alternative](plans/three-fast/index.html) and [four-person speed alternative](plans/four-fast/index.html) each have 105. Run `python3 evaluate.py --groups --viewer data/viewer/node_modules` after setup to regenerate just these four plans. Use `--progress` with `python3 -m bricksplit data/trial.mpd -n 4 --policy few` to reassign the remaining work when someone joins.
