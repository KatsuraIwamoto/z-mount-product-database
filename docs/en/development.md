# Development and validation

This page explains how developers change the project's data or implementation, then generate and validate the results.
It covers changes to data, JSON Schemas, code, and documentation.
If this is your first time working on the project, start with the [development requirements](#development-environment) and [basic change workflow](#workflow).
Use the command reference and later sections as needed for your task.
If you only need to use the distributed data, see [Using the distribution data](use-data.md).

<div class="grid cards" markdown>

-   :material-check-decagram-outline:{ .lg .middle } **Validate changes**

    ---

    Edit the source, update generated files, validate the repository, and build the documentation in order.

    [Basic change workflow](#workflow)

-   :material-book-open-page-variant:{ .lg .middle } **Preview documentation**

    ---

    Preview both editions together or enable live reload for the edition you are editing.

    [Local preview](#docs-preview)

-   :material-compare-horizontal:{ .lg .middle } **Compare product information**

    ---

    Keep an evidence source open while checking recorded data and repository validation results.

    [Using Z Product Compare](#z-product-compare)

</div>

## Development requirements { #development-environment }

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.14.0 or later, then run this command from the repository root.

```bash
uv sync --locked
```

uv uses the Python 3.15 interpreter specified in `.python-version` and downloads it if needed.
It installs development and documentation dependencies in `.venv`.
Run the remaining commands from the repository root. You do not need to activate the environment manually.

With `--locked`, uv stops if `uv.lock` is missing or needs to change to match `pyproject.toml`.
When changing dependencies, run `uv lock`, review the `uv.lock` diff, and include it in the same pull request.

## Basic change workflow { #workflow }

Edit the applicable source files.
See [Edit files directly](contribute.md#direct-edit) to identify the JSON files for a change.
If you changed research results, find the latest `reviewedOn` date (`YYYY-MM-DD`) across both datasets before generating the files.
If that date is later than `dataVersion` in `config/versions.json`, temporarily set `dataVersion` to that date in `YYYY.MM.DD` format for pull request validation.
For publication, use the [release date in Japan](#generation-and-release).

!!! warning "Do not edit generated files directly"

    The three distributions under `dist/` and `PRODUCTS.md` are generated from canonical records and other sources.
    Edit the corresponding source files, then update the generated files with `uv run --locked zproduct-generate`.

First, format the source JSON, regenerate the three distributions and product list, and review the diff.

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

For canonical record changes, review `PRODUCTS.md` and the relevant distributions, either Lens Full and Light or Mount adapter Full.
Confirm that the diff contains only the intended changes, then [update the distribution examples](#distribution-examples) as needed before running `check.py`.

`check.py` checks the code, source JSON, licenses, and repository-wide consistency and runs the Python tests.
Then `docs.py` builds both documentation editions.

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

### Update the distribution examples { #distribution-examples }

`zproduct-generate` does not update the documentation.
Compare the examples with the regenerated JSON files in `dist/` and update changed values by hand in `docs/ja/` first, then in `docs/en/`.
On both pages, check the data version in the text accompanying the examples.

- In `use-data.md`, check the [root metadata](use-data.md#root-metadata) for all three distributions and the [output printed by the Lens Full examples](use-data.md#read-data).
- In [`data-model.md`](data-model.md), check `dataVersion`, `datasetVariant`, and `recordCount` for Lens Full and Mount adapter Full. If a featured product or display name changes, update the affected excerpts and explanations too.

| Change | What to check |
| --- | --- |
| Add or remove products | Check `recordCount` and `contentHash` for the affected distributions. If the first product in Lens Full changes, update `firstProduct` in the sample output too. |
| Correct product specifications or change a registry display name | Check `contentHash` wherever the product array or `referenceData` changes. Correcting a specification found only in Lens Full leaves the Lens Light hash unchanged. |
| Change only research results | If `dataVersion` stays the same, `PRODUCTS.md` is the only generated file that may change. |
| Change only `dataVersion` | All three distributions have a new `dataVersion`, and links in `PRODUCTS.md` change. Both `recordCount` and `contentHash` stay the same. |

Run the JavaScript example tests separately from `check.py` and the [Z Product Compare interaction tests](#review-interaction-tests).
They use only the standard library in Node.js 22 or later.

```bash
node --test tests/distribution-examples.test.mjs
```

### If a command fails

Generation validates all inputs first and writes the three distributions and product list to temporary files before replacing their existing copies.
If an error or interruption occurs during replacement, the generator works through the updated files in reverse order and tries to restore their original contents and permissions.
It tries to remove files created by this run. It skips files that have since been deleted or replaced by another file.
If restoration or temporary file removal fails, the generator reports the failed operation and path alongside the original update error.
If the operating system or process terminates before restoration can run, rerun `uv run --locked zproduct-generate` to bring the generated files back into sync.

Before validating product data, `zproduct-generate` and `zproduct-validate` check the structure of each JSON Schema and the target of each `$ref`.
If a schema has a structural error or a `$ref` points to a value other than an object or a boolean, the command reports `invalid Draft 2020-12 schema` and stops.
Correct the field or reference in the file named in the error, then rerun the command.

`uv run --locked tools/check.py` runs several checks in sequence and stops at the first failure.
Checks listed after that failure have not run.
Fix the reported problem, then rerun the complete `check.py` script.

| Stopped command | Check first |
| --- | --- |
| `format_json.py` or `zproduct-generate` | The source JSON, JSON Schema, or configuration named in the error. Do not edit generated files directly. |
| `check.py` | The first reported failure. If you use an individual command for diagnosis, rerun the complete `check.py` after the fix. |
| `docs.py` | Changed Markdown, links, and Zensical configuration. Check both the Japanese and English editions. |

After making all fixes, repeat the [basic change workflow](#workflow) from the beginning.

## Command reference

Run `uv run --locked tools/check.py` for a normal change.
`check.py` ignores the `PYTEST_ADDOPTS` environment variable to run all Python tests, including repository validation.
Run the [JavaScript example tests](#distribution-examples) and the [Z Product Compare interaction tests](#review-interaction-tests) separately from `check.py`.
To rerun only a failed check during diagnosis, use the corresponding individual command.

| Command | Purpose |
| --- | --- |
| `uv run --locked tools/format_json.py` | Format source JSON under `config/`, `data/`, `research/`, `schemas/`, and `tools/` |
| `uv run --locked tools/format_json.py --check` | Check source JSON formatting without changing files |
| `uv run --locked zproduct-generate` | Generate Lens Full, Lens Light, Mount adapter Full, and `PRODUCTS.md` |
| `uv run --locked zproduct-validate` | Validate the JSON Schemas themselves, file placement, IDs, registry references, cross-file relationships, and other repository-wide rules |
| `uv run --locked ruff check .` | Lint the Python code |
| `uv run --locked ruff format --check .` | Check Python formatting |
| `uv run --locked mypy` | Run mypy type checking on Python code |
| `uv run --locked pytest` | Run the test suite, which calls `zproduct-validate` once to validate the entire repository |
| `uv run --locked tools/check.py` | Run JSON formatting, license, Python, test, and repository validation checks |
| `uv run --locked zproduct-review` | Start the local server used by `Z Product Compare` |
| `uv run --locked tools/clean.py` | Remove generated files, build output, and caches |
| `uv run --locked tools/docs.py --serve` | Build both editions and start a local server |
| `uv run --locked zensical serve --config-file zensical.ja.toml` | Start a live-reload server for the Japanese edition |
| `uv run --locked zensical serve --config-file zensical.en.toml` | Start a live-reload server for the English edition |
| `uv run --locked tools/docs.py` | Build both editions for publication |

The repository JSON loader rejects duplicate object keys and the non-finite values `NaN`, `Infinity`, and `-Infinity`.
The loader converts numbers with a decimal point or exponent to floating-point values.
It rejects values that convert to infinity (such as `1e400`) and nonzero values that round to zero (such as `1e-400`).
It accepts floating-point zeros such as `-0.00E-400` and preserves their sign.
This check applies to research results, configuration, and JSON Schemas as well as canonical records.

## Preview documentation locally { #docs-preview }

To preview the Japanese and English editions together, run:

```bash
uv run --locked tools/docs.py --serve
```

This command builds both editions, placing English at `/` and Japanese at `/ja/`.
It then starts a local server for the build output.
You can also test the language switcher in the upper-right corner.
The local server starts at `http://127.0.0.1:8766/`.

For live reload while editing, start the Zensical development server for the target language.

```bash
uv run --locked zensical serve --config-file zensical.ja.toml
uv run --locked zensical serve --config-file zensical.en.toml
```

Both development servers also start at `http://127.0.0.1:8766/`.

Build the publication version with:

```bash
uv run --locked tools/docs.py
```

`docs.py` uses the same settings as the publication workflow, treats warnings as errors, builds both editions, and writes the result to `site/`.

## Change documentation { #documentation-maintenance }

Update paired documents in the same pull request.

| Files | Primary edition and update order |
| --- | --- |
| `docs/ja/` and `docs/en/` | Edit Japanese first, then update the English file at the same relative path |
| `README.md` and `README.ja.md`; `CONTRIBUTING.md` and `CONTRIBUTING.ja.md` | Edit English first, then update Japanese |

A person must confirm that the explanations, procedures, code examples, and links match in both languages.
`docs.py` can detect structural and link problems, but it does not confirm that the two editions have the same meaning.

In bilingual notices such as `LICENSING.md` and directory `LICENSE` files, put each English heading and paragraph before its Japanese counterpart.
Schemas, JSON keys, and data narratives are English-first.

## Compare evidence sources and data { #z-product-compare }

Start the local server for `Z Product Compare` with `uv run --locked zproduct-review`.
The repository includes an extension for Chrome and Edge.
It displays recorded data in a side panel while you keep an evidence source open in the browser.
The panel lets you switch between research results and canonical records and also shows repository validation results.
It supports the datasets for lenses and related optical products and for mount adapters.

[![Example Z Product Compare screen. An area for the official product page appears on the left and the canonical record on the right.](assets/images/z-product-compare.webp)](assets/images/z-product-compare.webp)

*Example Z Product Compare screen, with the corresponding official product page shown on the left during actual use.*

### Start the local server

Run this command from the repository root:

```bash
uv run --locked zproduct-review
```

The local server starts on `127.0.0.1:8765` and reads repository data.
It does not change data or open a browser automatically.
Keep the terminal running while you work.
The displayed content is a snapshot from server startup.
If you change repository files after starting the server, stop it, rerun `uv run --locked zproduct-review`, and reconnect from the side panel.

### Add the extension to Chrome or Edge

Install the extension once in each browser where you use it.

1. Open `chrome://extensions` in Chrome or `edge://extensions` in Edge.
2. Enable developer mode.
3. Select **Load unpacked** and choose `tools/z-product-compare-extension`.
4. Open a normal web page, then select `Z Product Compare` from the extensions menu or toolbar.

If the side panel cannot connect to the local server, it shows the startup command and a reconnect button.

### Select a product and evidence source

At the top of the panel, choose the lens and related optical products dataset or the mount adapter dataset.
Choose **Included**, **No canonical record**, **Needs review**, **Excluded**, or **All** for the displayed scope.
Then select a brand and product to see the inclusion decision, decision reason or unresolved questions, and last review date.

Selecting a product or source opens an available evidence source in the current tab.
A research result without sources shows `0 / 0` and does not navigate the current tab.
If a source URL is invalid, the panel displays the recorded URL and leaves the current tab unchanged.
You can still select another source or inspect the product data and validation results.
If no products match the selected filters, the panel clears the previous product and disables copying and **Open in VS Code**.
Use the arrow buttons in the product selector or the left and right arrow keys to move between products in the selected scope.
Use the arrow buttons in the source selector to move between sources recorded for the same product.

### Display recorded data

For an included product, you can switch between its canonical record and research result.
For a candidate without a canonical record, the panel shows its research result.
You can view data as a field list or JSON.
You can also show empty values and search within the data.
The panel displays the current repository validation results.

### Open data in VS Code

Select `Open in VS Code` to open the displayed canonical record or research result in VS Code and move to the line containing the product name.
This action uses the VS Code `code` command.
On macOS, if `code` is unavailable, run `Shell Command: Install 'code' command in PATH` once from the VS Code Command Palette.

### Display and keyboard controls

Choose **System**, **Light**, or **Dark** for the theme.
**System** follows the operating system and browser settings.
The initial display language is English, and you can switch it to Japanese.
The browser saves your theme and language choices.

Press `T` to switch between the field list and JSON, and press `N` to show or hide empty values.
In data search, press Enter to move to the next result.

### Open without the extension

To open the standalone screen in a browser, run:

```bash
uv run --locked zproduct-review --open
```

In the standalone screen, copy an evidence-source URL and open it in another tab.
If the product data fails to load, check that the local server is running and select **Retry**.
The error message stays visible until the data loads successfully.
You can change the server port with a command such as `uv run --locked zproduct-review --port 9000`.
The extension connects to the default port `8765`.
If you use another port, use the standalone screen instead of the extension.

### Run interaction tests { #review-interaction-tests }

CI tests how the page handles cases such as a delayed response after switching products or sources.
The tests simulate browser and local server responses without opening actual tabs or VS Code.
To run the same tests locally, use the following command with Node.js 22 or later. No additional packages are required.

```bash
node --test tests/review-ui.test.mjs
```

## Rebuild generated files and environments

To remove and rebuild generated files and documentation output, run these commands in order:

```bash
uv run --locked tools/clean.py
uv run --locked zproduct-generate
uv run --locked tools/docs.py
```

`clean.py` removes `dist/`, `PRODUCTS.md`, `site/`, `build/`, and tool caches.
It preserves research results, canonical records, registries, JSON Schemas, and configuration.
Immediately after `clean.py`, Git shows `dist/` and `PRODUCTS.md` as deleted.
`zproduct-generate` restores them from the same inputs.

`clean.py` leaves `.venv` intact.
To reinstall the dependencies, run the following command.

```bash
uv sync --locked --reinstall
```

To build the Python package, use `uv build --out-dir build/packages`.
This keeps the package files separate from the public JSON files in `dist/`.

## Generation and release constraints {#generation-and-release}

Generate the same distribution data from the same inputs. The [basic change workflow](#workflow) describes how recovery works after a failed update and which files it covers.
The product records in each Full dataset must match their canonical records, with only the per-record `$schema` removed.
Do not add an adapter Light distribution without separate approval.

Build each Lens Light product record by retaining only the fields defined by the current schema from the corresponding Full record.
Preserve product order, `id`, `productType`, common block names, and the product-type block name; retained values and types must match.
Apply the [Lens Full and Lens Light rules](value-rules.md#lens-full-and-light) when retaining arrays and values.
Keep the rules for selecting fields and array entries in Light unchanged unless migration of the existing website is separately approved.

Generate `referenceData` according to the [shared registry rules](data-model.md#shared-registries), using identical contents in Lens Full and Lens Light.
Do not publish the two source registries as standalone release assets.
Calculate `contentHash` according to the [distribution hash definition](use-data.md).
Numbers included in the calculation must meet RFC 8785's I-JSON requirements; integers are limited to the inclusive range `-9007199254740991` through `9007199254740991`.

Use JSON Schema Draft 2020-12.
Define lens and adapter data structures separately; put only public definitions that are deliberately shared by both under `schemas/shared/`.
Registry-only schemas belong under `schemas/internal/` and have no public `$id`.
Both datasets use the same `schemaVersion` in `config/versions.json`, with public URL paths under `lenses/`, `adapters/`, or `shared/`.

Before creating a release tag, make both documentation editions and every public versioned schema available at their respective URLs.
Release verification checks schema availability and exact contents while excluding repository-only schemas under `schemas/internal/`.
Use the release date in Japan (`Asia/Tokyo`) for both the published `dataVersion` and the Git tag. Format the date as `YYYY.MM.DD` without a `v` prefix.

## Change a JSON Schema

When changing a JSON Schema file, choose a new `schemaVersion` according to the [schema compatibility rules](use-data.md#schema-versioning).
Update `config/versions.json` and every version-bearing `$id`, fixed value, and reference to the same version, along with both editions of the JSON Schema reference and any required migration guidance.
Then complete the [basic change workflow](#workflow).

Never overwrite or delete a published versioned JSON Schema.
Use a new `schemaVersion` when a change is required.

## Related pages

- [Reporting and editing product information](contribute.md): files to change and the pull request process
- [Research results](research.md): how to record inclusion decisions, evidence sources, and unresolved questions
- [Data model](data-model.md): relationships among research results, canonical records, and distributions
- [JSON Schema reference](reference/schemas/index.md): types, required properties, allowed values, and conditional constraints
