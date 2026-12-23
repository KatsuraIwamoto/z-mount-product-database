# Z Mount Product Database

This repository maintains two Nikon Z datasets. `lenses` covers lenses and related
optical products. `adapters` covers mount-conversion adapters.

## Start here

Read the [project skill](.agents/skills/z-mount-product-database/SKILL.md) and follow
the sections that apply to the request. Respect any scope the user has already set.

- Answer questions, propose changes, and review work without editing files unless
  the user also requests changes. Use the existing record for questions about its values.
- If asked to compare a recorded value with a source, report whether they agree.
  Leave files unchanged unless the user requested an update, even if you find a
  discrepancy such as a weight that differs from the manufacturer's specification.
- When asked to research a product or investigate it again, record the findings in
  the research result JSON, update the canonical record and related files as needed,
  regenerate outputs, and run checks. This also applies to research on a single
  field, such as a lens's weight. If the user asks for findings only or rules out
  edits, report the evidence and proposed changes without modifying files.
  Follow the [deferral procedure](docs/en/research.md#unknown-required-specs) only
  when the product meets the inclusion criteria and the schema cannot represent
  an unknown required specification.

Schemas and executable validation define the data contracts and cross-file constraints.
The linked project documentation defines editorial and engineering rules. Use either
`docs/ja/` (the primary edition) or `docs/en/` (its AI translation) for routine reading.
If guidance conflicts, check the primary document and the relevant schema or validator.
Report any unresolved conflict. Never bypass validation to match prose.

## Repository files

Paths are relative to the repository root. Replace `<dataset>` with `lenses` or `adapters`.

- Canonical records: `data/records/<dataset>/<brand-id>/<id>.json`
- Research results: `research/results/<dataset>/<brand-directory>/<result-id>.json`.
  Use `subject.brandId` for the directory, or `unattributed` when it is `null`.
- Registries: `data/product-manufacturer-brand-registry.json` and `data/mount-system-registry.json`
- Versions: `config/versions.json`
- Public schemas: `schemas/{shared,lenses,adapters}/`
- Registry-only schemas: `schemas/internal/`

The three distributions in `dist/` and the product list `PRODUCTS.md` are generated and
committed. Edit the inputs and regenerate the files. Never edit the outputs by hand.

## Rules for all changes

- Preserve supported facts and published names. Never guess missing facts or silently
  resolve conflicts. State what remains uncertain. Automated checks verify structure
  and consistency. You must verify that accepted evidence supports each claim.
- Identify a product by `(namespace, id)`. Lens Full and Lens Light share the `lenses`
  namespace. Use record fields for facts and display text. Never infer them from an ID.
- You may correct an ID before its first appearance in an official GitHub Release asset.
  From then on, never rename, reassign, or reuse a product key or a manufacturer, brand,
  or mount-system ID. Products may leave the dataset. Restore the original key if the
  same product returns.
- For a merge, split, removal, or change of namespace, list the old keys and their
  replacements in the release notes. Say explicitly when there is no replacement.
  Add a general ID history or central ID registry only if an exceptional change or a
  concrete automation need requires it.
- Keep published versioned schema URLs and contents intact. Use a new `schemaVersion`
  for contract changes and keep previous versions available.
- Write schemas and data narratives in English. Follow the
  [language and pairing rules](docs/en/development.md#documentation-maintenance) for documents.

## After editing

Use uv 0.14.0 or later and the Python version in `.python-version`. Use `--locked` for
routine runs and syncs. Keep `uv.lock` in Git. When dependencies change, run `uv lock`
and review the lockfile diff.

Run the [change workflow](docs/en/development.md#workflow) from the repository root.

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

Review the generated diff for unintended changes. Before running `check.py`,
[update affected distribution examples](docs/en/development.md#distribution-examples)
by hand in both documentation editions.

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

Fix failures caused by the change and rerun the workflow. Report the changes, check
results, any checks you could not run, and unresolved questions or blockers.
