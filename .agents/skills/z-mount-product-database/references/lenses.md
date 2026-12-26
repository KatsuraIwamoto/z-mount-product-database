# Lens research

Use this guide with the [research workflow](research-workflow.md) for lenses,
teleconverters, pinholes, and their eligible adapter configurations.

## Paths and schemas

- Research result: `research/results/lenses/<brand-directory>/<result-id>.json`
- Canonical record: `data/records/lenses/<brand-id>/<product-id>.json`
- [Research schema](../../../../schemas/lenses/research-result.schema.json)
- [Canonical schema](../../../../schemas/lenses/product-record.schema.json)

## Configuration and field mapping

- A manufacturer's interchangeable rear mount can establish a directly attachable
  Nikon Z configuration. Apply the inclusion rules to supplied or dedicated
  adapters. Broad system and third-party adapters do not establish lens eligibility.
- Specifications from another mount may support optical facts only when official
  evidence establishes the same marketed lens and optical design. Dimensions, weight,
  controls, connections, firmware, accessories, and variants need Nikon Z evidence.
- Use `metadataTransmission` for data carried through mount contacts and the separate
  `electronicServices` block for product-side connections and firmware services.
  Confirmed absence of contacts does not rule out direct USB or dock services.
- Keep applicable zoom, external-length, and retractable-storage fields even when
  their values are unknown. Use the current schema to distinguish applicability from
  missing evidence. Prime lenses omit `lens.zoom`.
- Apply the [in-lens stabilization criteria](../../../../docs/en/research.md#lens-stabilization)
  before leaving `lens.stabilization` unknown. If the sources omit the feature
  and both criteria are met after the required checks, record `{ "present": false }`.
  Distinguish in-body stabilization from in-lens stabilization.
- Put tripod components in the shared tripod-support structure, not `accessories`.

## Measurements and visual evidence

- Preserve published measurement conditions. Set `approximate: true` when an
  official source gives approximate dimensions or weights. Follow the
  [conversion and rounding rules](../../../../docs/en/value-rules.md#numbers-and-conditions)
  for angles, ratios, and weights.
- Accepted photographs can show controls, interfaces, variants, external components,
  and markings. An attached accessory alone does not establish what the package includes.
  To confirm the absence of tripod support, check the entire relevant exterior.
  Confirm focus or zoom movement through a mechanism description, a manual, or
  accepted images or video that show the change in position.
- Distinguish a normal diaphragm and aperture range from fixed openings, removable
  aperture disks, texture apertures, and effect inserts. Use fields that preserve
  their published roles.
- If a format, variant, or measurement condition cannot be represented faithfully,
  leave the fact unresolved and report the schema limitation. Do not force it into
  a broader value such as `other` merely to retain a number.
- A distance from the product front to the sensor plane, film plane, or flange is
  not automatically physical lens length. Use `lengthMm` only for published lens
  length or when its measurement basis can be preserved faithfully.
- Preserve the scope and strength of protection claims. A coating on one component
  does not establish product-wide protection. Water resistance does not mean waterproofing.
