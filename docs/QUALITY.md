# Published quality bar

A part starts as `draft`. Draft meshes can stay in the repository while they are still envelope studies. The public site lists a part only after `status` is `published`.

A part may graduate from draft to published only when at least one submission clears this bar:

- The GLB loads and the preview PNG exists.
- The mesh has at least 400 faces.
- The mesh uses at least 2 distinct material colors, or at least 3 separate mesh objects.
- The mesh is not a plain axis-aligned box. A single box has 12 faces and fills its bounding box.

The bar is checked by `scripts/validate.py`. Face count and materials are a floor, not a substitute for form. A published model still needs the real silhouette, fillets, ports, vents, connectors, buttons, mounting holes, and plausible colors, with no manufacturer logo or wordmark.

The Tesla Universal Wall Connector procedural submission is the visual reference for that form.

Published parts also go through `scripts/test_published.py`: mesh validity, bounding box against the spec within tolerance, and a committed preview render. After each Pages deploy, `scripts/smoke_site.py` checks the live pages and agent endpoints. Model problems are reported from the part page as GitHub issues labeled `model-feedback`.
