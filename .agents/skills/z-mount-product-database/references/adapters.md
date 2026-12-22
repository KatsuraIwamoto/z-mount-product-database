# Adapter research

Use this guide with the [research workflow](research-workflow.md) for independently
marketed mount-conversion adapters.

## Paths and schemas

- Research result: `research/results/adapters/<brand-directory>/<result-id>.json`
- Canonical record: `data/records/adapters/<brand-id>/<adapter-id>.json`
- [Research schema](../../../../schemas/adapters/research-result.schema.json)
- [Canonical schema](../../../../schemas/adapters/adapter-record.schema.json)

## Evidence and field mapping

- Selectable mount combinations belong in `identity.variants` when they are options
  of the same marketed product. Resolve each configuration's `variantId`.
- If a published retention or rear-protrusion property cannot be tied to a specific
  mount configuration, keep that configuration's value unresolved.
- An accepted photograph can establish visible mount faces, contacts, labels,
  external mechanisms, tripod support, and an unobstructed optical path for the exact
  configuration. To establish absence from images alone, check the entire relevant area.
  Appearance does not establish materials, measurements, movement ranges, hidden
  construction, or electronic capabilities.
- Apply the [adapter contact rule](../../../../docs/en/research.md#adapter-electronic-contacts)
  to `electronics.electronicContacts` only. When images are incomplete, check for
  contact-dependent functions even if the specifications do not mention contacts.
  When contacts are absent, apply the schema's required negative values for the other
  seven fields in `electronics`. Check `electronicServices` independently.
- Use `conversionOptics` for optics built into the adapter for mount conversion.
  When present, retain all applicable specification fields required by the schema,
  using the repository's unknown-value state for unestablished facts.
- Use the shared tripod-support structure for collars, feet, brackets, body mounting
  points, and their tripod-side interfaces.
