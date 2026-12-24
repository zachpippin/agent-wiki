# Scan submissions

This is the shared contract for Agent Wiki scan submissions. The website CI and the iPhone scanning app both use it. Catalog mesh records that already live under `catalog/parts/` follow `schema/catalog-submission.schema.json`. Scan folders follow this document and `schema/submission.schema.json`.

## Folder layout

A submission arrives as a pull request and lives at:

```
submissions/<part-slug>/<submission-id>/
  meta.json
  model.usdz
  model.glb
  photos/
    nameplate.jpg
    ...
```

`part-slug` is a lowercase slug for the manufacturer and part number, for example `tesla-1734412-02-x` or `raspberry-pi-sc1631`. `submission-id` is a unique id for this capture, using lowercase letters, digits, dots, underscores, or hyphens.

At least one of `model.usdz` or `model.glb` is required. Both may be present. `photos/` must contain at least one photo of the product nameplate or label that shows the part number. Name that file `photos/nameplate.jpg`, or set `nameplate_photo` in `meta.json` to the path under `photos/`.

Do not commit serial numbers, addresses, faces, or other details that identify a house or a person. Crop or avoid those details in the photos.

## meta.json

`meta.json` must validate against `schema/submission.schema.json`.

| Field | Meaning |
| --- | --- |
| `part_number` | Manufacturer part number from the nameplate or label |
| `manufacturer` | Single manufacturer of this product |
| `contributor_github` | GitHub username of the contributor |
| `device` | Capture device |
| `capture_method` | `object_capture`, `lidar`, `photogrammetry`, or `cad` |
| `measured_dims_mm` | `{ "w", "h", "d" }` measured width, height, and depth in millimeters |
| `created_at` | ISO 8601 capture time |
| `license` | Must be `CC-BY-4.0` |
| `sha256` | SHA-256 of the primary model file |

The primary model file is `model.glb` when that file is present, otherwise `model.usdz`. CI recomputes the hash and rejects a mismatch.

Optional fields: `nameplate_photo`, `notes`.

## What CI checks

1. `meta.json` matches the schema.
2. Required files exist and the model loads.
3. The declared `sha256` matches the primary model, and the hash is not already used by another scan or catalog mesh.
4. Real-world scale: mesh extents and `measured_dims_mm` are compared with datasheet dimensions when the catalog already knows them.
5. Detail metrics: geometry density within a budget, texture resolution, and completeness or holes.
6. Comparison against the current best scan and against a manufacturer-verified model when one exists.
7. Single manufacturer product only. Personal install setups, site layouts, and one product mounted on another are rejected.

CI posts a score and a points award with a transparent breakdown on the pull request.

## Points

Points are bragging rights only. There is no money, prize, or payout.

- A new unique part number that nobody has modeled yet can earn a new-part award.
- A better, higher-detail scan of an existing part can earn an improvement award only when it beats the current best.

Points stay pending until a maintainer merges the pull request and community votes do not flag the scan. See `docs/SCAN-SCORING.md`.

## Catalog models

Existing catalog submissions under `catalog/parts/<manufacturer>/<mpn>/submissions/` are a separate record type. They keep `submission.json`, `model.glb`, and `preview.png`. A scan does not replace that catalog path until a maintainer promotes it.
