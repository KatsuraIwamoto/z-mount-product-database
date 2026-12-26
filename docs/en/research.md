# Per-product research results

A research result records, in JSON, the current inclusion decision for one candidate product and the sources used as evidence.
It preserves the last-reviewed date, sources, and unresolved questions as well as the decision itself, so the decision can be checked again.

You do not need this page if you only use the distribution data.
Use it when you need to review an inclusion decision or edit a research result.

## Browse evidence from the product list {#browse-product-research}

To check product information, start with the [latest product list](https://github.com/KatsuraIwamoto/z-mount-product-database/releases/latest/download/PRODUCTS.md).
Search within the page for the product name to find its official product pages, the last-reviewed date for its research result, and a link to the full research result.
The "Needs attention" sections also list the last-reviewed date and links to the sources checked for candidates that need review and other results that require follow-up.

The last-reviewed date (`reviewedOn`) is the date on which the decision and sources were last checked.
It does not guarantee that the product information has remained unchanged since that date or that the product is currently available.

When no eligible official product page remains, the alternative evidence used for the inclusion decision or specifications is kept under `sources` in the research result.
Open the individual research result from the product list when you need the reason for the decision, alternative evidence, or unresolved questions.
In the JSON, `decision` records the inclusion decision, `sources` records the evidence, and `unresolved` records open questions.

## Three inclusion decisions

`decision.status` records one of three decisions: included, excluded, or needs review.

| Decision | Additional fields required for each decision | Canonical record |
| --- | --- | --- |
| Included (`included`) | Canonical record ID in `decision.recordId` | Create |
| Excluded (`excluded`) | Reason the candidate does not meet the inclusion criteria in `decision.reason` | Do not create |
| Needs review (`needs-review`) | At least one specific question for the next review in the root `unresolved` array | Do not create |

Included and excluded results require at least one supporting entry in `sources`.
For `needs-review`, `decision` contains only `status`.
When sources have been checked for a needs-review result, retain them under `sources`.
`sources` may be an empty array only when no source can be recorded.

## Research result examples

The following JSON examples contain only the fields and array entries needed for this explanation.
They are not complete files.
The included example uses the Mount Adapter FTZ II, and the excluded and needs-review examples use candidates for the lens and related optical product dataset.

=== "Included (`included`)"

    The Mount Adapter FTZ II research result records an included decision.

    Source: `research/results/adapters/nikon/mount-adapter-ftz-ii.json`

    ```json
    {
      "$schema": "../../../../schemas/adapters/research-result.schema.json",
      "id": "mount-adapter-ftz-ii",
      "subject": {
        "manufacturerId": "nikon",
        "brandId": "nikon",
        "name": "Mount Adapter FTZ II"
      },
      "reviewedOn": "2026-09-16",
      "decision": {
        "status": "included",
        "recordId": "mount-adapter-ftz-ii"
      },
      "sources": [
        {
          "url": "https://imaging.nikon.com/imaging/lineup/accessory/camera/ftz_2/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "product-page",
          "checked": [
            "identity",
            "identity.alternateNames",
            "officialProductPages",
            "mountConfigurations",
            "electronics",
            "mechanisms",
            "physical.dimensionMeasurements",
            "physical.weightMeasurements",
            "physical.officialEnvironmentalProtectionClaims",
            "physical.tripodSupport"
          ]
        },
        {
          "url": "https://downloadcenter.nikonimglib.com/en/products/590/FTZ_II.html",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "support-page",
          "checked": [
            "identity",
            "electronics"
          ],
          "decisionChecks": [
            "availability"
          ]
        }
      ]
    }
    ```

    `recordId` refers to the `id` of the corresponding canonical record.
    The research result `id`, `recordId`, and canonical record `id` must match.

=== "Excluded (`excluded`)"

    The 50mm F1.2 DG DN | Art research result records an excluded decision.

    Source: `research/results/lenses/sigma/sigma-50mm-f1p2-dg-dn-art.json`

    ```json
    {
      "$schema": "../../../../schemas/lenses/research-result.schema.json",
      "id": "sigma-50mm-f1p2-dg-dn-art",
      "subject": {
        "manufacturerId": "sigma",
        "brandId": "sigma",
        "name": "50mm F1.2 DG DN | Art"
      },
      "reviewedOn": "2026-10-09",
      "decision": {
        "status": "excluded",
        "reason": "The official product page offers the lens only in L-Mount and Sony E-mount configurations."
      },
      "sources": [
        {
          "url": "https://www.sigma-global.com/en/lenses/a024_50_12/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "product-page",
          "checked": [
            "identity",
            "mount"
          ],
          "decisionChecks": [
            "release-status"
          ]
        }
      ]
    }
    ```

    `reason` states which inclusion criterion the candidate does not meet.
    Retaining an excluded candidate in a research result avoids repeated investigation of the same product.

=== "Needs review (`needs-review`)"

    The NIKKOR Z CINEMA 50mm T1.9 VV research result records a needs-review decision.

    Source: `research/results/lenses/nikkor/nikkor-z-cinema-50mm-t1-9-vv.json`

    ```json
    {
      "$schema": "../../../../schemas/lenses/research-result.schema.json",
      "id": "nikkor-z-cinema-50mm-t1-9-vv",
      "subject": {
        "manufacturerId": "nikon",
        "brandId": "nikkor",
        "name": "NIKKOR Z CINEMA 50mm T1.9 VV"
      },
      "reviewedOn": "2026-10-19",
      "decision": {
        "status": "needs-review"
      },
      "sources": [
        {
          "url": "https://www.nikon.com/company/news/2026/0908_02/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "announcement",
          "checked": [
            "identity"
          ],
          "decisionChecks": [
            "release-status"
          ]
        }
      ],
      "unresolved": [
        "Has Nikon issued an official product release announcement or confirmed sale of the NIKKOR Z CINEMA 50mm T1.9 VV?"
      ]
    }
    ```

    `unresolved` records specific questions for the next review.
    Do not create a canonical record until a product release announcement or sale has been confirmed and a Nikon Z configuration has also been established.

Write strings under `reason`, `notes`, `unresolved`, and `sources[].note` in English.

## Common fields

| Field | Information recorded |
| --- | --- |
| `$schema` | Reference to the JSON Schema used to validate the research result |
| `id` | ID that identifies the research result |
| `subject` | Manufacturer ID, brand ID, and product name of the candidate reviewed |
| `reviewedOn` | Date on which the decision and sources were last checked |
| `decision` | Included, excluded, or needs-review decision |
| `sources` | URLs used for the decision or product information, the publisher relationship, page type, and elements checked on each page |
| `notes` | Brief context stated by a source or the method used to convert a mass to grams |
| `unresolved` | Specific questions about the evidence needed for a decision or value |

`reviewedOn` records the date on which the decision and sources were actually checked, in `YYYY-MM-DD` format.
Changing `checked` alone does not justify updating `reviewedOn`.
When an established canonical value or its `checked` coverage changes, recheck the affected sources and record the date on which the current decision and sources were actually checked.
It must not be later than the date encoded by `dataVersion` in `config/versions.json`.

Use the research result's `notes` for facts explicitly stated by a source, such as a measurement basis or the scope of an officially named variant.
Only when [converting mass from ounces or pounds to grams](value-rules.md#numbers-and-conditions), also record the conversion factor and rounding method alongside the published value and unit.
Do not use `notes` for value-selection rationale, source comparison, human judgment, or follow-up questions.
Keep follow-up questions under `unresolved`.

## Check product pages and images {#check-product-sources}

Follow these steps when researching a product for the first time or rechecking it.
For a targeted recheck, follow the same steps but limit the review to sections and images that could establish the requested facts.
You can report an issue without doing this research.

1. Open the manufacturer's or brand's official product pages, including the original-language version. Check every product tab and expand all collapsed sections. After changing the mount or another option, verify which configuration each table and image shows.
2. Inspect every product image on the page and in the gallery on the first pass, even if the text appears complete. Enlarge long graphics and read them from top to bottom. Check numbers, units, measurement conditions, and footnotes against the original image.
3. Check official specifications and manuals. If information or images are missing, check the materials and images published by authorized distributors.
4. If you still need confirmation of a sale, other product information, or images, you must look for the same product at the [listed major retailers](#record-sources) and check the product pages and images.

If an image fails to load or no photograph shows the necessary angle, do not conclude from the images alone that a component is absent.

### In-lens image stabilization {#lens-stabilization}

Set `lens.stabilization.present` to `true` when [accepted sources](#record-sources) confirm in-lens image stabilization for the exact Nikon Z version.
If only the published rating in stops is unknown, set `ratings` to `null`.
If an accepted source explicitly states that the exact Nikon Z version lacks in-lens stabilization, record `{ "present": false }` in `lens.stabilization`.

When the sources do not explicitly state whether the lens has stabilization, complete the [product page and image checks](#check-product-sources) and record `{ "present": false }` if both conditions hold.

- You have identified the exact product, generation, mount, and sales configuration and verified the lens's functions and specifications in materials from the manufacturer, brand, or an authorized distributor.
- The product description, specifications, published manuals, and images give no indication of in-lens image stabilization.

Neither an omission from a retailer's specifications nor the lack of a visible stabilization switch is sufficient on its own to establish absence.
Support for in-body stabilization alone does not establish whether the lens has stabilization.
If evidence is insufficient, conflicts remain unresolved, or a reference to stabilization leaves it unclear whether the lens or the camera provides it, set `lens.stabilization` to `null` and record the open question in `unresolved`.
Include `lens.stabilization` in `checked` for each source used to establish presence or absence.

### Electronic contacts on mount adapters {#adapter-electronic-contacts}

Set `electronics.electronicContacts` to `true` if [accepted sources](#record-sources) confirm contacts on either the lens side or the camera side.
Set it to `false` if an accepted source explicitly states that the adapter has no contacts or if images showing both complete mount faces confirm their absence.

For a mount adapter, you can establish the absence of contacts from its documented functions and operation even when the sources do not mention contacts and photos do not show both mount faces.
After completing the [product page and image checks](#check-product-sources), set the value to `false` if both conditions hold.

- You have identified the exact product, generation, mount, and sales configuration and verified the adapter's functions and operation from accepted sources.
- The product description, specifications, published manuals, and images give no indication of contacts or functions that use them.

Functions that use contacts include autofocus, aperture control, Exif transmission, focus assistance, and power delivery through the adapter, as well as firmware updates through the camera.
Neither a description of the adapter as manual nor an omission from a retailer's specifications is sufficient on its own.
If the evidence is insufficient or conflicting information about the contacts remains unresolved, use `null` and record the open question in `unresolved`.

Include `electronics` in `checked` for each source that supports the decision.
If you set `electronicContacts` to `false`, follow the [rules for related electronic functions](reference/schemas/adapters/adapter-components.md#electronics).

## Record sources {#record-sources}

Prefer official sources from the manufacturer or brand for inclusion decisions and product information.

Preferred sources
: The exact-product official product page, specifications, manual, and product release announcement.

Sources accepted as alternative evidence
: When no official product page remains, a crowdfunding page operated by the manufacturer or brand may provide evidence.
  Corporate investor-relations materials and press releases may also be used.
  Product and announcement pages from authorized distributors are also accepted as alternative evidence.
  Use `authorized-distributor` for a verified distributor of the brand even if it also sells directly to customers. Permission to sell the products alone does not establish that role.

Sources accepted as supplemental evidence
: Use a listed major retailer's explicit statements or directly visible evidence from its images only for fields you could not verify with the manufacturer, brand, or authorized distributors.
  Verify the exact model, generation, mount, and sales configuration. Cross-check the manufacturer's model number when available.
  If the manufacturer has not published a model number, you may still use the listing and images if you can identify the exact product and configuration.
  In `checked`, list the canonical fields the source supports.
  Do not treat an omitted specification as evidence that a feature is absent. Investigate conflicts instead of automatically choosing a value.
  Retailer pages cannot be registered in `officialProductPages`.

Use `retailer` for a retailer's `publisherRelationship`.
B&H is the only major retailer currently listed. Check the hostname of each product page and image URL against the appropriate list in the validator.
For product pages, use `MAJOR_RETAILER_HOSTS` (`bhphotovideo.com` and `www.bhphotovideo.com`).
For images (`sourceType: image`), use `MAJOR_RETAILER_IMAGE_HOSTS`, which includes both hosts and `static.bhphoto.com`.
Before adding a major retailer, verify that its operator is identifiable and that it consistently publishes specialist product information. Update both the host list and this guide.
Marketplace sellers and automated aggregators do not qualify as listed major retailers. For marketplace listings from a manufacturer or brand, [verify who operates the store](#manufacturer-marketplace-listings).
The validator checks source types and field coverage. During research, identify gaps, determine which sources take priority, and check for conflicts.

Confirming a sale through a major retailer
: If official sources and authorized distributors do not confirm a sale or availability, read the product description on a listed major retailer's site.
  The listing alone is sufficient evidence if the text explicitly states that the exact Nikon Z configuration went on sale or became available for purchase.
  Preorders, planned release dates, and product images alone do not establish availability.
  Once you confirm a sale or availability, mark the product as `included` if it meets the other [inclusion criteria](overview.md#inclusion-criteria).
  Record `availability` in that source's `decisionChecks`. Do not use the sale date as the official release announcement date (`lifecycle.announcementDate`).

Verified purchase labels in B&H's reviews section
: If official sources and authorized distributors do not confirm a sale, a label showing that B&H itself verified a purchase of the exact Nikon Z configuration can establish a past sale.
  Exclude purchases of other mounts and shared reviews where the purchased configuration cannot be identified.
  Reviewer statements, ratings, and review counts do not establish a sale. The label does not establish the release date or current availability.
  Record the page displaying the label with `publisherRelationship: retailer` and `sourceType: retailer-listing`. Include `availability` in `decisionChecks`.

Facts checked from product images
: Use a listed major retailer's image only when you can identify the product and configuration and see the relevant area clearly.
  Record only what you can see directly, such as markings, mounts, electronic contacts, controls, external mechanisms, external interfaces, and tripod support.
  Record the direct image URL with `sourceType: image`, and retain the retailer page as a separate source when it establishes the product or configuration.
  Use images of multiple states or video for facts that depend on movement or a state change.
  Do not infer hidden construction, materials, dimensions, weight, electronic functions, environmental protection, compatibility, or release status from appearance.
  Specific criteria apply to [electronic contacts on mount adapters](#adapter-electronic-contacts).

When inspecting exterior components in images, check at least four sides: top, bottom, left, and right. Four photographs of the same side do not provide four-sided coverage.
Also inspect the front, mount face, covered areas, or other views relevant to the claim. If views are missing or blind spots remain, do not mark the entire exterior as checked or conclude from the images alone that a component is absent.
A clearly visible component's presence may be recorded within the area shown even when other views are unavailable.

Shape, grooves, or scales alone do not establish movement, detachability, or purpose. Verify presence, movement, function, and inclusion in the package separately.
Classifying a control requires evidence such as operating instructions from official or accepted supplemental sources, a manual, or accepted images or video that establish its operation and function.
Rotation alone does not identify an aperture or focus ring. Do not classify a component with an unknown function as decorative either.

Research leads
: Treat unlisted retailers, review text, news, and forums as leads for further research.
  If you keep a lead in `sources`, its `checked` and `decisionChecks` entries show what you investigated on that page.
  Use only facts verified by an accepted source for inclusion decisions and product information.

### Marketplace listings from manufacturers or brands {#manufacturer-marketplace-listings}

When you verify that a manufacturer or brand directly operates a marketplace store, you may use the product information and images that seller published as evidence from the manufacturer or brand.
Cross-check the seller's legal name or business details against sources such as official manufacturer or brand information or public business registers.
A store name, brand logo, or claim to be an official store is insufficient on its own.
When several sellers share a listing, also verify who published the product description and images.

Record the listing and the sources used to verify the operator in `sources`.
For example, if a business profile confirms the product's manufacturer, include `identity` in that source's `checked`.
Use `sources[].note` for details needed to verify the operator, such as a legal name, when the structured fields cannot capture them.
For the listing, use `publisherRelationship: manufacturer-or-brand` and `sourceType: retailer-listing`.
For an image published by that seller and used separately as evidence, record its direct URL with the same `publisherRelationship` and `sourceType: image`.
Exclude the listing from `officialProductPages` even when the manufacturer or brand operates the store. Use an empty array if no eligible official product page exists.

### Source URLs and checks {#source-urls-and-checks}

Store each `sources[].url` without tracking parameters or fragments. Use each URL only once in a research result's `sources` array.
Keep every material source used for a decision or canonical value, even when another source checks the same element or publishes different information.

For a lens or mount-adapter source, use `publisherRelationship` for the publisher's relationship to the manufacturer or brand, `sourceType` for the kind of page, and `checked` for the canonical-record fields checked on that page.
When several research results use the same URL, apply the following rules across both the lens and mount adapter datasets.

- Use the same `sourceType` for all products.
- Use the same `publisherRelationship` within each brand. Treat all products with an unidentified brand as one group, `unattributed`.
- Across brands, `publisherRelationship` may differ according to the publisher's role for each brand. For example, a catalog publisher may manufacture its own brand and serve as an authorized distributor for another.
- Record only the checks you performed on that page for each product in `checked` and `decisionChecks`.

Each source requires `checked`, `decisionChecks`, or both. Each array you include must contain at least one entry and no duplicates. Omit an inapplicable field instead of using `[]`.
Use medium-grained product JSON Schema field paths such as `lens.focus`, `mountConfigurations`, `electronics`, or `physical.dimensionMeasurements` under `checked`.
When the JSON Schema lists parent and child paths separately, record the path that matches the canonical destination actually checked.
For example, `physical` does not stand in for `physical.weightMeasurements`, and `mount` does not stand in for `mount.electronicContacts`.
Every major canonical field group containing an established value must be traceable to `checked` in at least one accepted source.
Track `false` and an empty array as established values; do not require coverage for `null`, which remains unestablished.
For each URL in the canonical record's `officialProductPages`, add a matching entry in the research result's `sources` and include `officialProductPages` in that entry's `checked` array.
If no official product page remains, use an empty array for `officialProductPages`. You do not need to include this field in `checked` in that case.
Put release status, sale confirmation, licensing, and inclusion checks that have no canonical-record field under `decisionChecks`.
Use `sources[].note` only when the structured fields cannot preserve a source-specific fact needed to review the decision.

Record values such as dimensions, weight, dates, and identifiers in the canonical record rather than duplicating them in `checked` or `sources[].note`.
Under `checked`, do not descend to individual numeric leaves; choose a unit such as `lens.stabilization`, `electronics`, `physical.weightMeasurements`, or `controls` that still identifies the destination in the canonical record.
Do not compare sources, allege an error, justify a value choice, or narrate the research workflow under `sources`.

A deleted official product page alone does not establish that sales have ended.

The distinction between `officialProductPages` in a canonical record and `sources` in a research result is explained under [URLs and sources](value-rules.md#urls).

!!! warning "Do not retain research-process logs"

    Do not record AI conversations, prompts, model names, batch research tracking logs, duplicated retrieval logs, or guessed conclusions in research results.
    Retain only the conclusions, sources, and unresolved questions needed to review the decision again.

## When inclusion or a specification is uncertain {#unknown-required-specs}

Use `needs-review` when evidence needed for inclusion, such as product identity, release status, or the Nikon Z configuration, cannot be established.
Once the product meets the inclusion criteria, an unknown specification alone does not justify changing the decision to `needs-review` or `excluded`.

- **If the schema can represent the unknown value**, use `included` and follow the [value rules](value-rules.md#value-states), using `null` or omitting the field where permitted. State the evidence still needed as a neutral question in the research result's `unresolved` array.
- **If a required specification is unknown and the schema cannot represent that state**, defer registration or updates for that product alone. Do not create just one of the two records or supply a placeholder. Leave existing research and canonical records unchanged, including `reviewedOn`, and continue with other products.

For example, an [independently sold teleconverter](reference/schemas/lenses/product-type-teleconverter.md) allows `null` for unknown autofocus support (`teleconverter.supportsAutofocus`).
Its magnification (`teleconverter.magnification`) must be positive and its aperture loss in stops (`teleconverter.apertureLossStops`) must be nonnegative. Defer registration or updates if either value cannot be established.

For a deferred product, report the product name, field path, sources checked, missing evidence, and a specific question for human review.
Keep the change on hold if that review yields no accepted evidence.

## File placement and JSON Schema

The lens and related optical product dataset and the mount adapter dataset use separate research result structures and JSON Schemas.
Place one research result file for each candidate product in the directory for its dataset.

| Dataset | File placement | JSON Schema reference |
| --- | --- | --- |
| Lens and related optical product dataset | `research/results/lenses/<brand-directory>/<result-id>.json` | [lenses/research-result](reference/schemas/lenses/research-result.md) |
| Mount adapter dataset | `research/results/adapters/<brand-directory>/<result-id>.json` | [adapters/research-result](reference/schemas/adapters/research-result.md) |

Use the brand ID from the manufacturer and brand registry for `<brand-directory>`.
Place a candidate whose brand has not been identified under `unattributed/`.

For an included result, make its `id` and `decision.recordId` match the `id` of the corresponding canonical record.
The manufacturer ID, brand ID, and product name in the research result must also match the corresponding canonical record.
The corresponding canonical record's `lifecycle.announcementDate` and `lifecycle.officialDesignations[].observedOn` cannot be later than the research result's `reviewedOn`.
Excluded and needs-review results do not have corresponding canonical records.

## Related pages

- [Report and edit product information](contribute.md): How to report an issue or edit data directly
- [Scope and inclusion criteria](overview.md): Criteria for included, excluded, and needs-review decisions
- [Data model](data-model.md): Relationship among research results, canonical records, and distribution data
- [Glossary](glossary.md): Terms for inclusion decisions and sources
- [JSON Schema reference](reference/schemas/index.md): Types, required fields, and conditional constraints
