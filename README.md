# Agent Wiki

Agent Wiki is an open, agent-first shelf of dimensioned 3D models of specific real products. An agent can fetch a GLB and the millimeter record instead of remodeling the same charger, appliance, battery, or fixture.

The site name lives in `config/site.json`.

## What is in the repo

- `catalog/parts/<manufacturer>/<mpn>/` holds the part record and one folder per submission.
- `catalog/assemblies/<slug>/` holds manufacturer-defined kits or bundles. Personal installs are not catalog records.
- `schema/` holds the JSON schemas. Scan `meta.json` files follow `schema/submission.schema.json`. Catalog mesh records follow `schema/catalog-submission.schema.json`.
- `submissions/<part-slug>/<submission-id>/` holds scan submissions that arrive as pull requests.
- `data/points.json` is the scan points ledger. Points are bragging rights only.
- `scripts/validate.py` checks manifests, mesh scale, and the published quality bar.
- `scripts/test_published.py` checks published meshes, spec envelopes, and committed preview renders.
- `scripts/smoke_site.py` checks the built or deployed site, including part pages and agent endpoints.
- Draft parts stay in `catalog/` and are omitted from the public site until they graduate.
- `scripts/score.py` publishes the open score.
- `scripts/fetch_votes.py` reads +1 reactions from each submission vote issue.
- `scripts/open_vote_issues.py` opens a vote issue after a submission is merged.
- `scripts/build_site.py` writes the static site to `dist/`.
- `mcp/server.py` is a read-only MCP server with `search_objects` and `get_object`.

## Run

```
python3 -m pip install trimesh jsonschema numpy
python3 scripts/validate.py
python3 scripts/test_published.py
python3 scripts/build_site.py
python3 scripts/smoke_site.py --dist dist
python3 -m http.server 4173 --bind 127.0.0.1 --directory dist
```

The public site is https://agentwiki.zachpippin.com. GitHub Pages serves the static build from the repository root on that domain.

MCP:

```
python3 mcp/server.py
```

The MCP server is a local stdio process. It is not hosted on the public site. Clone the repository and run `python3 mcp/server.py`.

## Agent endpoints

These paths are served from https://agentwiki.zachpippin.com.

- `/parts/<manufacturer>/<mpn>`
- `/parts/<manufacturer>/<mpn>.json`
- `/parts/<manufacturer>/<mpn>.md`
- `/api/index.json`
- `/api/lookup.json`
- `/api/leaderboard.json`
- `/api/wanted.json`
- `/api/rules.json`
- `/leaderboard`
- `/wanted`
- `/docs/scoring`
- `/llms.txt`
- `/llms-full.txt`

## Seed records

The catalog holds the top 100 seed list in `docs/seeds/top100-seeds.csv`.

The first four parts each have a procedural submission and a datasheet-traced submission:

- Tesla Universal Wall Connector, family MPN `1734412-02-X`
- Ufixed UEVST-05 pedestal
- Tesla Powerwall 3, family `1707000-xx-y`
- Tesla Powerwall 3 Expansion, family `1807000-xx-y`

The other 96 parts have one first-version submission. Adafruit `4884`, `2652`, and `64` redistribute MIT CAD from Adafruit CAD Parts. Other new parts are envelope meshes. Method C parts are marked low confidence. See `docs/FINDING-OFFICIAL-MODELS.md`.

## Licenses

Code is Apache-2.0. Original meshes default to CC-BY-4.0. Product names are used only to identify the real parts. Catalog models are unofficial unless marked manufacturer verified.
