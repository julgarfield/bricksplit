# Enterprise 10356 · Trial report

## Two ways to try it

**Still building from bags?** Follow the original illustrated sequence within each branch. This manual split comes from inspecting the [LEGO booklets](https://www.lego.com/en-us/service/building-instructions/10356). The timing estimates below apply only to the generated loose-parts schedule.

| When | Builder 1 | Builder 2 |
|---|---|---|
| Before the saucer join | Continue [Book 1, pages 13–231](https://assets.prod.dbix.i.lego.com/pdf/10356/6678354.pdf#page=13) through the paired nacelles. Keep the crew display. | Start [Book 2, page 2](https://assets.prod.dbix.i.lego.com/pdf/10356/6650777.pdf#page=2) at bag 16. Stop after page 105, step 168. Set Data and Picard aside on pages 52 and 92 if the display is busy. |
| Both sections ready | Bring the hull and stand. | Bring the saucer and lock. Join together on Book 2 pages 106–107. |
| First panels, bag 24 | Build pages 108–110. Attach on page 111. | Prepare pages 112–115 separately. Wait for the first panel, then attach on page 116. |
| Next pair | Build pages 117–119. Attach on page 120. | Prepare pages 121–124. Check the next illustration before attaching. |

Keep the sticker sheet accessible to both people. One person handles the joined ship at a time. Do not repeat completed work. The boundaries are supported by booklet illustrations, with physical testing still pending.

**Working from sorted parts?** Open [the two-person plan](plans/pair/index.html). Its estimates assume both builders can access any needed part. Builder 1 starts Saucer steps 1–3 and passes it to Builder 2 for A.5:4. Builder 2 initially builds Saucer2, then other inserts. Builder 1 later passes the assembly from A:3 to Builder 2 for A:4. This trial predicts 7h 50m 05s with two transfers, 1,811 and 1,838 picks, 26,474 and 27,986 busy seconds, 1,731 and 219 idle seconds, and 95.79% step overlap. [The faster alternative](plans/fast/index.html) saves 13m 05s with six more transfers. Each page contains a Gantt timeline.

## Model evidence

[Philippe Hurbain (Philo), forum post and correction discussion](https://forums.ldraw.org/t/lego-icons-2025/5874) · [original MPD](data/10356.mpd) · [BrickSplit trial edit](data/trial.mpd). Original SHA-256 is `95c8a4ea9a18397c1592de1650c93a53d6992949f0992dd57ba896d98d0ee2ac`. The fetch script refuses to edit changed bytes. See original headers and the library [attribution file](plans/pair/CAreadme.txt). Model sections use [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), embedded library definitions [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and six LDCad Shadow Library notices [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Credits and licenses remain in the source and relevant exports. Viewer assets include the Three.js license. Official PDFs stay in the local cache.

| Metric | Original | Trial |
|---|---:|---:|
| Reachable model definitions | 104 | 104 |
| Reused definitions | 29 | 28 |
| Assembly occurrences including root | 135 | 134 |
| Nonempty local steps across reachable definitions | 566 | 563 |
| Expanded step tasks | 694 | 689 |
| Tasks joining children | 105 | 104 |
| Tasks ready at time zero | 133 | 132 |
| Part references | 3,674 | 3,649 |
| Exact same-part pose pairs | 25 | 0 |

There are 485 STEP markers in the original. A final step need not end with STEP. Of 223 FILE sections, 107 are ordinary models, four are flexible paths, 54 are parts, 12 are shortcuts and 46 are subparts. Unreachable support6, subModel-1 and SaucerSide1 contribute nothing. All external pick names resolved with the downloaded LDraw library. The root has 28 steps and 32 child occurrences. Trial subtree counts include support (152), SecondaryHull (1,072), two ShuttlePod copies (284 each), Saucer (957) and RosterBar (119). The source names ShuttlePod cover the large engine assemblies. See [source](plans/source.json) and [trial](plans/trial.json) for all paths, transforms, prerequisites and repetitions.

### Why the trial differs

- Original line 2589 places the fourth Saucer20 at Y=46. The other three use 54. Transforming the corresponding neighboring support origins into each copy's local frame gives Y offsets of 18, 18, 18 and 10 LDraw units (first parts of A.5.23, A.5.24, A.5.21 and A.5.22). Moving the fourth copy to 54 restores 18. Its neighboring A.5.18 first part also moves from relative Y=−8 to 0, matching the other three. [Book 2 p. 81, step 146](https://assets.prod.dbix.i.lego.com/pdf/10356/6650777.pdf#page=81) shows four matching six-piece units, consistent with A.5:38. High confidence in the correspondence, provisional numeric correction.
- In hull5, lines 595–608 repeat 580–593 byte for byte as lines. Removing the second block eliminates a 12-piece hull7 and 11 direct picks at identical poses. Lines 3444 and 3582 repeat the same wedges as 3441 and 3579. Removing those brings each light gray wedge count to Rebrickable's 19. The trial records edits in comments. This detects exact repeats only. Check differently shaped parts and collisions manually.
- All original references remain accounted for in source runs. Trial runs validate against the trial file. These are separate model revisions. Never combine their progress files.

## Inventory

The unauthenticated API required credentials. The [public Rebrickable downloads](https://rebrickable.com/downloads/) worked without a key. Inventory 304700 version 1 has 3,565 regular entries by quantity plus 35 components from nine figures and 52 separate spares. Do not add spares to the picks. [Full comparison](plans/inventory.csv) has 3,499 candidate matches and outstanding quantities of 101 on the inventory side and 150 on the model side. These are differences under the listed mappings, not confirmed shortages.

- The model has 26 bases 2429 and 26 tops 2430 in matching tasks. Stock has 26 complete 1927 hinges. Seven exploded upper bodies add 28 references and four split lower bodies add eight relative to complete units. Leave assembled figures intact. These conventions explain much of the count difference but do not reconcile every row.
- The 21 sticker placements map to underlying pieces for comparison. The inventory has sheet 10120456 and a separator 96874, both outside the assembled geometry. Check sticker details with the real sheet, especially given embedded references to 10111483.
- Candidate mappings in enterprise.py include variant suffixes, print keywords, hose lengths and color conversions such as LDraw 43 to Rebrickable 41. Numeric equality is only a tentative fallback. For 3023 the model requests ten blue versus two in stock. Dark tan 11211 is absent from modeled demand despite two in stock. Resolve against the booklet before substituting. No reliable per-task bag mapping was found.

## Benchmarks

Trial edition, equal speeds, full build. Predicted durations include setup, sorting by type and transfers. Work and idle columns give seconds per person in order. Critical path is 7,606 seconds (2h 06m 46s) for either edition at unit speed before transfers. The 132 initially ready trial tasks are independent in the DAG. Overlap measures tasks whose execution intersects a different builder for positive time. Even a one-second overlap counts. It does not measure the proportion of wall time saved.

| People | FIFO | Critical | Best | Speedup | Work (s) | Idle (s) | Transfers | Overlap |
|---:|---:|---:|---:|---:|---|---|---:|---:|
|1|15:07:10|15:07:10|15:07:10|1.00×|54430|0|0|0%|
|2|8:47:24|8:02:09|7:37:00|1.99×|27130, 27420|290, 0|8|99.42%|
|3|6:27:51|5:33:16|5:13:52|2.89×|18619, 18554, 18832|213, 278, 0|105|99.42%|
|4|5:22:03|4:18:28|4:01:14|3.76×|14474, 13794, 13824, 13913|0, 680, 650, 561|105|99.13%|
|5|4:43:42|3:31:52|3:18:28|4.57×|11908, 11232, 11007, 11009, 11044|0, 676, 901, 899, 864|118|98.98%|

[All 40 simulation results](plans/benchmarks.json) include the unmodified MPD, piece counts, both baselines and both selection policies. Every schedule was validated. Each task costs 8 seconds plus 10 per direct reference, 4 per distinct part/color pair and 20 per child installed. Divide by builder speed and round up. Each cross-builder edge adds 15 seconds to the receiver, assuming a drop-off tray. No sender wait, bag search, conversation, breaks or rework. Treat these as uncalibrated estimates.

For CP-SAT, the two-builder lower bound is max(54,430 / 2, 7,606) = 27,215 seconds. Even an exact solver can save at most 205 seconds (under 0.75%) over the fastest two-person result under these assumptions. At five people the gap is 1,022 seconds. A solver may help there or with handoff caps and real bag constraints. No solver was installed or run. The bound does not prove optimality.
