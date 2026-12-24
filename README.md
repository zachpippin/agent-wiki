# Agent Wiki

Agent Wiki is an open, agent-first shelf of dimensioned 3D models of specific real products. An agent can fetch a GLB and the millimeter record instead of remodeling the same charger, appliance, battery, or fixture.

The site name lives in `config/site.json`.

## What is in the repo

- `catalog/parts/<manufacturer>/<mpn>/` holds the part record and one folder per submission.
- `catalog/assemblies/<slug>/` holds assemblies that reference two or more parts.
- `schema/` holds the JSON schemas.
- `scripts/validate.py` checks manifests and mesh scale.
- `scripts/score.py` publishes the open score.
- `scripts/fetch_votes.py` reads +1 reactions from each submission vote issue.
- `scripts/open_vote_issues.py` opens a vote issue after a submission is merged.
- `scripts/build_site.py` writes the static site to `dist/`.
- `mcp/server.py` is a read-only MCP server with `search_objects` and `get_object`.

## Run

```
python3 -m pip install trimesh jsonschema numpy
python3 scripts/validate.py
python3 scripts/build_site.py
python3 -m http.server 4173 --bind 127.0.0.1 --directory dist
```

MCP:

```
python3 mcp/server.py
```

## Agent endpoints

- `/parts/<manufacturer>/<mpn>`
- `/parts/<manufacturer>/<mpn>.json`
- `/parts/<manufacturer>/<mpn>.md`
- `/api/index.json`
- `/api/lookup.json`
- `/llms.txt`
- `/llms-full.txt`

## Seed records

- Tesla Universal Wall Connector, family MPN `1734412-02-X`
- Ufixed UEVST-05 pedestal
- Assembly of those two parts
- Tesla Powerwall 3, family `1707000-xx-y`
- Tesla Powerwall 3 Expansion, family `1807000-xx-y`
- Assembly of the Powerwall 3 and Expansion

Each part has a procedural submission and a datasheet-traced submission. No official manufacturer CAD was found for either seed. See `docs/FINDING-OFFICIAL-MODELS.md`.

## Licenses

Code is Apache-2.0. Original meshes default to CC-BY-4.0. Product names are used only to identify the real parts. Catalog models are unofficial unless marked manufacturer verified.
