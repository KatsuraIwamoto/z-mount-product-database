# Image inspection and uncertain findings

Use this reference for product research, rechecks, and ambiguous findings.
Apply the [source rules](../../../../docs/en/research.md#record-sources) and
[value rules](../../../../docs/en/value-rules.md).

## Inspect the images

For new products and product-wide rechecks, inspect every distinct product image
on the official pages on the first pass. Include photos, diagrams, specification
tables, and text embedded in graphics. Skip only exact duplicates and unrelated
decoration. For a targeted recheck, inspect all images that could bear on the
requested fields. A thumbnail, caption, search snippet, alt text, or OCR output
alone cannot establish a fact.

Open images at a resolution that makes the details legible. For a long graphic,
enlarge it and read it in sections from top to bottom, including small print.
Check labels, digits, units, symbols, and footnotes against the original image.
Follow the same procedure for Chinese-language graphics and other language editions.
If a detail is still unclear, seek another accepted source and report any gap.

Distinguish a published specification printed in an official graphic from a visual
estimate. A labeled dimension drawing can establish a measurement. The proportions
of a photograph cannot.

## Inspect what the claim requires

Establish the product, generation, mount, and sales configuration before combining views.
A mount selector or shared gallery is not proof that every image shows the selected mount.

When inspecting exterior components, check the top, bottom, left, and right sides
relative to the product. Add front, rear, or covered-area views as needed. Repeated
angles, crops, reflections, and occlusions do not resolve missing coverage. If a
view is missing, you can still record a clearly visible component. Images alone
cannot establish absence in unseen areas. Report any remaining blind spots that
affect a conclusion. Keep inspection logs out of the data.

Separate a visible part from its movement and function. A grooved ring may be decorative.
A seam need not be a movable or detachable joint. Seek official control diagrams or
operating instructions, or accepted views showing the relevant action and its result.
Rotation alone does not establish aperture or focus control. Apply the same distinction
to removable hoods, rotating tripod collars, switches, connectors, and fixed covers.
A photograph of an accessory attached to the product does not establish package contents.

## Escalate the uncertain finding, not the whole task

Flag a finding for human review when accepted evidence still permits materially different
interpretations after a focused check. Typical cases include:

- Conflicting product, generation, mount, or sales-configuration identification.
- Uncertain control function, movement, detachability, or absence due to blind spots.
- Illegible markings or unclear measurement conditions, units, or included components.
- Conflicting published specifications or an unclear product-versus-variant boundary.
- Proposed removal of an established fact, source, or official URL, or replacement with
  `null`, when the underlying evidence is still ambiguous.

In the user-facing report, identify the product and field, link the relevant evidence,
explain what remains uncertain, and state the specific question to resolve. Keep source
comparisons and review rationale out of canonical notes and source notes. Use neutral,
actionable `unresolved` questions in research results. Continue work on other products
and fields while the question remains open.

Use `needs-review` for an unresolved inclusion decision, not as a generic flag for every
unknown specification. If inclusion is established, retain `included` and represent the
unknown field using the schema's value states, with an `unresolved` question. Do not
invent a control type to fill an array, use `[]` for an unchecked collection, or delete
supported facts merely because new photographs omit them. If the schema cannot express
a partially known finding, leave the affected value unestablished and report the limit.
Human judgment alone cannot establish a fact without accepted evidence.
