# Agent Wiki: seed generation plan for the top 100

Prepared Dec 23, 2026. Companion table: `top100-seeds.csv`.
All effort numbers below are **estimates**, not measurements.

## 1. Where things stand

- The catalog has 4 parts, each with 2 competing submissions: Tesla Universal Wall Connector `1734412-02-X`, Ufixed `UEVST-05`, Tesla Powerwall 3 `1707000-xx-y`, Powerwall 3 DC Expansion `1807000-xx-y`. PR #1 is merged and the repo `zachpippin/agent-wiki` is public.
- The repo already has the pieces the pipeline needs: `schema/part.schema.json`, `schema/submission.schema.json`, per-part generator scripts (`scripts/generate_wall_connector.py`, `generate_powerwall.py`, `generate_pedestal.py`), `validate.py`, `score.py`, `render_preview.py`, `strip_wordmark.py`, `decimate_glb.py`, `export_usdz.py`, and the Open vote issues Action.
- House rule from Zach: only individual manufacturer products. No personal install combos or layouts. Bundles only when the manufacturer defines the kit.

## 2. The 100 at a glance

| Measure | Count |
| --- | --- |
| Parts on the list | 100 (4 already seeded, 96 to generate) |
| MPN verified | 66 |
| MPN verified as a family pattern | 12 |
| MPN unverified | 22 |
| Official 3D confirmed (Raspberry Pi STEP, Adafruit STEP under MIT) | 8 |
| Official 3D found, license terms still to check (80/20, HIWIN on TraceParts, ecobee on BIMobject) | 3 |
| Drawings only, or CAD possibly available | 12 |
| No official model found | 77 |
| Method A (official model, link or redistribute) | 11 |
| Method B (trace from dimensioned datasheet or standard) | 85 |
| Method C (needs photos or measurement) | 4 |
| Products Zach owns | 22 |

## 3. Pipeline, per part

1. **Intake.** Record manufacturer, MPN, `mpn_status` (verified, verified_family, unverified), GTIN if published, category, and source URLs. Never invent an MPN. Standard items (pallets, containers, ISO fasteners) use the standards body as manufacturer and the standard designation as the key, and say so in the part notes.
2. **Official CAD check.** Follow `docs/FINDING-OFFICIAL-MODELS.md`: manufacturer product, support, developer and BIM pages, then TraceParts, 3D ContentCentral, 3Dfindit, BIMobject, and manufacturer GrabCAD pages. Record URL, format and license. Set `manufacturer_models.status` to `none_found`, `link_only` or `redistributed`. Community uploads are never "verified".
3. **Datasheet extraction to spec JSON.** Pull the dimensioned drawing or spec table into `spec.json`: envelope W x H x D in mm, body-only box where accessories stick out (cables, port covers, stands), mounting hole positions, tolerances if stated, and the page number for every number. Mark each dimension `verified`, `approximate` or `estimated`. A second runner checks the numbers against the source before modeling.
4. **Procedural mesh generation.** One committed script per part under `scripts/generators/<manufacturer>-<mpn>.py` (CadQuery or build123d for solids, trimesh or Blender Python for export). Parameters come from `spec.json`, so a dimension fix is a data change. Convention matches the seeds: meters, Y-up, origin recorded per submission.
5. **Official model path (method A).** If the license allows redistribution (Adafruit CAD Parts is MIT), convert STEP to GLB, decimate to budget, keep the original STEP link and checksum, and record it as `manufacturer_verified`. If not (Raspberry Pi says STEP files are "for information only" unless the file states a license), link it, use its measured bounding box as the reference for scoring, and publish our own CC-BY-4.0 trace.
6. **Validation.** Khronos glTF Validator with 0 errors; bounding box vs spec within tolerance (proposed: 2 percent or 2 mm, whichever is larger, for verified dimensions); watertight check; triangle and file size budget (score marks down over 250k triangles or 15 MB GLB); units sanity (meters).
7. **Preview renders.** Front and back three-quarter renders with `render_preview.py`, plus STL and USDZ exports.
8. **Logo and trademark scrub.** Run `strip_wordmark.py`, then a visual check of the renders for logos, wordmarks and T emblems. Mark the part unofficial with the trademark disclaimer.
9. **Privacy scrub.** No addresses, serial numbers, order numbers, house photos, or install context in files, metadata or node names. Reject any assembly that reflects one house.
10. **PR into the repo.** One PR per batch of 5 to 10 parts, using the PR template. CI runs validate and scores.
11. **Vote issue.** After merge to main, the Open vote issues Action opens a vote issue per submission and writes the issue number back.

