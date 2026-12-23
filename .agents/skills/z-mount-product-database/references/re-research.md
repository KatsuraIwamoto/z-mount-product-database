# Re-research of existing products and candidates

Start with the existing research result and any matching canonical record.
Apply the priorities below only to the requested products and fields. For a
report-only request, follow the [research workflow](research-workflow.md) and
describe proposed changes without editing files or running the change workflow.

## Priorities

For the requested products, start with `needs-review` inclusion decisions and existing
`unresolved` questions. Check their recorded sources and targeted new official evidence
for the question at issue. Leave a question open when the available evidence cannot
resolve it. Avoid repeating a search without a new lead.

Then check recorded values and links, using existing sources first. Compare numbers,
units, measurement conditions, product names, model numbers, and URL destinations.
For a product-wide recheck, repeat the [official page and image review](web-review.md#inspect-the-official-product-pages-on-the-first-pass)
even if the recorded text still matches. For a targeted correction, check the
sections and images that could affect the requested fields. A weight correction,
for example, requires checking illustrated specifications, but does not require
a new exterior survey. Apply the [coverage rules](image-review.md) when examining
exterior components.

Evaluate new facts encountered during these checks for the exact product, generation,
mount, and sales configuration. When editing, add supported facts within scope if
the current schema can represent them. Expand investigation only as needed to resolve a
specific discrepancy, broken link, identity mismatch, or concrete new lead. Do not search
every `null` field or repeat brand-wide discovery without an explicit broader request.

## Preserve what remains supported

An inaccessible source, a changed layout, or omission from a new photograph does not by
itself invalidate an existing fact. Keep supported values and material sources. Report
what could not be rechecked. Reassess a value when new evidence calls its original
support into question. Apply the normal value
states and use [human review](image-review.md#escalate-the-uncertain-finding-not-the-whole-task)
when material ambiguity remains. Do not remove an existing question just because the
current pass did not investigate it.

Use `needs-review` when the inclusion decision remains unresolved, even if a required
specification is unknown. [Defer the update](../../../../docs/en/research.md#unknown-required-specs)
only when the product meets the inclusion criteria and the schema cannot represent
an unknown required specification. In that case, leave both records and `reviewedOn`
unchanged and report the specific question for human review.

## Review date and completion

Apply the existing `reviewedOn` rules in
[Research results](../../../../docs/en/research.md). Update it only to the actual date
when the current decision and affected sources were rechecked. A changed `checked` list,
a failed retrieval, or a mechanical URL edit alone does not justify advancing the date.
For a targeted review, make clear which fields and sources you actually checked.

In the final report, distinguish the scope checked, resolved and remaining questions,
new facts, corrections or removals, and sources that could not be accessed. Keep workflow
logs and source comparisons out of research notes. Address concrete leads within
scope and document remaining uncertainties. After edits, run the repository checks.

For multi-product work, review one product at a time. If the work ends
before all requested products are reviewed, distinguish completed, partially reviewed,
and not-started products in the final report, with remaining work for partial reviews.
Use these progress categories only in the report. Keep inclusion decisions separate.
Do not advance `reviewedOn` for untouched products or incomplete rechecks.
Continue with the remaining products even if a particular question stays open.
