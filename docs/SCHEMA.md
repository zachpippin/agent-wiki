# Schema

Part records live at `catalog/parts/<manufacturer>/<mpn>/part.json` and follow `schema/part.schema.json`.

Submission records live beside the mesh files and follow `schema/submission.schema.json`.

Assemblies live at `catalog/assemblies/<slug>/assembly.json` and follow `schema/assembly.schema.json`. An assembly references two or more part ids.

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

Lookup by MPN or GTIN is published at `/api/lookup.json`.