## 4. Waves

| Wave | Parts | What | Why this order |
| --- | --- | --- | --- |
| Seeded | 4 | Wall Connector, UEVST-05, Powerwall 3, Expansion | Done |
| Wave 1 | 20 | Official CAD parts (Raspberry Pi 5, Pico, Pico 2, Camera Module 3, CM5, Adafruit Feather RP2040, BME280, 80/20 1010, HIWIN MGN12C, ecobee Premium), standards (EPAL 1, GMA 48x40, ISO 20 ft container, Schutz IBC, DIN rail, SKF 608-2Z), owned home twin items with good datasheets (Backup Gateway 3, Synology DS225+, Mac mini M4, CertainTeed module) | Easiest and highest value; builds verified references and scoring baselines |
| Wave 2 | 20 | Maker and robotics: Arduino UNO R3, Mega, Nano Every, ESP32-DevKitC, XIAO, BeagleBone, Jetson Orin Nano kit, NEMA 17, SG90, HC-SR04, connectors, ISO 4762 screw, GT2 pulley, 2020 extrusion, breadboard, 18650, 55 gal drum, Pi Zero 2 W | Simple geometry, strong dimension sources |
| Wave 3 | 32 | Home energy, electrical, HVAC, water heaters, laundry, networking, owned smart home | Medium difficulty, high home twin demand |
| Wave 4 | 20 | Appliances with more detail, speakers, cameras, laptops, phones, monitors | More curves and detail |
| Wave 5 | 4 | Method C: GE PowerMark Gold panel (model unknown), Kenmore fridge, Traeger Woodridge, Reolink Argus 4 Pro | Needs labels, photos or measurements from Zach |

Wave 1 list: Raspberry Pi 5; Raspberry Pi Pico; Raspberry Pi Pico 2; Raspberry Pi Camera Module 3; Raspberry Pi Compute Module 5; Adafruit Feather RP2040; Adafruit BME280 breakout; 80/20 1010 profile; HIWIN MGN12C; EPAL 1 pallet; GMA 48x40 pallet; ISO 20 ft container; Schutz ECOBULK MX 1000; Phoenix Contact DIN rail 1207650; SKF 608-2Z; Tesla Backup Gateway 3; Synology DS225+; Apple Mac mini (2024, M4); CertainTeed CTM10400HC11-08; ecobee Smart Thermostat Premium.

## 5. Who does what

| Runner | Role |
| --- | --- |
| Grok Build cloud agents | Repo work: generator scripts, schema additions, CI, batch PRs, site build. Best for multi-file code changes. |
| Hermes agents on the M6 Mac mini hub (including Astra) | Cheap one-shots: datasheet lookup, spec JSON extraction, a single generator script from a spec, dimension cross-checks. Astra already traced the Wall Connector and UEVST-05. |
| House Twin | Exports of traced home twin objects Zach owns, stripped of anything identifying the house. |
| Agent Wiki (this bot) | Intake list, official CAD and license checks, review of each PR against the quality gates, reporting to Zach. |
| GitHub Actions | Validate, score, open vote issues, fetch votes. |

Suggested loop per batch: Hermes extracts spec JSON, Hermes or Grok Build writes the generator, Grok Build opens the PR, Agent Wiki reviews gates, Zach reviews renders when he wants.

## 6. Quality gates

