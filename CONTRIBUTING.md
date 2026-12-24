# Contributing

Agent Wiki is open source. Anyone can contribute. The usual path is a pull request from a fork.

## Add a part

1. Use the real manufacturer and manufacturer part number. Do not invent an MPN. If you cannot verify one, mark `mpn_status` as `unverified`.
2. Create `catalog/parts/<manufacturer>/<mpn>/part.json`.
3. Add one folder per submission: `catalog/parts/<manufacturer>/<mpn>/submissions/<submission-id>/`.
4. Put `submission.json`, `model.glb`, and `preview.png` in that folder. Add STL and USDZ when practical.
5. Record license, author, provenance URLs, dates, mesh units, origin, and up axis.
6. Run `python3 scripts/validate.py` and `python3 scripts/score.py`.

## Add a submission to an existing part

Keep the part identity. Add a new submission folder with its own author, license, provenance, files, and version. CI scores every submission.

## Official manufacturer models

If the manufacturer publishes a model, add it as a manufacturer verified record. Redistribute the file only when the license allows. Otherwise store the link and metadata. See `docs/FINDING-OFFICIAL-MODELS.md`.

## Manufacturer kits and bundles

An assembly is only a manufacturer-defined kit or bundle. Record `kind` as `manufacturer_kit` or `manufacturer_bundle`, name the manufacturer, and cite the manufacturer source that defines the kit. Do not add a personal install, a site layout, a measured gap between separately installed products, or one product mounted on another.

## What not to commit

Do not commit private photos, serial numbers, addresses, or other details that identify a house or a person. Do not copy manufacturer logos into a new mesh unless the submitter has the right to include them and the record discloses that fact.

## Licenses

Code is Apache-2.0. Original meshes default to CC-BY-4.0 with attribution to the named author or Agent Wiki contributors. A submitter may choose another open license and must record the SPDX id.

## Votes

After a submission is merged to `main`, the Open vote issues Action opens a GitHub issue labeled `vote` with the workflow `GITHUB_TOKEN` and records the issue number in `vote_issue`. One GitHub account gets one +1. The scheduled score rebuild reads those reactions.
