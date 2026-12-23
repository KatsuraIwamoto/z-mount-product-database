# Product research workflow

Follow the scope in [AGENTS.md](../../../../AGENTS.md#start-here). For a report-only
request, check the evidence and describe any proposed changes without editing files
or running the change workflow. Do not redesign schemas or publish a release
unless the user explicitly requests that work.

## Identify the candidate

- Search both research results and canonical records before assigning an ID.
  Check the manufacturer, brand, and mount registries when resolving identities.
  For an existing candidate, follow the [re-research procedure](re-research.md)
  within the requested scope.
- Apply the [inclusion criteria](../../../../docs/en/overview.md) to the exact
  product, generation, mount, and sales configuration. A development announcement
  alone does not confirm release. A past release does not establish current availability.

## Check the evidence

- Follow the [research steps](../../../../docs/en/research.md#check-product-sources)
  and [source rules](../../../../docs/en/research.md#record-sources). On the first
  pass, [inspect the official product pages and images](web-review.md#inspect-the-official-product-pages-on-the-first-pass)
  even if the text appears complete. Check the relevant official documents and
  follow up on gaps with authorized distributors.
- If any requested fact or view remains missing, you must
  [check the listed major retailers](web-review.md#check-retailers-for-missing-evidence)
  before concluding that the evidence is unavailable. Verify each claim against
  the source itself, including the reason for excluding a product.
- Treat a USB connection, firmware update support, and a published firmware update
  as separate facts. Confirm publication with an official update file or release entry.
  Failure to find one does not establish that none exists.
- Follow concrete leads until the requested questions are resolved or no relevant
  accepted source remains to check. Avoid repeating searches without a new lead.
  Report access barriers, conflicting evidence, and schema limitations. Stay within
  the requested products and fields.

## Record the findings

Keep one research result per candidate. Follow the
[decision rules](../../../../docs/en/research.md#three-inclusion-decisions).

| Decision | What to record |
| --- | --- |
| `included` | Cite supporting evidence. Match the result ID, `decision.recordId`, and canonical ID. Keep the manufacturer, brand, and product name consistent across both records. |
| `excluded` | State the failed criterion in `decision.reason` and cite supporting evidence. |
| `needs-review` | Ask at least one specific inclusion question in `unresolved`. Use `sources: []` only if no source can be recorded. |

Only `included` results have a canonical record and `decision.recordId`.

- Apply the [value rules](../../../../docs/en/value-rules.md) to all canonical fields,
  including the [official name rules](../../../../docs/en/value-rules.md#official-names)
  for `officialName`.
- Decide inclusion first. If inclusion is uncertain, use `needs-review` even if a
  required specification is unknown. For a product that meets the inclusion criteria,
  keep `included` and record the question in `unresolved` when the schema allows the
  unknown value. If the schema cannot represent an unknown required specification
  for that eligible product, [defer both records and request human review](../../../../docs/en/research.md#unknown-required-specs).
  Continue with the other products.
- Retain each material source. Record the field groups actually checked in `checked`
  and inclusion checks without a corresponding field in `decisionChecks`. Cover
  confirmed negatives and empty collections. For `officialProductPages`, coverage
  applies only to [retained URLs](web-review.md#verify-the-destination-before-recording-a-url).
  Keep search logs and source comparisons out of the data.
- Recheck the decision and affected sources when a value or its evidence coverage
  changes. Set `reviewedOn` to the actual review date. If it is later than `dataVersion`,
  temporarily set `dataVersion` in `config/versions.json` to the latest `reviewedOn`
  across both datasets, formatted as `YYYY.MM.DD`. Follow the
  [date rules](../../../../docs/en/contribute.md#last-reviewed-date-and-data-version)
  for releases.

## Verify and report

Run the [repository checks](../../../../AGENTS.md#after-editing) after edits.
After reviewing the generated diff and before running `check.py`, update any affected
[distribution examples](../../../../docs/en/development.md#distribution-examples)
in both languages by hand.
Compare the final diff with the state before the investigation. Call out values changed to
`null`, removed facts or official URLs, and added or removed research notes.
Report the scope checked, established facts, remaining gaps, and check results.
Mention any images or sections you could not inspect and, when a retailer check
was required, what it established or why it was inconclusive.
A complete investigation may leave questions open.
