# Scan scoring

Scan submissions are scored by `scripts/verify_submission.py`. The formula is public. Catalog rank scoring for existing shelf models stays in `docs/SCORING.md`.

Points are bragging rights only. Agent Wiki does not offer money, prizes, or payouts.

## Quality score, 0 to 100

| Weight | Check |
| --- | --- |
| 25 | Real-world scale against datasheet dimensions when known, otherwise against `measured_dims_mm` |
| 20 | Geometry density within the face and file budget |
| 15 | Texture resolution |
| 20 | Completeness: loadable mesh, winding, watertight preference, hole and boundary edges |
| 10 | Evidence: nameplate photo and complete metadata |
| 10 | Comparison with the current best scan and with a manufacturer-verified model when one exists |

A submission that fails a hard check scores 0 and earns 0 points. Hard checks are schema failure, missing model, missing nameplate photo, hash mismatch, duplicate hash, unloadable mesh, and a personal install setup.

## Points award

New unique part number, not yet in the catalog and not yet scanned:

```
points = 100 + round(quality_score / 2)
```

That award is between 100 and 150.

Existing part, including a hidden draft part: the scan must beat the current best scan quality. If no scan exists yet, it must beat the catalog model detail score.

```
points = min(80, 20 + round((quality_score - current_best) * 1.5))
```

If the scan does not beat the current best, the award is 0.

If a manufacturer-verified model exists and the scan does not beat that model on scale and detail, the award is 0 and the scan does not take the crown.

## Human verification

CI can propose points. Points finalize only after:

1. A maintainer merges the pull request.
2. Community votes do not flag the scan.

A vote issue labeled `flagged`, or a vote issue with more thumbs-down than thumbs-up, withholds the award. Pending awards stay visible on the contributor page and do not count on the leaderboard.

## Ledger

`data/points.json` is the points ledger. `scripts/update_points.py` rebuilds it from merged submissions and vote flags.

## Agent endpoints

- `/api/leaderboard.json`
- `/api/wanted.json`
- `/api/rules.json`
- `/docs/scoring`
