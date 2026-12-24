# Scoring

Every catalog submission is scored by `scripts/score.py`. The formula is public.

Scan submissions use a separate quality score and points award. See `docs/SCAN-SCORING.md` and the site page `/docs/scoring`. Points are bragging rights only.

## Automated score, 0 to 100

| Weight | Check |
| --- | --- |
| 35 | Dimension accuracy |
| 15 | Scale and unit sanity |
| 15 | Mesh validity |
| 10 | Triangle count and file size |
| 15 | Provenance completeness |
| 10 | Metadata completeness |

Dimension accuracy compares the mesh bounding box with the submission's declared bounding box when one is present. If the submission also declares a body box, that body box is compared with the part envelope. If a manufacturer verified model exists, community submissions are compared with that model instead.

Scale sanity expects a meter-scale mesh. A file whose longest edge looks like millimeters is marked down.

Mesh validity rewards a loadable mesh, consistent winding, and watertight geometry.

The budget check marks down empty files, extremely small meshes, meshes over 250,000 triangles, and GLB files over 15 MB. A submission may keep a full file and publish a lighter viewer LOD.

## Rank

Manufacturer verified models rank above community submissions:

```
rank = 1000 + automated_score
```

Community rank:

```
vote_score = 100 * votes / (votes + 5)
rank = 0.75 * automated_score + 0.25 * vote_score
```

The `+ 5` prior keeps a handful of votes from overwhelming the automated score.

## Votes

Each submission records its GitHub vote issue in `vote_issue`. A `+1` reaction counts as one vote. GitHub allows one reaction of a given type per account. `scripts/fetch_votes.py` reads those reactions. The scheduled Action writes `catalog/votes.json` and rebuilds scores. When a new submission lands on `main`, the Open vote issues Action creates the issue and writes the number back into the submission record.

## Best pick

The best submission is the highest rank. The API returns that submission by default and also lists every submission.

## Optimize hook

`scripts/optimize.py` is the later merge or improve step. v1 records the current best submission and changes no mesh.
