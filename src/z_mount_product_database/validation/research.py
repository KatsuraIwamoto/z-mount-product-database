"""Check research decisions, source metadata, and field coverage in research results."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from referencing import Registry

from z_mount_product_database.repository import JsonObject, load_json
from z_mount_product_database.validation.common import Diagnostic, _json_object, _relative
from z_mount_product_database.validation.records import PRODUCT_TYPE_FIELD_PREFIXES
from z_mount_product_database.validation.schemas import _schema_diagnostics
from z_mount_product_database.validation.urls import _url_diagnostics

LENS_RESEARCH_COVERAGE_PATHS = (
    "productType",
    "identity",
    "identity.modelNumberOptions",
    "identity.alternateNames",
    "identity.variants",
    "lifecycle",
    "officialProductPages",
    "mount",
    "mount.electronicContacts",
    "mount.adapter",
    "physical.dimensionMeasurements",
    "physical.weightMeasurements",
    "physical.officialEnvironmentalProtectionClaims",
    "physical.filterInterfaces",
    "physical.tripodSupport",
    "physical.externalLengthDuringZoom",
    "physical.externalLengthDuringFocus",
    "physical.isRetractableForStorage",
    "physical.frontAccessoryInterface",
    "controls",
    "accessories",
    "electronicServices",
    "lens.focalLength",
    "lens.aperture",
    "lens.anglesOfView",
    "lens.coverage",
    "lens.imageCircleDiameters",
    "lens.opticalConstruction",
    "lens.specialElements",
    "lens.coatings",
    "lens.focus",
    "lens.zoom",
    "lens.stabilization",
    "lens.specialized",
    "teleconverter.coverage",
    "teleconverter.magnification",
    "teleconverter.apertureLossStops",
    "teleconverter.supportsAutofocus",
    "teleconverter.opticalConstruction",
    "teleconverter.specialElements",
    "teleconverter.coatings",
    "teleconverter.compatibleLensIds",
    "pinhole.coverage",
    "pinhole.focalLength",
    "pinhole.imagingModes",
    "pinhole.anglesOfView",
)
ADAPTER_RESEARCH_COVERAGE_PATHS = (
    "identity",
    "identity.modelNumberOptions",
    "identity.alternateNames",
    "identity.variants",
    "lifecycle",
    "officialProductPages",
    "mountConfigurations",
    "electronics",
    "electronicServices",
    "conversionOptics",
    "mechanisms",
    "physical.dimensionMeasurements",
    "physical.weightMeasurements",
    "physical.officialEnvironmentalProtectionClaims",
    "physical.tripodSupport",
)

# Editorial eligibility and source priority are defined in docs/ja/research.md.
MAJOR_RETAILER_HOSTS = frozenset({"bhphotovideo.com", "www.bhphotovideo.com"})
MAJOR_RETAILER_IMAGE_HOSTS = MAJOR_RETAILER_HOSTS | {"static.bhphoto.com"}
RETAILER_IMAGE_COVERAGE_PATHS = frozenset(
    {
        "accessories",
        "controls",
        "conversionOptics",
        "electronics",
        "identity",
        "identity.alternateNames",
        "identity.modelNumberOptions",
        "identity.variants",
        "lens.aperture",
        "lens.focalLength",
        "lens.focus",
        "lens.specialized",
        "lens.stabilization",
        "lens.zoom",
        "mechanisms",
        "mount",
        "mount.adapter",
        "mount.electronicContacts",
        "mountConfigurations",
        "physical.externalLengthDuringFocus",
        "physical.externalLengthDuringZoom",
        "physical.filterInterfaces",
        "physical.frontAccessoryInterface",
        "physical.isRetractableForStorage",
        "physical.tripodSupport",
        "pinhole.focalLength",
        "pinhole.imagingModes",
        "productType",
        "teleconverter.apertureLossStops",
        "teleconverter.magnification",
    }
)


def _research_results_for_cross_checks(
    root: Path, checked: dict[Path, JsonObject]
) -> tuple[dict[Path, JsonObject], list[Diagnostic]]:
    """Collect results at the expected depth and report unexpected paths.

    Args:
        root: Repository root containing the research directories.
        checked: Results already validated in supported datasets, keyed by relative path.

    Returns:
        Results from every dataset keyed by the repository-relative paths found on disk,
        plus diagnostics for unexpected JSON paths found by the recursive scan. That scan
        skips linked directories. The fixed-depth scan follows links so cross-dataset
        checks also see results in linked directories.

    Raises:
        RepositoryError: An additional result cannot be read as a JSON object.
        OSError: Two differently spelled dataset directories cannot be compared.
    """
    base = Path("research/results")
    directory = root / base
    diagnostics = [
        Diagnostic(
            _relative(root, path),
            "research results must be research/results/<lenses|adapters>/"
            "<brand-id>/<result-id>.json",
        )
        for path in sorted(directory.rglob("*.json"))
        if path.relative_to(root) not in checked
    ]
    results: dict[Path, JsonObject] = {}
    for path in sorted(directory.glob("*/*/*.json")):
        relative = path.relative_to(root)
        result = checked.get(relative)
        if result is None:
            # Reuse a result under a spelling such as Lenses only if both names
            # refer to the same directory. Case-sensitive systems can have both.
            dataset, brand, filename = path.relative_to(directory).parts
            canonical = dataset.lower()
            alias = base / canonical / brand / filename
            if alias in checked and (directory / dataset).samefile(directory / canonical):
                result = checked[alias]
        if result is None:
            result = _json_object(load_json(path), relative.as_posix())
        results[relative] = result
    return results, diagnostics


def _load_research_set(
    root: Path,
    relative_directory: Path,
    schema: JsonObject,
    registry: Registry[Any],
    records: dict[str, tuple[Path, JsonObject]],
    manufacturers: dict[str, str],
    brands: dict[str, str],
    data_version_date: date | None,
) -> tuple[dict[Path, JsonObject], list[Diagnostic]]:
    """Read and validate one dataset in path order before checking the next dataset.

    Args:
        root: Repository root used to display canonical record paths.
        relative_directory: Dataset directory relative to the repository root.
        schema: Research result schema for this dataset.
        registry: Schema resources used to resolve references.
        records: Canonical record paths and contents keyed by product ID.
        manufacturers: Registered manufacturer names keyed by ID.
        brands: Registered brand names keyed by ID.
        data_version_date: Latest allowed review date, or None for an invalid data version.

    Returns:
        Results keyed by repository-relative path for reuse in source and registry
        checks, plus diagnostics for layout, contents, and record links.

    Raises:
        RepositoryError: A research result cannot be read as a JSON object.
        Unresolvable: A schema reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name during validation.
        ValueError: A schema URI cannot be parsed or a paired record path is outside the root.
    """
    directory = root / relative_directory
    supported = set(directory.glob("*/*.json"))
    # Start at the dataset itself because a recursive scan from its parent skips symlinks.
    diagnostics = [
        Diagnostic(
            _relative(root, path),
            f"research results must be {relative_directory.as_posix()}/<brand-id>/<result-id>.json",
        )
        for path in sorted(directory.rglob("*.json"))
        if path not in supported
    ]
    results: dict[Path, JsonObject] = {}
    result_ids: set[str] = set()
    included_by_record: dict[str, str] = {}
    for path in sorted(supported):
        display_path = _relative(root, path)
        result = _json_object(load_json(path), display_path)
        results[path.relative_to(root)] = result
        diagnostics.extend(_schema_diagnostics(result, schema, registry, display_path))
        reviewed_on = result.get("reviewedOn")
        reviewed_date: date | None = None
        if isinstance(reviewed_on, str):
            try:
                reviewed_date = date.fromisoformat(reviewed_on)
            except ValueError:
                pass
            else:
                if data_version_date is not None and reviewed_date > data_version_date:
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/reviewedOn",
                            "must not be later than config/versions.json dataVersion",
                        )
                    )
        result_id = result.get("id")
        if isinstance(result_id, str):
            if result_id in result_ids:
                diagnostics.append(Diagnostic(display_path, f"duplicate result id {result_id!r}"))
            result_ids.add(result_id)
            if path.stem != result_id:
                diagnostics.append(Diagnostic(display_path, "id must equal the filename stem"))
        subject = result.get("subject")
        if isinstance(subject, dict):
            manufacturer_id = subject.get("manufacturerId")
            brand_id = subject.get("brandId")
            if isinstance(manufacturer_id, str) and manufacturer_id not in manufacturers:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/subject/manufacturerId",
                        f"manufacturer ID {manufacturer_id!r} is not registered",
                    )
                )
            expected_directory = "unattributed" if brand_id is None else brand_id
            if isinstance(brand_id, str) and brand_id not in brands:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/subject/brandId",
                        f"brand ID {brand_id!r} is not registered",
                    )
                )
            elif path.parent.name != expected_directory:
                diagnostics.append(
                    Diagnostic(display_path, f"brand directory must be {expected_directory!r}")
                )
        sources = result.get("sources")
        if isinstance(sources, list):
            seen_urls: set[str] = set()
            for index, source in enumerate(sources):
                url = source.get("url") if isinstance(source, dict) else None
                if not isinstance(url, str):
                    continue
                url_path = f"{display_path}/sources/{index}/url"
                if url in seen_urls:
                    diagnostics.append(Diagnostic(url_path, "source URLs must be unique"))
                seen_urls.add(url)
                diagnostics.extend(_url_diagnostics(url, url_path))
        decision = result.get("decision")
        if not isinstance(decision, dict) or decision.get("status") != "included":
            continue
        record_id = decision.get("recordId")
        if not isinstance(record_id, str):
            continue
        if result_id != record_id:
            diagnostics.append(Diagnostic(display_path, "included result id must equal recordId"))
        if record_id in included_by_record:
            diagnostics.append(
                Diagnostic(display_path, f"record {record_id!r} has multiple included results")
            )
        included_by_record[record_id] = display_path
        record_entry = records.get(record_id)
        if record_entry is None:
            diagnostics.append(Diagnostic(display_path, f"recordId {record_id!r} does not resolve"))
            continue
        if reviewed_date is not None:
            diagnostics.extend(
                _lifecycle_review_diagnostics(
                    root,
                    record_entry[0],
                    record_entry[1],
                    reviewed_date,
                )
            )
        product_type = record_entry[1].get("productType")
        if isinstance(product_type, str) and isinstance(sources, list):
            expected_prefix = f"{product_type}."
            for source_index, source in enumerate(sources):
                checked = source.get("checked") if isinstance(source, dict) else None
                if not isinstance(checked, list):
                    continue
                for checked_index, field_path in enumerate(checked):
                    if (
                        isinstance(field_path, str)
                        and field_path.startswith(PRODUCT_TYPE_FIELD_PREFIXES)
                        and not field_path.startswith(expected_prefix)
                    ):
                        diagnostics.append(
                            Diagnostic(
                                f"{display_path}/sources/{source_index}/checked/{checked_index}",
                                f"field path {field_path!r} does not apply to {product_type!r}",
                            )
                        )
        canonical_identity = record_entry[1].get("identity")
        if isinstance(subject, dict) and isinstance(canonical_identity, dict):
            for research_key, canonical_key in (
                ("manufacturerId", "manufacturerId"),
                ("brandId", "brandId"),
                ("name", "productName"),
            ):
                if subject.get(research_key) != canonical_identity.get(canonical_key):
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/subject/{research_key}",
                            f"must match canonical identity.{canonical_key}",
                        )
                    )
        coverage_paths = (
            ADAPTER_RESEARCH_COVERAGE_PATHS
            if relative_directory.name == "adapters"
            else LENS_RESEARCH_COVERAGE_PATHS
        )
        diagnostics.extend(
            _research_coverage_diagnostics(
                display_path,
                record_entry[1],
                sources,
                coverage_paths,
            )
        )
    for record_id in sorted(set(records) - set(included_by_record)):
        diagnostics.append(
            Diagnostic(
                relative_directory.as_posix(),
                f"record {record_id!r} has no included research result",
            )
        )
    return results, diagnostics


def _research_source_metadata_diagnostics(results: dict[Path, JsonObject]) -> list[Diagnostic]:
    """Report retired source classifications and conflicting metadata for a shared URL.

    Args:
        results: Research results keyed by repository-relative path.

    Returns:
        Diagnostics for offending sources, or an empty list when metadata is consistent.
    """
    diagnostics: list[Diagnostic] = []
    sources_by_url: dict[str, list[tuple[str, str, str, str]]] = {}
    for path, result in results.items():
        display_path = path.as_posix()
        sources = result.get("sources")
        if not isinstance(sources, list):
            continue
        for index, source in enumerate(sources):
            if not isinstance(source, dict):
                continue
            url = source.get("url")
            relationship = source.get("publisherRelationship")
            source_type = source.get("sourceType")
            if not (
                isinstance(url, str)
                and isinstance(relationship, str)
                and isinstance(source_type, str)
            ):
                continue
            source_path = f"{display_path}/sources/{index}"
            # The published 1.0.0 schemas still allow this value, even for decision-only sources.
            if relationship == "authorized-retailer":
                diagnostics.append(
                    Diagnostic(
                        f"{source_path}/publisherRelationship",
                        "use 'retailer' for retail sources",
                    )
                )
            sources_by_url.setdefault(url, []).append(
                (path.parent.name, relationship, source_type, source_path)
            )

    for url, entries in sorted(sources_by_url.items()):
        if len(entries) < 2:
            continue
        # A catalog has one page type, but its publisher can make one brand and distribute another.
        source_types = {source_type for _, _, source_type, _ in entries}
        groups: dict[str, dict[tuple[str, str], list[str]]] = {}
        for brand, relationship, source_type, source_path in entries:
            group = brand if len(source_types) == 1 else ""
            metadata = groups.setdefault(group, {})
            metadata.setdefault((relationship, source_type), []).append(source_path)
        for metadata in groups.values():
            if len(metadata) < 2:
                continue
            first_path = min(path for paths in metadata.values() for path in paths)
            values = ", ".join(
                f"{relationship}/{source_type}" for relationship, source_type in sorted(metadata)
            )
            diagnostics.append(
                Diagnostic(
                    first_path,
                    f"source URL {url!r} has inconsistent metadata: {values}",
                )
            )
    return diagnostics


def _field_value(value: Any, field_path: str) -> Any:
    """Look up the canonical value covered by a research field path.

    Args:
        value: Object at the start of the lookup.
        field_path: Dot-separated sequence of object keys.

    Returns:
        The stored value, including False, zero, or an empty list. Returns None for
        JSON null, a missing key, or a step that would require indexing a non-object.
    """
    current = value
    for part in field_path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def _contains_canonical_fact(value: Any) -> bool:
    """Decide whether a field contains a fact that requires source coverage.

    Args:
        value: Canonical field value, possibly a nested object or list.

    Returns:
        True for a non-null scalar or an explicitly empty list, including either
        inside a container. Returns False for null, empty objects, and containers
        with no such facts.
    """
    if value is None:
        return False
    if isinstance(value, dict):
        return any(_contains_canonical_fact(child) for child in value.values())
    if isinstance(value, list):
        return not value or any(_contains_canonical_fact(child) for child in value)
    return True


def _accepted_checked_paths(source: Any) -> set[str]:
    """Filter the recorded checked paths by publisher role and, for retailers, host and type.

    This check uses source metadata only. Reviewers verify the page or image content.

    Args:
        source: A research source, which may not have passed schema validation.

    Returns:
        Eligible entries from `checked`, or an empty set when none qualify.
    """
    if not isinstance(source, dict):
        return set()
    checked = source.get("checked")
    if not isinstance(checked, list):
        return set()
    paths = {field_path for field_path in checked if isinstance(field_path, str)}
    relationship = source.get("publisherRelationship")
    if relationship in ("manufacturer-or-brand", "authorized-distributor"):
        return paths
    if relationship == "crowdfunding-platform":
        return paths - {"officialProductPages"}
    url = source.get("url")
    if relationship != "retailer" or not isinstance(url, str):
        return set()
    is_image = source.get("sourceType") == "image"
    allowed_hosts = MAJOR_RETAILER_IMAGE_HOSTS if is_image else MAJOR_RETAILER_HOSTS
    try:
        if urlsplit(url).hostname not in allowed_hosts:
            return set()
    except ValueError:
        return set()
    if is_image:
        return paths & RETAILER_IMAGE_COVERAGE_PATHS
    return paths - {"officialProductPages"}


def _lifecycle_review_diagnostics(
    root: Path,
    record_path: Path,
    record: JsonObject,
    reviewed_date: date,
) -> list[Diagnostic]:
    """Check announcement and designation observation dates against the paired review.

    Args:
        root: Repository root for displaying the record path.
        record_path: Canonical file paired with the research result.
        record: Product whose lifecycle dates are being checked.
        reviewed_date: Date the paired research result was reviewed.

    Returns:
        Diagnostics for dates after the review, or an empty list if none are later.
        The schema handles malformed dates.

    Raises:
        ValueError: The record path is outside the repository root.
    """
    lifecycle = record.get("lifecycle")
    if not isinstance(lifecycle, dict):
        return []

    dated_fields: list[tuple[str, Any]] = [
        ("announcementDate", lifecycle.get("announcementDate")),
    ]
    official_designations = lifecycle.get("officialDesignations")
    if isinstance(official_designations, list):
        dated_fields.extend(
            (f"officialDesignations/{index}/observedOn", designation.get("observedOn"))
            for index, designation in enumerate(official_designations)
            if isinstance(designation, dict)
        )

    display_path = _relative(root, record_path)
    diagnostics: list[Diagnostic] = []
    for field_path, value in dated_fields:
        if not isinstance(value, str):
            continue
        try:
            value_date = date.fromisoformat(value)
        except ValueError:
            continue
        if value_date > reviewed_date:
            diagnostics.append(
                Diagnostic(
                    f"{display_path}/lifecycle/{field_path}",
                    "must not be later than paired research reviewedOn",
                )
            )
    return diagnostics


def _research_coverage_diagnostics(
    display_path: str,
    record: JsonObject,
    sources: Any,
    coverage_paths: tuple[str, ...],
) -> list[Diagnostic]:
    """Match canonical field groups and official URLs to eligible checked paths and source URLs.

    Args:
        display_path: Repository-relative research result path for diagnostics.
        record: Canonical product record supported by the research.
        sources: Recorded evidence, treated as empty if it is not a list.
        coverage_paths: Exact field groups to check for this dataset.

    Returns:
        Diagnostics for uncovered field groups and official pages without a matching
        checked URL, or an empty list on success. A declared specialization needs a
        matching checked path even when all of its details are unknown.
    """
    source_list = sources if isinstance(sources, list) else []
    checked_paths = {
        field_path for source in source_list for field_path in _accepted_checked_paths(source)
    }
    diagnostics: list[Diagnostic] = []
    for field_path in coverage_paths:
        field_value = _field_value(record, field_path)
        if field_path == "officialProductPages":
            for page in field_value if isinstance(field_value, list) else []:
                url = page.get("url") if isinstance(page, dict) else None
                if not isinstance(url, str):
                    continue
                if any(
                    isinstance(source, dict)
                    and source.get("url") == url
                    and "officialProductPages" in _accepted_checked_paths(source)
                    for source in source_list
                ):
                    continue
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/sources",
                        f"official product page {url!r} has no matching checked source",
                    )
                )
            continue
        presence_is_fact = (
            field_path == "lens.specialized" and isinstance(field_value, dict) and bool(field_value)
        )
        if not presence_is_fact and not _contains_canonical_fact(field_value):
            continue
        if field_path in checked_paths:
            continue
        diagnostics.append(
            Diagnostic(
                f"{display_path}/sources",
                f"canonical field group {field_path!r} has no checked source coverage",
            )
        )
    return diagnostics