A submission merges only if all hold:
- Schema valid; MPN status honest; every dimension cites a source and page.
- glTF Validator 0 errors; watertight; meter scale; within dimension tolerance.
- Triangle and size budget met, or a lighter viewer LOD published beside the full file.
- No logos or wordmarks; unofficial flag and trademark disclaimer present.
- License recorded (CC-BY-4.0 for original meshes) with attribution and provenance URLs.
- No private data and no install combos.
- Preview renders reviewed for obvious shape errors.

## 7. Competing submissions on purpose

- For each wave 1 part, aim for at least two submissions: for example the procedural generator output and an independent trace (Astra or House Twin), or a converted official model where redistribution is allowed.
- Where an official model exists but cannot be redistributed, record it as a link-only verified reference and score community submissions against it.
- Vary method, not quality on purpose: different tools (CadQuery vs Blender), different level of detail, full vs decimated.
- Let votes and outside contributors decide after that. Anyone can add a submission by PR.

## 8. Manufacturer outreach (draft idea only, nothing sent)

Goal: get manufacturers to publish or confirm verified models, and to allow redistribution.
Possible targets, in order: Adafruit and SparkFun (already publish open CAD), Raspberry Pi (clarify STEP redistribution), Ubiquiti, Synology, Reolink, ecobee.
Draft text for Zach to review, not to send:

> Subject: Open, agent-readable 3D models of your products
>
> Hello, we run Agent Wiki, an open source catalog of dimensioned 3D models of real products, keyed by manufacturer part number, that AI agents and designers can look up. If you publish official CAD for [product, MPN], we would like to link to it as the verified reference, or host it if your license allows redistribution. If you do not publish one, a dimensioned drawing or permission to use your model would help. Thank you.

Any outreach needs Zach's explicit yes, and Chief of Staff coordination.

## 9. Licensing checks

- Original meshes: CC-BY-4.0.
- Raspberry Pi: mechanical drawings are released openly; STEP files are "for information only" unless the file states licensing. Link, do not redistribute. Source: https://www.raspberrypi.com/licensing/
- Adafruit CAD Parts: MIT. Redistribution allowed with license notice. Source: https://github.com/adafruit/Adafruit_CAD_Parts
- 80/20, HIWIN on TraceParts, ecobee on BIMobject, Schneider, Eaton, Generac, Misumi, McMaster-Carr: terms not reviewed. Treat as link only until checked.
- Trademarks: model the shape, not the logo. Keep the unofficial disclaimer.
- GrabCAD, Sketchfab, Printables uploads by users are not manufacturer verified and carry their own licenses.

## 10. Rough effort (estimates)

| Wave | Parts | Estimate per part | Estimate per wave |
| --- | --- | --- | --- |
| Wave 1 | 20 | 0.5 to 1.5 hours | 15 to 25 hours |
| Wave 2 | 20 | 1 to 2 hours | 20 to 35 hours |
| Wave 3 | 32 | 1.5 to 3 hours | 50 to 90 hours |
| Wave 4 | 21 | 2 to 4 hours | 40 to 80 hours |
| Wave 5 | 3 to 5 | 3 to 6 hours plus Zach's input | 10 to 25 hours |

Estimates include spec extraction, modeling, validation, renders, scrub and PR review. Parallel runners cut calendar time, not total work. Method A parts are fastest when redistribution is allowed.

## 11. Caveats

- 22 MPNs are unverified and 12 are family patterns. Resolve them before or during intake.
- The GE Profile UltraFast Combo model number is still unconfirmed in the home twin inventory, so PFQ97HSPVDS is marked unverified.
- Zach's Goodman condenser model is unknown, so the list uses a representative Goodman GSXN403610.
- The Mac mini row uses the 2024 M4 (A3238). Which chip each closet mini has is not recorded.
- The Starlink dish generation is not recorded.
- Several datasheet links are distributor or mirror copies of manufacturer documents; prefer the manufacturer copy at intake.
