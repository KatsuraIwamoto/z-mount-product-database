# Contributing

[日本語](CONTRIBUTING.ja.md)

Reports about product information and direct file edits are welcome in Japanese or English.
If you do not work with JSON, you can simply report the product name and what you noticed through the GitHub form.

## Reporting product information

Provide as much of the following information as you know in the [product addition and correction form](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=data-correction.yml):

1. Product name and brand
2. Whether the report concerns a lens or related optical product, or a mount adapter
3. The error, missing information, or unlisted product you noticed
4. The URL of an official product page, specification, manual, or similar source from the manufacturer or brand
5. Any useful details, such as where to find the information on the page, regional differences, or points that remain uncertain

You can submit a report even if you cannot determine whether the product is in scope or cannot find a source.
A candidate whose inclusion cannot yet be decided remains a `needs-review` research result for further investigation.

If a tab, an image, or a footnote contains the information, tell us where you found it.
You do not need to check other sites before filing an issue.

If you include third-party text, images, logos, or similar material in an issue, identify the rights holder, source, terms of use, and any parts outside the permission granted.

You may use AI to help format your report.
Do not ask it to guess facts such as URLs, product names, or numbers. Submit only information you have verified.

Report problems with distribution generation, repository validation, JSON Schemas, or the documentation site through the [bug report form](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=bug-report.yml).

## Editing files directly

When researching a product, follow the [product page and image checks](https://katsuraiwamoto.github.io/z-mount-product-database/research/#check-product-sources).
If official sources and authorized distributors leave a field unresolved or a necessary view missing, check the product pages and images of the major retailers listed in the guide.
Use retailer information only to fill those gaps. Retailer pages do not qualify as official product pages.

Choose the file to edit based on the type of change:

| Change | File to edit |
| --- | --- |
| Inclusion decision, sources, or unresolved questions for a lens or related optical product | `research/results/lenses/<brand-directory>/<result-id>.json` |
| Product information for a lens or related optical product | `data/records/lenses/<brand-id>/<product-id>.json` |
| Inclusion decision, sources, or unresolved questions for a mount adapter | `research/results/adapters/<brand-directory>/<result-id>.json` |
| Product information for a mount adapter | `data/records/adapters/<brand-id>/<adapter-id>.json` |
| Manufacturer and brand IDs and their display names | `data/product-manufacturer-brand-registry.json` |
| Mount-system IDs and display names | `data/mount-system-registry.json` |

Set `reviewedOn` only after rechecking the current decision and the affected sources.
Changing `checked` alone does not count as a recheck.
If the latest `reviewedOn` across both datasets is later than `dataVersion` in `config/versions.json`, [update the version before generation](https://katsuraiwamoto.github.io/z-mount-product-database/development/#workflow).

Record the research for each candidate product in one research result.
Every product with an `included` decision requires a corresponding canonical record.
Do not create a canonical record for an `excluded` or `needs-review` result.
If a product qualifies for inclusion but the [schema cannot represent an unknown required specification](https://katsuraiwamoto.github.io/z-mount-product-database/research/#unknown-required-specs), defer registration or updates for that product.

Record the official product name and values confirmed by the supporting sources.
Do not guess values that the sources do not confirm or silently choose among conflicting values. Record the question under `unresolved` instead.
Omitted fields, `null`, empty arrays, and `false` each represent a different state.

The distribution files under `dist/` and the root `PRODUCTS.md` are generated files.
Do not edit them directly. Update the corresponding research result, canonical record, or registry, then regenerate the files.

See the following pages for detailed instructions:

- [Reporting and editing product information](https://katsuraiwamoto.github.io/z-mount-product-database/contribute/)
- [Research results](https://katsuraiwamoto.github.io/z-mount-product-database/research/)
- [Value-state rules](https://katsuraiwamoto.github.io/z-mount-product-database/value-rules/)
- [JSON Schema reference](https://katsuraiwamoto.github.io/z-mount-product-database/reference/schemas/)

Do not change the `id` of a product after it first appears in an official GitHub Release, even when correcting its name, brand, specifications, or product type.
Do not assign a published product ID to another product or reuse it after removal.
Before the first official GitHub Release containing the product, a working ID may be corrected during review.

You can also use the `Z Product Compare` Chrome and Edge extension for product research.
The [development and validation guide](https://katsuraiwamoto.github.io/z-mount-product-database/development/#z-product-compare) explains how to install and use it.

## Your first pull request

1. Fork the repository and clone your fork.
2. Create a working branch.
3. Install uv 0.14.0 or later and run `uv sync --locked`. Before editing, run `uv run --locked tools/check.py` and `uv run --locked tools/docs.py` to verify a clean baseline.
4. Edit the required files, run the checks below, and commit only the intended source and generated changes.
5. Push the branch and open a pull request. Follow the [submission instructions](#submitting-a-pull-request) for your changes.

## Checking the inclusion scope

The current scope covers lenses and related optical products, and mount adapters.
Cameras are outside the current scope. If camera data is added in the future, it will use a separate dataset.

The lens and related optical product dataset includes products that attach directly to the Z mount, products supplied with a Z-mount adapter, and products that use a Z-mount adapter dedicated to that lens or product series.
The mount adapter dataset includes products whose primary purpose is adapting another interchangeable-lens mount to the Nikon Z mount.
The initial adapter data covers basic product information, mount pairs, electronic functions, optical and mechanical features, dimensions, and weight.
It does not include large compatibility matrices for combinations of lenses, cameras, and firmware, and it uses a separate JSON Schema from the lens data.

A canonical record requires a confirmed product release announcement or sale.
A development announcement alone remains a `needs-review` research result.

See [Scope and principles](https://katsuraiwamoto.github.io/z-mount-product-database/overview/) for the full criteria.
The [research results guide](https://katsuraiwamoto.github.io/z-mount-product-database/research/) explains source priorities and how to record them.

## Validating changes

Use uv 0.14.0 or later. It sets up Python 3.15 and the locked dependencies.
See [Development and validation](https://katsuraiwamoto.github.io/z-mount-product-database/development/) to prepare the environment.

Format the JSON, regenerate the distributions and product list, and review the diff.

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

Confirm that the generated files contain only the intended changes.
Before running `check.py`, [compare the distribution examples](https://katsuraiwamoto.github.io/z-mount-product-database/development/#distribution-examples) with the generated files and update changed values by hand in Japanese first, then in English.
Then validate the repository and build the documentation.

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

Include only the generated files that changed in the same pull request as their source files.

For documents with Japanese and English editions, update both in the same pull request and have a person verify that both convey the same meaning.
See [Documentation maintenance](https://katsuraiwamoto.github.io/z-mount-product-database/development/#documentation-maintenance) for the primary edition of each document and how to validate both editions.

## Submitting a pull request

In every pull request, describe what changed and why, list unresolved questions (write `None` if there are none), and report the checks you ran and their results.
Include the following details when applicable.

| Change | Additional information |
| --- | --- |
| Product data | Each evidence URL and what that source establishes |
| Third-party text, images, logos, or similar material | Rights holder, source, terms of use, and any parts outside the permission granted |
| Translation updates | The primary-edition file or the source commit |

## License

Contributions to research results, canonical records, and registries are provided under CC BY 4.0.
Contributions to code, JSON Schemas, tests, tools, configuration, and documentation are provided under the MIT License.
Submit only material that you have the right to provide under the applicable project license.
Images and other material attached to an issue as research evidence are not copied directly into public documentation.
See [Licensing](https://katsuraiwamoto.github.io/z-mount-product-database/license/) and [LICENSING.md](LICENSING.md) for the exact scope.
