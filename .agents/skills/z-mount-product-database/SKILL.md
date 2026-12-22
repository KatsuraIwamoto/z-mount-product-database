---
name: z-mount-product-database
description: Use for work in the Z Mount Product Database repository, including Nikon Z product research, inclusion decisions, data edits, code reviews and changes, schemas, releases, documentation, and agent instructions.
---

# Z Mount Product Database

Read the repository's [AGENTS.md](../../../AGENTS.md) if you have not already done so.
Use only the sections and references that apply to the request. Combine them when
a change spans several areas.

## Product research and data changes

Use the [research workflow](references/research-workflow.md) for new products,
corrections, inclusion decisions, and rechecks. Select the relevant dataset for each
candidate. Consult the current schema and field reference for the fields you need.

| Product or task | Read |
| --- | --- |
| Lenses, teleconverters, pinholes, and supplied or product-specific adapter configurations | [Lens research](references/lenses.md) and [lens fields](../../../docs/en/lens-field-reference.md) |
| Independently marketed mount-conversion adapters | [Adapter research](references/adapters.md) and [adapter fields](../../../docs/en/adapter-field-reference.md) |
| Existing product or candidate | [Re-research](references/re-research.md) |
| Product research and rechecks, starting with the first visit to the official site | [Website verification](references/web-review.md) and [image inspection](references/image-review.md) |
| Product names, model numbers, or URLs | [Website verification](references/web-review.md) |
| Ambiguous evidence or a finding that may need human review | [Uncertain findings](references/image-review.md#escalate-the-uncertain-finding-not-the-whole-task) |
| Product keys, names in registries, or registry IDs | [Data model](../../../docs/en/data-model.md), including [registry usage and retention](../../../docs/en/data-model.md#shared-registries) |

## Code, schemas, and releases

- For code changes and reviews, use the [coding guidelines](references/coding.md)
  and inspect the affected tests.
- For Z Product Compare, check the [review server, standalone view, and browser
  extension](../../../docs/en/development.md#z-product-compare) as applicable.
- For generation, validation, schemas, or releases, check the affected contracts
  and tests against the [generation and release rules](../../../docs/en/development.md#generation-and-release).
- For schema changes, follow the [schema update procedure](../../../docs/en/development.md#change-a-json-schema)
  and [versioning rules](../../../docs/en/use-data.md#schema-versioning).

## Documentation, instructions, and pull requests

- For documentation or instructions, follow [documentation maintenance](../../../docs/en/development.md#documentation-maintenance).
  Keep policy in the document that defines it. Link to it from workflows.
  Check Markdown links relative to the containing file and repository paths
  relative to the repository root.
- For a contributor's first pull request, check the [setup and baseline steps](../../../CONTRIBUTING.md#your-first-pull-request)
  before editing.
- When preparing a pull request, use the [repository template](../../../.github/pull_request_template.md).
  Mark only verified items. For paired documents, a person must confirm that both
  editions agree. Leave personal declarations unchecked unless the contributor
  has confirmed them for this contribution.
