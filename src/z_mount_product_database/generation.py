"""Deterministic generation of the public datasets and product list."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Literal, cast

import rfc8785
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from z_mount_product_database.repository import (
    JsonObject,
    adapter_record_paths,
    load_json,
    record_paths,
)

FULL_PATH = Path("dist/z-mount-lenses.full.json")
LIGHT_PATH = Path("dist/z-mount-lenses.light.json")
ADAPTER_FULL_PATH = Path("dist/z-mount-adapters.full.json")
PRODUCTS_PATH = Path("PRODUCTS.md")
REPOSITORY_URL = "https://github.com/KatsuraIwamoto/z-mount-product-database"
ISSUE_REPORT_URL = f"{REPOSITORY_URL}/issues/new?template=data-correction.yml"
SCHEMA_BASE_URL = "https://cercidiphyllum.jp/schemas"


class GenerationError(Exception):
    """Raised when artifacts cannot be built or repository files cannot be updated safely."""


def _metadata(
    *,
    variant: Literal["full", "light"],
    schema_group: Literal["lenses", "adapters"],
    dataset_name: str,
    schema_version: str,
    data_version: str,
    count: int,
) -> JsonObject:
    """Describe one distribution before attaching its payload and content hash.

    Args:
        variant: Full or Light edition. Only lenses have a Light edition.
        schema_group: Dataset directory in the public schema URL.
        dataset_name: Published name shared by the editions of this dataset.
        schema_version: Version of the public schema.
        data_version: Release date in YYYY.MM.DD form.
        count: Number of records in this distribution.

    Returns:
        The schema URL, dataset identity, versions, attribution, license, and record count.
    """
    return {
        "$schema": (
            f"{SCHEMA_BASE_URL}/{schema_version}/{schema_group}/dataset-{variant}.schema.json"
        ),
        "datasetName": dataset_name,
        "datasetVariant": variant,
        "schemaVersion": schema_version,
        "dataVersion": data_version,
        "creator": "Katsura Iwamoto",
        "license": "CC-BY-4.0",
        "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
        "repositoryUrl": REPOSITORY_URL,
        "recordCount": count,
    }


def _shortest_focus_distances(
    measurements: list[JsonObject] | None,
) -> list[JsonObject] | None:
    """Select every measurement tied for the shortest focus distance.

    Args:
        measurements: Full focus measurements with distanceM in meters, or None if unknown.

    Returns:
        Matching entries in input order. None and empty input pass through unchanged.

    Raises:
        KeyError: A measurement lacks distanceM.
        TypeError: The distances cannot be compared.
    """
    if not measurements:
        return measurements
    shortest_distance = min(cast("int | float", item["distanceM"]) for item in measurements)
    return [
        measurement for measurement in measurements if measurement["distanceM"] == shortest_distance
    ]


def _reproduction_magnification_upper_bound(measurement: JsonObject) -> int | float:
    """Find the highest reproduction ratio represented by one measurement.

    Args:
        measurement: A single ratio, a range, or a nonempty list of ratios.

    Returns:
        The single value, the range maximum, or the largest listed ratio.

    Raises:
        KeyError: None of the supported measurement fields is present.
        ValueError: The list of ratios is empty.
        TypeError: The ratios cannot be iterated or compared.
    """
    if "value" in measurement:
        return cast("int | float", measurement["value"])
    if "maximum" in measurement:
        return cast("int | float", measurement["maximum"])
    return max(cast("list[int | float]", measurement["values"]))


def _greatest_reproduction_magnifications(
    measurements: list[JsonObject] | None,
) -> list[JsonObject] | None:
    """Retain every measurement whose upper bound matches the greatest reproduction ratio.

    Args:
        measurements: Full magnification measurements, or None if unknown.

    Returns:
        Complete matching entries in input order. None and empty input pass through unchanged.

    Raises:
        KeyError: A measurement has none of the supported ratio fields.
        ValueError: A measurement has an empty list of ratios.
        TypeError: The ratios cannot be iterated or compared.
    """
    if not measurements:
        return measurements
    greatest_magnification = max(
        _reproduction_magnification_upper_bound(measurement) for measurement in measurements
    )
    return [
        measurement
        for measurement in measurements
        if _reproduction_magnification_upper_bound(measurement) == greatest_magnification
    ]


def _light_product(record: JsonObject) -> JsonObject:
    """Select the fields that Lens Light retains from one Full record.

    Args:
        record: A validated lens, teleconverter, or pinhole record from Lens Full.

    Returns:
        A new Light record. Retained objects and arrays may share references with
        the input. Focus measurements keep all ties in Full order.

    Raises:
        KeyError: A required field is missing.
        ValueError: A magnification measurement has an empty list of ratios.
        TypeError: A field has the wrong structure or measurements cannot be compared.
    """
    identity = cast("JsonObject", record["identity"])
    official_product_pages = cast("list[JsonObject]", record["officialProductPages"])
    physical = cast("JsonObject", record["physical"])
    filter_interfaces = physical["filterInterfaces"]
    selected_filter_interfaces = (
        [
            {
                key: interface[key]
                for key in ("type", "diameterMm", "filterDiameterMm", "sheetDimensionsMm")
                if key in interface
            }
            for interface in cast("list[JsonObject]", filter_interfaces)
        ]
        if isinstance(filter_interfaces, list)
        else filter_interfaces
    )
    light: JsonObject = {
        "id": record["id"],
        "productType": record["productType"],
        "identity": {
            field: identity[field] for field in ("manufacturerId", "brandId", "productName")
        },
        "lifecycle": record["lifecycle"],
        "officialProductPages": [{"url": page["url"]} for page in official_product_pages],
        "mount": record["mount"],
        "physical": {
            "dimensionMeasurements": physical["dimensionMeasurements"],
            "weightMeasurements": physical["weightMeasurements"],
            "filterInterfaces": selected_filter_interfaces,
        },
    }
    product_type = cast("str", record["productType"])
    if product_type == "lens":
        lens = cast("JsonObject", record["lens"])
        aperture = cast("JsonObject", lens["aperture"])
        selected_aperture: JsonObject = {}
        for aperture_type in ("fNumber", "tNumber"):
            if aperture_type not in aperture:
                continue
            aperture_values = aperture[aperture_type]
            selected_aperture[aperture_type] = (
                {"maximumAperture": aperture_values["maximumAperture"]}
                if isinstance(aperture_values, dict)
                else aperture_values
            )
        focus = cast("JsonObject", lens["focus"])
        selected_focus = {
            focus_type: (
                {"present": focus_value["present"]}
                if isinstance((focus_value := focus[focus_type]), dict)
                else focus_value
            )
            for focus_type in ("autofocus", "manualFocus")
        }
        selected_focus["minimumFocusDistances"] = _shortest_focus_distances(
            cast("list[JsonObject] | None", focus["minimumFocusDistances"])
        )
        selected_focus["reproductionMagnifications"] = _greatest_reproduction_magnifications(
            cast("list[JsonObject] | None", focus["reproductionMagnifications"])
        )
        stabilization = lens["stabilization"]
        selected_stabilization = (
            {"present": stabilization["present"]}
            if isinstance(stabilization, dict)
            else stabilization
        )
        specialized = cast("JsonObject", lens["specialized"])
        light["lens"] = {
            "focalLength": lens["focalLength"],
            "aperture": selected_aperture,
            "coverage": lens["coverage"],
            "focus": selected_focus,
            "stabilization": selected_stabilization,
            # Light keeps each declared specialization even when its details are omitted.
            "specialized": {key: {} for key in specialized},
        }
    elif product_type == "teleconverter":
        teleconverter = cast("JsonObject", record["teleconverter"])
        light["teleconverter"] = {
            field: teleconverter[field]
            for field in (
                "coverage",
                "magnification",
                "apertureLossStops",
                "supportsAutofocus",
                "compatibleLensIds",
            )
        }
    else:
        pinhole = cast("JsonObject", record["pinhole"])
        light["pinhole"] = {
            field: pinhole[field] for field in ("coverage", "focalLength", "imagingModes")
        }
    return light


def _content_hash(value: Any) -> str:
    """Hash the RFC 8785 encoding so JSON whitespace and object key order do not affect the hash.

    Args:
        value: JSON payload. Distributions supply referenceData and the ordered record array.

    Returns:
        The sha256: prefix followed by the lowercase hexadecimal digest.

    Raises:
        GenerationError: The payload cannot be represented in canonical JSON.
    """
    try:
        payload = rfc8785.dumps(value)
    except rfc8785.CanonicalizationError as error:
        raise GenerationError(f"Cannot canonicalize contentHash payload: {error}") from error
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def _markdown_link_text(value: str) -> str:
    """Escape label characters that would break a Markdown link or table cell.

    Args:
        value: Display text to insert into the product list.

    Returns:
        The text with backslashes, square brackets, and vertical bars escaped.
    """
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("|", "\\|")


type InventoryEntry = tuple[str, str, str, str, str, list[JsonObject]]
type AttentionEntry = tuple[int, str, str, str, list[str], str, list[JsonObject]]
type ResearchSummary = tuple[Counter[str], list[AttentionEntry], int, int]


def _brand_inventory(
    root: Path,
    records: list[JsonObject],
    brand_names: dict[str, str],
    dataset: Literal["lenses", "adapters"],
    data_version: str,
) -> dict[str, list[InventoryEntry]]:
    """Group product list rows by the display name of the registered brand.

    Args:
        root: Repository containing the paired research results.
        records: Full records in one dataset, in the order to collect them.
        brand_names: Display names keyed by brand ID.
        dataset: Directory name used for record and research paths.
        data_version: Release tag to link to on GitHub.

    Returns:
        Rows per brand with the product name, ID, record URL, research URL, review
        date, and official pages. An empty dataset produces an empty mapping.

    Raises:
        RepositoryError: A paired research result cannot be read as JSON.
        KeyError: A required field or registered brand is missing.
    """
    brands: dict[str, list[InventoryEntry]] = {}
    for record in records:
        identity = cast("JsonObject", record["identity"])
        brand_id = cast("str", identity["brandId"])
        brand = brand_names[brand_id]
        product_name = cast("str", identity["productName"])
        product_id = cast("str", record["id"])
        canonical_path = f"data/records/{dataset}/{brand_id}/{product_id}.json"
        research_path = f"research/results/{dataset}/{brand_id}/{product_id}.json"
        research = cast("JsonObject", load_json(root / research_path))
        blob_url = f"{REPOSITORY_URL}/blob/{data_version}"
        brands.setdefault(brand, []).append(
            (
                product_name,
                product_id,
                f"{blob_url}/{canonical_path}",
                f"{blob_url}/{research_path}",
                cast("str", research["reviewedOn"]),
                cast("list[JsonObject]", record["officialProductPages"]),
            )
        )
    return brands


def _official_page_links(pages: list[JsonObject]) -> str:
    """Format the official product pages for one product list cell.

    Args:
        pages: Official pages in the order recorded for the product.

    Returns:
        Markdown links labeled by publisher, region, and language, separated by
        line breaks. An empty list produces an em dash.

    Raises:
        KeyError: A page lacks its URL, publisher name, region, or language.
    """
    if not pages:
        return "—"
    links = []
    for page in pages:
        publisher = cast("JsonObject", page["publisher"])
        region = cast("str | None", page["region"]) or "global"
        label = f"{cast('str', publisher['name'])} ({region}/{cast('str', page['language'])})"
        links.append(f"[{_markdown_link_text(label)}](<{cast('str', page['url'])}>)")
    return "<br>".join(links)


def _lifecycle_statistics(
    records: list[JsonObject],
) -> tuple[int, int, int, Counter[str]]:
    """Count lifecycle details without counting a designation type twice for one product.

    Args:
        records: Full records for one dataset.

    Returns:
        Counts of records with an announcement date, with an empty designation list,
        and with unknown designations, followed by record counts by designation type.

    Raises:
        KeyError: A lifecycle field or designation type is missing.
    """
    published_announcement_dates = 0
    empty_designations = 0
    unknown_designations = 0
    designation_counts: Counter[str] = Counter()
    for record in records:
        lifecycle = cast("JsonObject", record["lifecycle"])
        if lifecycle["announcementDate"] is not None:
            published_announcement_dates += 1
        designations = cast("list[JsonObject] | None", lifecycle["officialDesignations"])
        if designations is None:
            unknown_designations += 1
        elif not designations:
            empty_designations += 1
        else:
            designation_counts.update(
                {cast("str", designation["type"]) for designation in designations}
            )
    return (
        published_announcement_dates,
        empty_designations,
        unknown_designations,
        designation_counts,
    )


def _research_summary(
    root: Path,
    dataset: Literal["lenses", "adapters"],
    data_version: str,
) -> ResearchSummary:
    """Summarize decisions and collect unresolved questions for one dataset.

    Args:
        root: Repository containing the research results.
        dataset: Research directory to scan.
        data_version: Release tag used for links to the research results.

    Returns:
        Decision counts, rows with unresolved questions, the total number of questions,
        and the number of needs-review results without sources. An empty directory
        yields empty collections and zero totals.

    Raises:
        RepositoryError: A research result cannot be read as JSON.
        KeyError: A required decision, source, subject, or review date field is missing.
    """
    status_counts: Counter[str] = Counter()
    attention: list[AttentionEntry] = []
    unresolved_question_count = 0
    needs_review_without_sources = 0
    for path in sorted((root / "research" / "results" / dataset).glob("*/*.json")):
        result = cast("JsonObject", load_json(path))
        decision = cast("JsonObject", result["decision"])
        status = cast("str", decision["status"])
        status_counts[status] += 1
        sources = cast("list[JsonObject]", result["sources"])
        if status == "needs-review" and not sources:
            needs_review_without_sources += 1
        unresolved = cast("list[str]", result.get("unresolved", []))
        if not unresolved:
            continue
        unresolved_question_count += len(unresolved)
        subject = cast("JsonObject", result["subject"])
        attention.append(
            (
                0 if status == "needs-review" else 1,
                status,
                cast("str", subject["name"]),
                f"{REPOSITORY_URL}/blob/{data_version}/{path.relative_to(root).as_posix()}",
                unresolved,
                cast("str", result["reviewedOn"]),
                sources,
            )
        )
    # List needs-review results first, then sort by name and use the URL to break ties.
    attention.sort(key=lambda entry: (entry[0], entry[2].casefold(), entry[3]))
    return status_counts, attention, unresolved_question_count, needs_review_without_sources


def _research_markdown_lines(
    dataset: Literal["lenses", "adapters"],
    summary: ResearchSummary,
    *,
    legacy_attention_anchor: bool = False,
) -> list[str]:
    """Render the decision counts and unresolved questions for the bilingual product list.

    Args:
        dataset: Dataset used for the section path and anchor.
        summary: Decision counts and unresolved rows returned by _research_summary.
        legacy_attention_anchor: Also emit the original needs-attention target for
            older links to the lens section. Defaults to False.

    Returns:
        Markdown lines without trailing newlines, including table headings if no rows qualify.

    Raises:
        KeyError: A source in an unresolved row lacks a URL.
    """
    status_counts, attention, unresolved_question_count, needs_review_without_sources = summary
    # Excluded candidates can also have open questions. Count each displayed row once.
    attention_counts = Counter(status for _, status, *_ in attention)
    lines = [
        f"#### Research results / 調査結果データ (`research/results/{dataset}/`)",
        "",
        "| Metric / 項目 | Count / 件数 |",
        "| --- | ---: |",
        f"| Research results / 調査結果データ | {sum(status_counts.values())} |",
        f"| `included` | {status_counts['included']} |",
        f"| `excluded` | {status_counts['excluded']} |",
        f"| `needs-review` | {status_counts['needs-review']} |",
        f"| Results with unresolved questions / 未解決事項あり | {len(attention)} |",
        f"| Unresolved questions / 未解決事項 | {unresolved_question_count} |",
        f"| `needs-review` with no sources / 情報源なし | {needs_review_without_sources} |",
        "",
    ]
    if legacy_attention_anchor:
        lines.extend(('<a id="needs-attention"></a>', ""))
    attention_anchor = "lens-needs-attention" if dataset == "lenses" else "adapter-needs-attention"
    lines.extend(
        (
            f'<a id="{attention_anchor}"></a>',
            "",
            "### Needs attention / 対応が必要な調査結果",
            "",
            "> [!WARNING]",
            "> **Needs attention:** Results with unresolved questions include "
            f"{attention_counts['needs-review']} marked `needs-review`, "
            f"{attention_counts['included']} marked `included`, and "
            f"{attention_counts['excluded']} marked `excluded`.",
            ">",
            "> **対応が必要:** 未解決事項が残る調査結果は、"
            f"`needs-review` が {attention_counts['needs-review']}件、"
            f"`included` が {attention_counts['included']}件、"
            f"`excluded` が {attention_counts['excluded']}件です。",
            "",
            "| Decision / 判断 | Product or candidate / 製品・候補 | "
            "Reviewed on / 最終確認日 | Unresolved / 未解決事項 | Sources / 情報源 |",
            "| --- | --- | --- | --- | --- |",
        )
    )
    for _, status, name, research_url, unresolved, reviewed_on, sources in attention:
        questions = "<br>".join(
            _markdown_link_text(question).replace("\n", " ") for question in unresolved
        )
        source_links = (
            " ".join(
                f"[{index}](<{cast('str', source['url'])}>)"
                for index, source in enumerate(sources, 1)
            )
            or "—"
        )
        lines.append(
            f"| `{status}` | [{_markdown_link_text(name)}]({research_url}) "
            f"| {reviewed_on} | {questions} | {source_links} |"
        )
    return lines


def _products_markdown(
    root: Path,
    products: list[JsonObject],
    adapters: list[JsonObject],
    data_version: str,
) -> str:
    """Assemble the bilingual product list from the Full records and their research results.

    Args:
        root: Repository containing the registries and research results.
        products: Lens, teleconverter, and pinhole records from Lens Full.
        adapters: Mount adapter records from Adapter Full.
        data_version: Published data version used as the release tag in links.

    Returns:
        The complete text of PRODUCTS.md with a final newline.

    Raises:
        RepositoryError: A registry or research result cannot be read as JSON.
        KeyError: A required field, brand, or mount system is missing.
    """
    registry = cast(
        "JsonObject", load_json(root / "data" / "product-manufacturer-brand-registry.json")
    )
    brand_names = {
        cast("str", entry["id"]): cast("str", entry["name"])
        for entry in cast("list[JsonObject]", registry["brands"])
    }
    lens_brands = _brand_inventory(root, products, brand_names, "lenses", data_version)
    adapter_brands = _brand_inventory(root, adapters, brand_names, "adapters", data_version)
    blob_url = f"{REPOSITORY_URL}/blob/{data_version}"

    mount_registry = cast("JsonObject", load_json(root / "data" / "mount-system-registry.json"))
    mount_names = {
        cast("str", entry["id"]): cast("str", entry["name"])
        for entry in cast("list[JsonObject]", mount_registry["mountSystems"])
    }
    adapter_source_mounts: dict[str, str] = {}
    for adapter in adapters:
        configurations = cast("list[JsonObject]", adapter["mountConfigurations"])
        adapter_source_mounts[cast("str", adapter["id"])] = "<br>".join(
            _markdown_link_text(mount_names[cast("str", configuration["lensSideMountSystemId"])])
            for configuration in configurations
        )

    product_type_counts = Counter(cast("str", product["productType"]) for product in products)
    (
        lens_announcement_dates,
        lens_empty_designations,
        lens_unknown_designations,
        lens_designation_counts,
    ) = _lifecycle_statistics(products)
    (
        adapter_announcement_dates,
        adapter_empty_designations,
        adapter_unknown_designations,
        adapter_designation_counts,
    ) = _lifecycle_statistics(adapters)
    lens_research = _research_summary(root, "lenses", data_version)
    adapter_research = _research_summary(root, "adapters", data_version)
    lens_status_counts = lens_research[0]
    adapter_status_counts = adapter_research[0]
    mount_configuration_count = sum(
        len(cast("list[JsonObject]", adapter["mountConfigurations"])) for adapter in adapters
    )
    electronic_contact_adapters = sum(
        isinstance(adapter["electronics"], dict)
        and adapter["electronics"].get("electronicContacts") is True
        for adapter in adapters
    )
    optical_adapters = sum(
        isinstance(adapter["conversionOptics"], dict)
        and adapter["conversionOptics"].get("present") is True
        for adapter in adapters
    )

    lines = [
        "# Products / 製品一覧",
        "",
        "> [!NOTE]",
        "> Generated from the canonical records and research results for the lens and related "
        "optical product dataset and the mount adapter dataset.",
        "> Do not edit this file manually.",
        ">",
        "> レンズと関連光学製品のデータセット、およびマウントアダプターのデータセットの"
        "収録製品データと調査結果データから自動生成しています。",
        "> 直接編集しないでください。",
        "",
        "> [!WARNING]",
        "> Inclusion means a product release announcement or sale was confirmed. It does not "
        "mean the product is currently sold, in stock, or available.",
        ">",
        "> 収録済みは、発売発表または販売を確認できたことを示します。現在販売中、在庫あり、"
        "入手可能であることを意味しません。",
        "",
        f"**Included:** Lens and related optical product dataset: {len(products)} products "
        f"across {len(lens_brands)} brands; mount adapter dataset: {len(adapters)} products "
        f"across {len(adapter_brands)} brands.",
        "",
        f"**収録:** レンズと関連光学製品のデータセット：{len(products)}製品、"
        f"{len(lens_brands)}ブランド。マウントアダプターのデータセット："
        f"{len(adapters)}製品、{len(adapter_brands)}ブランド。",
        "",
        f"[Report a correction or addition / 修正・追加を報告]({ISSUE_REPORT_URL})",
        "",
        "## Contents / 目次",
        "",
        "- [Dataset overview / データセット概要](#statistics)",
        "- [Lens and related optical product dataset / レンズと関連光学製品のデータセット]"
        "(#lens-dataset)",
        "  - [Statistics / 統計](#lens-statistics)",
        "  - [Needs attention / 対応が必要な調査結果](#lens-needs-attention)",
        "  - [Products by brand / ブランド別製品](#lens-products-by-brand)",
        "- [Mount adapter dataset / マウントアダプターのデータセット](#adapter-dataset)",
        "  - [Statistics / 統計](#adapter-statistics)",
        "  - [Needs attention / 対応が必要な調査結果](#adapter-needs-attention)",
        "  - [Products by brand / ブランド別製品](#adapter-products-by-brand)",
        "",
        '<a id="statistics"></a>',
        "",
        "## Dataset overview / データセット概要",
        "",
        "| Dataset / データセット | Included products / 収録製品 | Brands / ブランド | "
        "Research results / 調査結果データ | `needs-review` |",
        "| --- | ---: | ---: | ---: | ---: |",
        f"| Lens and related optical product dataset / レンズと関連光学製品のデータセット "
        f"| {len(products)} | {len(lens_brands)} | "
        f"{sum(lens_status_counts.values())} | {lens_status_counts['needs-review']} |",
        f"| Mount adapter dataset / マウントアダプターのデータセット | {len(adapters)} | "
        f"{len(adapter_brands)} | {sum(adapter_status_counts.values())} | "
        f"{adapter_status_counts['needs-review']} |",
        "",
        '<a id="lens-dataset"></a>',
        "",
        "## Lens and related optical product dataset / レンズと関連光学製品のデータセット",
        "",
        '<a id="lens-statistics"></a>',
        "",
        "### Statistics / 統計",
        "",
        "#### Canonical records / 収録製品データ (`data/records/lenses/`)",
        "",
        "| Metric / 項目 | Count / 件数 |",
        "| --- | ---: |",
        f"| Included products / 収録製品 | {len(products)} |",
        f"| Brands / ブランド | {len(lens_brands)} |",
        f"| `productType: lens` | {product_type_counts['lens']} |",
        f"| `productType: teleconverter` | {product_type_counts['teleconverter']} |",
        f"| `productType: pinhole` | {product_type_counts['pinhole']} |",
        f"| Published `announcementDate` / 発売発表日あり | {lens_announcement_dates} |",
        f"| `announcementDate: null` | {len(products) - lens_announcement_dates} |",
        f"| `officialDesignations: []` | {lens_empty_designations} |",
        f"| `officialDesignations: null` | {lens_unknown_designations} |",
        *(
            f"| `officialDesignations: {designation}` | {lens_designation_counts[designation]} |"
            for designation in (
                "legacy-product",
                "sales-ended",
                "production-ended",
                "discontinued",
            )
        ),
        "",
    ]
    lines.extend(_research_markdown_lines("lenses", lens_research, legacy_attention_anchor=True))
    lines.extend(
        (
            "",
            '<a id="lens-products-by-brand"></a>',
            "",
            "### Products by brand / ブランド別製品",
            "",
            '"Reviewed on" is the date when the research result was last checked. If no '
            "official page is listed, follow the research result link to review the alternative "
            "evidence.",
            "",
            "「最終確認日」は、調査結果データを最後に確認した日です。公式ページがない場合は、"
            "調査結果データへのリンクから代替の根拠を確認してください。",
        )
    )
    for brand in sorted(lens_brands, key=str.casefold):
        # Sort product names without regard to case and break ties by lens dataset ID.
        entries = sorted(lens_brands[brand], key=lambda entry: (entry[0].casefold(), entry[1]))
        lines.extend(
            (
                "",
                f"#### {brand} ({len(entries)})",
                "",
                "| Product / 製品 | Product ID / 製品ID | Reviewed on / 最終確認日 | "
                "Official pages / 公式ページ | Research result / 調査結果 |",
                "| --- | --- | --- | --- | --- |",
            )
        )
        for product_name, product_id, canonical_url, research_url, reviewed_on, pages in entries:
            lines.append(
                f"| [{_markdown_link_text(product_name)}]({canonical_url}) "
                f"| `{product_id}` | {reviewed_on} | {_official_page_links(pages)} "
                f"| [Research result: lenses/{product_id} / 調査結果]({research_url}) |"
            )
    lines.extend(
        (
            "",
            '<a id="adapter-dataset"></a>',
            "",
            "## Mount adapter dataset / マウントアダプターのデータセット",
            "",
            '<a id="adapter-statistics"></a>',
            "",
            "### Statistics / 統計",
            "",
            "#### Canonical records / 収録製品データ (`data/records/adapters/`)",
            "",
            "| Metric / 項目 | Count / 件数 |",
            "| --- | ---: |",
            f"| Included mount adapters / 収録マウントアダプター | {len(adapters)} |",
            f"| Brands / ブランド | {len(adapter_brands)} |",
            f"| Mount configurations / マウント構成 | {mount_configuration_count} |",
            f"| `electronics.electronicContacts: true` | {electronic_contact_adapters} |",
            f"| `conversionOptics.present: true` | {optical_adapters} |",
            f"| Published `announcementDate` / 発売発表日あり | {adapter_announcement_dates} |",
            f"| `announcementDate: null` | {len(adapters) - adapter_announcement_dates} |",
            f"| `officialDesignations: []` | {adapter_empty_designations} |",
            f"| `officialDesignations: null` | {adapter_unknown_designations} |",
            *(
                f"| `officialDesignations: {designation}` | "
                f"{adapter_designation_counts[designation]} |"
                for designation in (
                    "legacy-product",
                    "sales-ended",
                    "production-ended",
                    "discontinued",
                )
            ),
            "",
        )
    )
    lines.extend(_research_markdown_lines("adapters", adapter_research))
    lines.extend(
        (
            "",
            '<a id="adapter-products-by-brand"></a>',
            "",
            "### Products by brand / ブランド別製品",
            "",
            '"Reviewed on" is the date when the research result was last checked. If no '
            "official page is listed, follow the research result link to review the alternative "
            "evidence.",
            "",
            '"Source mount" identifies the lens-side mount in the marketed adapter '
            "configuration. It does not guarantee operation with every lens, camera, or firmware "
            "version. Check manufacturer- or brand-official compatibility information and manuals "
            "for a specific combination.",
            "",
            "「最終確認日」は、調査結果データを最後に確認した日です。公式ページがない場合は、"
            "調査結果データへのリンクから代替の根拠を確認してください。",
            "",
            "「変換元マウント」は、製品として販売されたアダプター構成のレンズ側マウントを"
            "示します。すべてのレンズ、カメラ、ファームウェアの組み合わせで動作することは"
            "保証しません。個別の互換性は、メーカーまたはブランドの対応表やマニュアルで"
            "確認してください。",
        )
    )
    for brand in sorted(adapter_brands, key=str.casefold):
        # Sort product names without regard to case and break ties by adapter ID.
        entries = sorted(adapter_brands[brand], key=lambda entry: (entry[0].casefold(), entry[1]))
        lines.extend(
            (
                "",
                f"#### {brand} ({len(entries)})",
                "",
                "| Product / 製品 | Product ID / 製品ID | "
                "Source mount / 変換元マウント | Reviewed on / 最終確認日 | "
                "Official pages / 公式ページ | Research result / 調査結果 |",
                "| --- | --- | --- | --- | --- | --- |",
            )
        )
        for product_name, product_id, canonical_url, research_url, reviewed_on, pages in entries:
            lines.append(
                f"| [{_markdown_link_text(product_name)}]({canonical_url}) "
                f"| `{product_id}` | {adapter_source_mounts[product_id]} "
                f"| {reviewed_on} | {_official_page_links(pages)} "
                f"| [Research result: adapters/{product_id} / 調査結果]({research_url}) |"
            )
    lines.extend(
        (
            "",
            "---",
            "",
            f"This list is available under [CC BY 4.0]({blob_url}/LICENSES/CC-BY-4.0.txt). "
            f"[Scope and attribution]({blob_url}/LICENSING.md)",
            "",
            f"この一覧は [CC BY 4.0]({blob_url}/LICENSES/CC-BY-4.0.txt) で提供します。"
            f"[適用範囲とクレジット]({blob_url}/LICENSING.md)",
        )
    )
    return "\n".join(lines) + "\n"


def _json_bytes(value: Any) -> bytes:
    """Encode a JSON value in the format used for source files and distributions.

    Args:
        value: JSON value with object keys already in the desired order.

    Returns:
        UTF-8 bytes with two-space indentation, unescaped non-ASCII text, and a final newline.

    Raises:
        TypeError: A value is not JSON serializable.
        ValueError: The input contains a circular reference, an oversized integer,
            or a non-finite number.
        UnicodeEncodeError: A string cannot be encoded as UTF-8.
        RecursionError: Nesting exceeds the encoder limit.
    """
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")


def _registry_names(document: JsonObject, field: str) -> dict[str, str]:
    """Index the display names in one section of a registry.

    Args:
        document: Decoded product or mount registry.
        field: Name of the array of entries to index.

    Returns:
        Names by ID, or an empty mapping for an empty array.

    Raises:
        KeyError: The named array, an ID, or a name is missing.
    """
    return {
        cast("str", entry["id"]): cast("str", entry["name"])
        for entry in cast("list[JsonObject]", document[field])
    }


def _identity_reference_ids(records: list[JsonObject]) -> tuple[set[str], set[str]]:
    """Collect manufacturer and brand IDs needed to interpret the product identities.

    Args:
        records: Full records for one dataset.

    Returns:
        Separate sets of manufacturer and brand IDs. The brand set includes IDs
        referenced only by alternate product names.

    Raises:
        KeyError: An identity or a required identity field is missing.
    """
    manufacturer_ids: set[str] = set()
    brand_ids: set[str] = set()
    for record in records:
        identity = cast("JsonObject", record["identity"])
        manufacturer_ids.add(cast("str", identity["manufacturerId"]))
        brand_ids.add(cast("str", identity["brandId"]))
        alternate_names = identity["alternateNames"]
        if isinstance(alternate_names, list):
            brand_ids.update(
                cast("str", alternate_name["brandId"])
                for alternate_name in alternate_names
                if "brandId" in alternate_name
            )
    return manufacturer_ids, brand_ids


def _reference_map(ids: set[str], names: dict[str, str]) -> JsonObject:
    """Select registry entries referenced by one distribution.

    Args:
        ids: Referenced IDs from a single registry section.
        names: Display names keyed by registered ID.

    Returns:
        Name objects in ascending ID order, or an empty mapping for an empty set.

    Raises:
        KeyError: A referenced ID is absent from the registry.
    """
    return {entry_id: {"name": names[entry_id]} for entry_id in sorted(ids)}


def _reference_data(
    records: list[JsonObject],
    manufacturer_names: dict[str, str],
    brand_names: dict[str, str],
    mount_names: dict[str, str],
    *,
    adapter_dataset: bool,
) -> JsonObject:
    """Include the registry entries used by a dataset's Full records.

    Args:
        records: Full records for one dataset, including alternate names.
        manufacturer_names: Registered manufacturer names by ID.
        brand_names: Registered brand names by ID.
        mount_names: Registered mount system names by ID.
        adapter_dataset: True to collect both sides of each adapter configuration.
            False to collect lens mounts and any recorded native mounts.

    Returns:
        Manufacturer, brand, and mount system maps restricted to referenced IDs.
        Lens Full and Light use the same maps.

    Raises:
        KeyError: A required identity or mount field is absent, or an ID is unregistered.
    """
    manufacturer_ids, brand_ids = _identity_reference_ids(records)
    if adapter_dataset:
        mount_ids = {
            cast("str", configuration[field])
            for record in records
            for configuration in cast("list[JsonObject]", record["mountConfigurations"])
            for field in ("lensSideMountSystemId", "cameraSideMountSystemId")
        }
    else:
        mount_ids = set()
        for record in records:
            mount = cast("JsonObject", record["mount"])
            mount_ids.add(cast("str", mount["systemId"]))
            adapter = mount.get("adapter")
            if isinstance(adapter, dict) and isinstance(adapter.get("nativeMountSystemId"), str):
                mount_ids.add(adapter["nativeMountSystemId"])
    return {
        "manufacturers": _reference_map(manufacturer_ids, manufacturer_names),
        "brands": _reference_map(brand_ids, brand_names),
        "mountSystems": _reference_map(mount_ids, mount_names),
    }


def build_artifacts(root: Path) -> dict[Path, bytes]:
    """Build all four artifacts in memory without reading or replacing the committed copies.

    Args:
        root: Repository with validated versions, registries, records, and research results.

    Returns:
        Repository-relative paths mapped to the exact bytes of the three distributions
        and PRODUCTS.md. Dataset schema checks and file replacement are separate steps.

    Raises:
        RepositoryError: An input cannot be read as JSON.
        KeyError: A required field or registry entry is missing.
        TypeError: An input has the wrong structure or measurements cannot be compared.
        ValueError: A magnification list is empty or a value cannot be encoded as JSON.
        GenerationError: A distribution payload cannot be canonicalized for hashing.
    """
    versions = cast("JsonObject", load_json(root / "config" / "versions.json"))
    schema_version = cast("str", versions["schemaVersion"])
    data_version = cast("str", versions["dataVersion"])
    products: list[JsonObject] = []
    for path in record_paths(root):
        record = cast("JsonObject", load_json(path))
        products.append({key: value for key, value in record.items() if key != "$schema"})
    # Use the same ID order in both lens distributions to keep their hashes reproducible.
    products.sort(key=lambda product: cast("str", product["id"]))
    product_registry = cast(
        "JsonObject", load_json(root / "data" / "product-manufacturer-brand-registry.json")
    )
    mount_registry = cast("JsonObject", load_json(root / "data" / "mount-system-registry.json"))
    manufacturer_names = _registry_names(product_registry, "manufacturers")
    brand_names = _registry_names(product_registry, "brands")
    mount_names = _registry_names(mount_registry, "mountSystems")
    lens_reference_data = _reference_data(
        products,
        manufacturer_names,
        brand_names,
        mount_names,
        adapter_dataset=False,
    )

    full = _metadata(
        variant="full",
        schema_group="lenses",
        dataset_name="Z Mount Lens Database",
        schema_version=schema_version,
        data_version=data_version,
        count=len(products),
    )
    full["contentHash"] = _content_hash(
        {"referenceData": lens_reference_data, "products": products}
    )
    full["referenceData"] = lens_reference_data
    full["products"] = products

    light_products = [_light_product(product) for product in products]
    light = _metadata(
        variant="light",
        schema_group="lenses",
        dataset_name="Z Mount Lens Database",
        schema_version=schema_version,
        data_version=data_version,
        count=len(light_products),
    )
    light["contentHash"] = _content_hash(
        {"referenceData": lens_reference_data, "products": light_products}
    )
    light["referenceData"] = lens_reference_data
    light["products"] = light_products

    adapters: list[JsonObject] = []
    for path in adapter_record_paths(root):
        record = cast("JsonObject", load_json(path))
        adapters.append({key: value for key, value in record.items() if key != "$schema"})
    # Use adapter ID order to keep the hash independent of brand directories.
    adapters.sort(key=lambda adapter: cast("str", adapter["id"]))
    adapter_reference_data = _reference_data(
        adapters,
        manufacturer_names,
        brand_names,
        mount_names,
        adapter_dataset=True,
    )
    adapter_full = _metadata(
        variant="full",
        schema_group="adapters",
        dataset_name="Z Mount Adapter Database",
        schema_version=schema_version,
        data_version=data_version,
        count=len(adapters),
    )
    adapter_full["contentHash"] = _content_hash(
        {"referenceData": adapter_reference_data, "adapters": adapters}
    )
    adapter_full["referenceData"] = adapter_reference_data
    adapter_full["adapters"] = adapters

    return {
        FULL_PATH: _json_bytes(full),
        LIGHT_PATH: _json_bytes(light),
        ADAPTER_FULL_PATH: _json_bytes(adapter_full),
        PRODUCTS_PATH: _products_markdown(root, products, adapters, data_version).encode("utf-8"),
    }


def _validate_dataset_documents(root: Path, outputs: dict[Path, bytes]) -> None:
    """Check the three in-memory distributions against local schemas before replacing any files.

    Args:
        root: Repository containing the schema files.
        outputs: Generated bytes keyed by relative path. PRODUCTS.md is not checked here.

    Raises:
        RepositoryError: A schema cannot be read as JSON.
        KeyError: A required distribution or schema is absent.
        CannotDetermineSpecification: A schema with an ID omits its dialect.
        UnknownDialect: A schema declares an unsupported dialect.
        Unresolvable: A required reference cannot be resolved locally.
        UnknownType: A schema uses an unsupported type name.
        ValueError: A distribution cannot be decoded or a schema URI cannot be parsed.
        GenerationError: A distribution fails validation. The error identifies the
            first failing distribution and its first error in document path order.
    """
    resources: list[tuple[str, Resource[Any]]] = []
    schemas: dict[str, JsonObject] = {}
    for path in sorted((root / "schemas").rglob("*.schema.json")):
        schema = cast("JsonObject", load_json(path))
        schemas[path.relative_to(root / "schemas").as_posix()] = schema
        schema_id = schema.get("$id")
        if isinstance(schema_id, str):
            resources.append((schema_id, Resource.from_contents(schema)))
    registry: Registry[Any] = Registry().with_resources(resources)
    for path, schema_path in (
        (FULL_PATH, "lenses/dataset-full.schema.json"),
        (LIGHT_PATH, "lenses/dataset-light.schema.json"),
        (ADAPTER_FULL_PATH, "adapters/dataset-full.schema.json"),
    ):
        instance = json.loads(outputs[path])
        errors = sorted(
            Draft202012Validator(
                schemas[schema_path],
                registry=registry,
                format_checker=FormatChecker(),
            ).iter_errors(instance),
            # Sort by path components so array indices retain numeric order.
            key=lambda error: list(error.absolute_path),
        )
        if errors:
            raise GenerationError(f"{path}: {errors[0].message}")


def _stage_file(destination: Path, content: bytes, mode: int, temporary_files: list[Path]) -> Path:
    """Prepare a complete file beside its destination for an atomic replacement.

    Args:
        destination: Final path in an existing directory.
        content: Exact bytes to write.
        mode: Permission bits for the replacement.
        temporary_files: Transaction's list of temporary paths. Append the path
            before writing so cleanup can also find incomplete files.

    Returns:
        Path of the closed temporary file, ready for os.replace.

    Raises:
        OSError: Creating, writing, closing, or setting permissions on the temporary
            file failed. The destination is untouched.
    """
    with tempfile.NamedTemporaryFile(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        temporary_files.append(temporary)
        stream.write(content)
        stream.flush()
        temporary.chmod(mode)
        os.fsync(stream.fileno())
    return temporary


def _restore_replacement(
    destination: Path,
    replacement: os.stat_result,
    original: tuple[bytes, int] | None,
    temporary_files: list[Path],
) -> None:
    """Undo a replacement only if the destination holds the file we staged.

    Args:
        destination: Path at which replacement was attempted.
        replacement: Identity of the staged file before os.replace.
        original: Previous bytes and permissions, or None for a new file.
        temporary_files: List to which staging appends any recovery file path.

    Raises:
        OSError: Inspection, removal, or restoration failed. The replacement may remain.
    """
    try:
        current = destination.lstat()
    except FileNotFoundError:
        return
    if not os.path.samestat(current, replacement):
        return

    if original is None:
        destination.unlink()
    else:
        # A failed recovery write must not truncate the only complete copy on disk.
        content, mode = original
        os.replace(_stage_file(destination, content, mode, temporary_files), destination)


def _write_transaction(
    root: Path, outputs: dict[Path, bytes], *, preserve_mode: bool = False
) -> None:
    """Stage all files before replacing destinations one at a time.

    Each replacement is atomic. Readers can see a mixture of versions between
    replacements. On failure, attempt to restore the previous bytes and permissions
    or remove new files in reverse order. Skip destinations that have disappeared
    or no longer refer to the staged files. Newly created directories remain.

    Args:
        root: Repository directory that must contain every destination.
        outputs: Repository-relative paths and bytes in the intended write order.
        preserve_mode: Keep existing permission bits when formatting source files.
            Defaults to mode 0o644 for generated files. New files also use 0o644.

    Raises:
        GenerationError: A path is unsafe or a file operation failed. The error
            lists any failures to restore destinations or remove temporary files.
        OSError: Root resolution failed before staging.
        BaseException: Other failures, including interrupts, propagate after rollback
            if restoration and cleanup succeed.
    """
    root = root.resolve()
    staged: dict[Path, Path] = {}
    originals: dict[Path, tuple[bytes, int] | None] = {}
    attempted: dict[Path, os.stat_result] = {}
    temporary_files: list[Path] = []
    try:
        for path, content in outputs.items():
            destination = root / path
            if path.is_absolute() or ".." in path.parts or destination.resolve() != destination:
                raise GenerationError(f"{path}: expected a relative path without symlinks")
            destination.parent.mkdir(parents=True, exist_ok=True)
            mode = 0o644
            try:
                info = destination.lstat()
            except FileNotFoundError:
                originals[path] = None
            else:
                if not stat.S_ISREG(info.st_mode):
                    raise GenerationError(f"{path}: expected a regular file")
                previous_mode = stat.S_IMODE(info.st_mode)
                originals[path] = (destination.read_bytes(), previous_mode)
                if preserve_mode:
                    mode = previous_mode
            staged[path] = _stage_file(destination, content, mode, temporary_files)

        for path, temporary in staged.items():
            # An interrupt can arrive just after the rename, before any success flag is set.
            attempted[path] = temporary.stat()
            os.replace(temporary, root / path)
    except BaseException as error:
        failures = []
        try:
            for relative, replacement in reversed(attempted.items()):
                try:
                    _restore_replacement(
                        root / relative, replacement, originals[relative], temporary_files
                    )
                except OSError as failure:
                    failures.append(f"could not restore {relative}: {failure}")
        finally:
            # Successful renames consume their temporary files. Report any cleanup
            # errors alongside the update and rollback failures that caused them.
            for temporary in temporary_files:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as failure:
                    failures.append(f"could not remove {temporary.relative_to(root)}: {failure}")
        if failures or isinstance(error, OSError):
            message = f"could not update {path}: {str(error) or type(error).__name__}"
            raise GenerationError("\n".join([message, *failures])) from error
        raise


def generate(root: Path) -> dict[Path, bytes]:
    """Build and validate the distributions before replacing them and the product list.

    Each replacement sets the file mode to 0o644, regardless of the previous mode.

    Args:
        root: Repository whose source data has already passed validation.

    Returns:
        The four repository-relative paths and the bytes written to each.

    Raises:
        RepositoryError: An input or schema cannot be read as JSON.
        KeyError: A required field, registry entry, or schema is missing.
        TypeError: An input has the wrong structure or contains incomparable values.
        ValueError: A measurement is empty, a document cannot be encoded or decoded,
            or a schema URI cannot be parsed.
        CannotDetermineSpecification: A schema with an ID omits its dialect.
        UnknownDialect: A schema declares an unsupported dialect.
        Unresolvable: A schema reference cannot be resolved.
        UnknownType: A schema uses an unsupported type name.
        GenerationError: Hashing, validation, or writing failed. The error includes
            any restoration and temporary file cleanup failures.
        OSError: Root resolution failed before staging.
        KeyboardInterrupt: An interruption during replacement triggers rollback.
    """
    outputs = build_artifacts(root)
    _validate_dataset_documents(root, outputs)
    _write_transaction(root, outputs)
    return outputs
