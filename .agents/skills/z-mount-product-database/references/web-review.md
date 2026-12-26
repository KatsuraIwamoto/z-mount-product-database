# Website verification

Use when inspecting websites or verifying product names, model numbers, and source URLs.
Source eligibility and URL placement follow the repository's
[research rules](../../../../docs/en/research.md) and
[value rules](../../../../docs/en/value-rules.md#urls).

## Inspect the official product pages on the first pass

Use search results to locate sources. Open the actual product pages and inspect
the rendered content even when the extracted text appears complete. Include the
brand's original-language pages, especially when translations omit product details.

1. Confirm the model, generation, mount, and sales configuration. After changing a
   selector, check which headings, images, tables, and URLs actually changed.
   A shared gallery may still show another mount.
2. Open every product tab, expand collapsed sections and “show more” controls, and
   follow links to product details, specifications, manuals, support, and downloads.
   Scroll to the end of each section so that deferred content loads. Check tables,
   units, conditions, and footnotes together.
3. Inspect [all product images](image-review.md#inspect-the-images) in the page
   body, galleries, carousels, and expanded sections. Check each slide and any
   larger view. Compare regional and language editions for discrepancies.

Reuse navigation steps across a brand, but check each product separately. For a
[targeted recheck](re-research.md), inspect all sections and images that could
answer the requested question, including graphics with no descriptive caption.

If a section or image fails to load, try another official route or retrieval method.
Report what you could not inspect and which findings it affects. An access failure
does not establish absence. Do not claim full coverage while material is inaccessible.

## Verify the publisher of a marketplace listing

Check the seller's business identity against the
[marketplace criteria](../../../../docs/en/research.md#manufacturer-marketplace-listings)
before treating a listing or its images as manufacturer or brand evidence.
Keep the listing and evidence of who operates the store in `sources`.
Exclude the listing from `officialProductPages` even if the manufacturer or
brand operates the store.

## Check retailers for missing evidence

Use `retailer` for retail sources. The published 1.0.0 research schemas still
list `authorized-retailer`, but the repository validator rejects this retired value
even for sources used only for `decisionChecks`.
Use `authorized-distributor` for a verified distributor of the brand even if it
also sells directly to customers. Permission to sell alone does not establish
that role.

If a fact such as sale or availability remains unconfirmed or a necessary view is
missing after you check the manufacturer, brand, and authorized distributors, check
the exact product at every major retailer listed in the
[source rules](../../../../docs/en/research.md#record-sources).
A failed search or a listing for another mount does not establish a negative fact.

- In [the validator](../../../../src/z_mount_product_database/validation/research.py),
  check each listing's hostname against `MAJOR_RETAILER_HOSTS` and each image's
  hostname against `MAJOR_RETAILER_IMAGE_HOSTS`.
  Use material from retailers on unlisted hosts only as leads.
- Match the listing and its images to the exact model, generation, mount, and sales
  configuration. Cross-check the manufacturer's model number when available. If
  the manufacturer has not published one, verify the match from other evidence.
  Use only explicit or directly visible evidence for the gaps.
  Investigate conflicting claims and leave unresolved questions open.
- For a retailer photo used as evidence, record its direct URL with `sourceType: image`.
  Keep the listing as a separate source if it identifies the product or configuration.
  Follow the [image evidence rules](image-review.md) and the validator's limits on
  which fields a retailer image may support.
- For sale or availability, apply the source rules above to the listing text.
  Within the reviews section, only B&H's verified purchase label for the
  exact Nikon Z configuration can establish a past sale.
  Treat the reviewer's claims as leads.
  Record `availability` in `decisionChecks`. Track canonical fields in `checked`.
  Keep retailer URLs out of `officialProductPages`.

## Distinguish names from identifiers

Verify the product name from official product headings, manuals, or equivalent product
identification. Verify model numbers separately from an explicit manufacturer model
number or model-code designation. Do not infer a model number from a name's digits or
abbreviations, a URL slug, a retailer SKU, or a JAN/EAN/UPC code. A label such as SKU or
Model requires checking what that publisher uses it to identify.

Match each identifier to the product, generation, mount, and sales configuration. Use
accepted retailer evidence only within the supplemental-evidence rules in
[Research results](../../../../docs/en/research.md#record-sources).
When a model number is unknown, use `null` in the applicable model-number field.
Never substitute the product name. If an existing identifier is questionable,
recheck its recorded evidence and report any remaining ambiguity.

## Verify the destination before recording a URL

Open the actual destination, including redirects, and verify its publisher, product,
generation, configuration, and page role. Do not construct a plausible URL from a slug
or use link text alone as proof. A redirect to a homepage or collection is not an exact
product landing page.

Remove tracking parameters and fragments under the URL rules, then reopen the normalized
URL to verify that the evidence remains accessible for the same product and configuration.
Preserve query parameters that select a product or configuration.
If a fragment-based selector or session state is essential, look for a stable
eligible URL or another accepted source and report any unresolved limitation. Do not
store a normalized URL as configuration-specific evidence when it loses that context.

- Search both datasets under `research/results/` for the normalized URL before
  adding it. Apply the [shared URL rules](../../../../docs/en/research.md#source-urls-and-checks)
  to the page type and publisher relationship. Verify the checks for each product.
- List eligible main pages in `officialProductPages`. For each URL, include a matching
  entry in `sources` with `officialProductPages` in `checked`. Record separate
  specifications, manuals, announcements, and support pages in `sources`.
- A missing specification does not disqualify an otherwise eligible product page.
  A failed request alone does not justify removing a fact, source, or official URL.
- If no eligible page remains, use `officialProductPages: []`. Keep alternative
  evidence in `sources`. Never substitute a retailer URL or infer discontinuation.
