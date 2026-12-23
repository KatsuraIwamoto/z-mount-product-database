# Reporting and editing product information

Use the GitHub forms to report incorrect product information or missing products.
If you can edit JSON, you may also update the research result and canonical record directly and open a pull request.

<div class="grid cards" markdown>

-   :material-message-alert-outline:{ .lg .middle } **Report product information**

    ---

    Report the product name and what you noticed, with whatever details you have.
    You do not need to write JSON or JSON Schema.

    [Open the product correction and addition form](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=data-correction.yml){ .md-button .md-button--primary }

-   :material-file-edit-outline:{ .lg .middle } **Edit files directly**

    ---

    Check sources published by the manufacturer or brand, then update the applicable research result or canonical record.

    [View the direct editing guide](#direct-edit)

</div>

## Report product information

The [product correction and addition form](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=data-correction.yml) asks for:

1. Report type
2. Whether the report concerns a lens or related optical product, or a mount adapter
3. Product name
4. The current information and the error or omission you noticed
5. An official product page, specification, manual, or similar URL from the manufacturer or brand, if known
6. Additional context such as the relevant place on the page, regional differences, or images

For the report type, choose "Correction", "Missing product", "Possible exclusion", "Official URL change", or "Other".
If you do not know which dataset applies, choose "Unsure".

!!! info "You can report even if you are unsure"

    You can report a product that may be missing or a value that appears to differ from an official product page.
    Source URLs are optional. You do not need to check other sites before filing an issue.
    When the inclusion decision remains uncertain, the project continues the research with a `needs-review` result.

If you include third-party text, images, logos, or similar material in an issue, identify the rights holder, source, terms of use, and any parts outside the permission granted.

You may use AI to edit the wording of your report.
Do not ask it to invent facts such as URLs, product names, or numeric values; submit only information you could verify.

## Report a bug

Use the [bug report form](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=bug-report.yml) for problems with repository validation, distribution generation, or JSON Schema.
The same form covers documentation site and CI problems.
Use the product form in the previous section for incorrect product information or missing products.

## Edit files directly { #direct-edit }

Choose the source file that matches the change.
Distribution data and the product list are generated, so do not edit them directly.

| Change | File to edit |
| --- | --- |
| Lens or related optical product decision, sources, or unresolved questions | `research/results/lenses/<brand-directory>/<result-id>.json` |
| Lens or related optical product information | `data/records/lenses/<brand-id>/<product-id>.json` |
| Mount adapter decision, sources, or unresolved questions | `research/results/adapters/<brand-directory>/<result-id>.json` |
| Mount adapter product information | `data/records/adapters/<brand-id>/<adapter-id>.json` |
| Manufacturer and brand IDs and their display names | `data/product-manufacturer-brand-registry.json` |
| Mount-system IDs and display names | `data/mount-system-registry.json` |

!!! warning "Do not edit generated files"

    The distribution data under `dist/` and `PRODUCTS.md` are generated.
    Update the required source files, then run `uv run --locked zproduct-generate`.

!!! tip "Use Z Product Compare for research"

    The `Z Product Compare` extension for Chrome and Edge keeps a source open in the browser while displaying the research result and canonical record in a side panel.

    [View the installation and usage guide](development.md#z-product-compare)

### Research results and canonical records

Record the investigation of each candidate product in one research result.
An `included` decision requires a corresponding canonical record.
Do not create a canonical record for an `excluded` or `needs-review` decision.
If a product qualifies for inclusion but the [schema cannot represent an unknown required specification](research.md#unknown-required-specs), defer registration or updates for that product.

See [Research results](research.md) for how to record the decision, sources, `reviewedOn`, and `unresolved`, and see [Scope and principles](overview.md) for the inclusion rules.

### Record product information

Preserve the official product name and the values confirmed by supporting sources.
Do not guess values that the supporting sources do not confirm or arbitrarily choose one of several conflicting values.

Follow [Value-state rules](value-rules.md) to distinguish field omission, `null`, empty arrays, and `false`.
Use the [field reference for lenses and related optical products](lens-field-reference.md) or [mount adapter field reference](adapter-field-reference.md) for field meanings, and the [JSON Schema reference](reference/schemas/index.md) for exact types, required fields, and permitted values.

### Last-reviewed date and data version

Set the research result's last-reviewed date, `reviewedOn`, to the date on which you actually checked the decision and its sources, in `YYYY-MM-DD` format.
Changing `checked` alone does not justify updating `reviewedOn`.
When an established canonical value or its `checked` coverage changes, recheck the affected sources and record the date on which the current decision and sources were actually checked.
Before [generating the distributions](development.md#workflow), compare the latest `reviewedOn` across both datasets with `dataVersion` in `config/versions.json`.
If `reviewedOn` is later, temporarily set `dataVersion` to that date in `YYYY.MM.DD` format for pull request validation.
The published `dataVersion` is the release date in Asia/Tokyo.

## Validate changes

Use uv 0.14.0 or later. It sets up Python 3.15 and the locked dependencies.
See [Development and validation](development.md) for environment setup.

Format the JSON, regenerate the distributions and product list, and review the diff.

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

Confirm that the generated files contain only the intended changes.
Before running `check.py`, [compare the distribution examples](development.md#distribution-examples) with the generated files and update changed values by hand in Japanese first, then in English.
Then validate the repository and build the documentation.

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

Include only the generated files that changed in the same pull request as their source files.

For documents with Japanese and English editions, update both in the same pull request and have a person verify that both convey the same meaning.
See [Documentation maintenance](development.md#documentation-maintenance) for the primary edition and validation method for each document pair.

## Open a pull request

In every pull request, describe what changed and why, list unresolved questions (write `None` if there are none), and report the checks you ran and their results.
Include the following details when applicable.

| Change | Additional information |
| --- | --- |
| Product data | Each evidence URL and what that source establishes |
| Third-party text, images, logos, or similar material | Rights holder, source, terms of use, and any parts outside the permission granted |
| Translation updates | The primary-edition file or the source commit |

Contributions to research results, canonical records, and registries are provided under CC BY 4.0.
Contributions to code, JSON Schema, tests, tools, configuration, and documentation are provided under the MIT License.
Submit only material that you have the right to provide under the applicable project license.
Images and other material attached to an issue as research evidence are not copied directly into public documentation.
See [Licensing](license.md) for the exact scope.

## Related pages

- [Research results](research.md): how to record decisions, sources, and unresolved questions
- [Scope and principles](overview.md): inclusion rules for lenses, related optical products, and mount adapters
- [Value-state rules](value-rules.md): the meanings of omission, `null`, empty arrays, and `false`
- [Data model](data-model.md): relationships among research results, canonical records, and distribution data
- [Development and validation](development.md): development environment, generation, and validation
