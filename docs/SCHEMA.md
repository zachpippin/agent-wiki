# Schema

Part records live at `catalog/parts/<manufacturer>/<mpn>/part.json` and follow `schema/part.schema.json`.

Each part has `status` of `draft` or `published`. Draft parts stay in the repository. The public site, `/api/index.json`, `/api/lookup.json`, and `llms.txt` list published parts only. A part graduates to published only when at least one submission clears the quality bar in `docs/QUALITY.md`.

Catalog submission records live beside the mesh files and follow `schema/catalog-submission.schema.json`.

Scan submissions live at `submissions/<part-slug>/<submission-id>/` and follow `schema/submission.schema.json`. See `docs/SUBMISSIONS.md`.

Assemblies live at `catalog/assemblies/<slug>/assembly.json` and follow `schema/assembly.schema.json`. An assembly is a manufacturer-defined kit or bundle. `kind` is `manufacturer_kit` or `manufacturer_bundle`, and `manufacturer.source_url` cites the manufacturer page that defines the kit. Personal installs, site layouts, and one product mounted on another are not assemblies.

A part may list `compatible_products` as generic compatibility, without describing a specific install.

When Tesla publishes only a pattern, the part identity is that family. `part_family.pattern` records values such as `1707000-xx-y`. Specific revisions stay in `variants` or `related_mpns`, and unverified revisions are marked unverified.

Mesh facing is documented per submission. Catalog meshes are meters and Y-up. Some fronts face +Z and some face -Z.

Published JSON includes:

- dimensions in mm and inches
- bounding box
- mesh origin, up axis, and units
- mounting points when known
- materials
- file hashes
- license SPDX id
- provenance with source URLs and dates
- accuracy notes
- author and version
- score and vote counts
- vote issue number and URL

Lookup by MPN or GTIN is published at `/api/lookup.json`.
