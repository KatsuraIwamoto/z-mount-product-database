"""Validate repository inputs before comparing the generated distributions and product list."""

from __future__ import annotations

from pathlib import Path

from z_mount_product_database.repository import JsonObject, adapter_record_paths, record_paths
from z_mount_product_database.validation.common import Diagnostic, _relative
from z_mount_product_database.validation.generated import _generated_diagnostics
from z_mount_product_database.validation.records import (
    _adapter_record_semantics,
    _lens_mount_system_diagnostics,
    _load_record_set,
    _official_name_diagnostics,
    _record_semantics,
)
from z_mount_product_database.validation.registries import (
    _load_mount_registry,
    _load_registry,
    _registry_record_diagnostics,
    _registry_usage_diagnostics,
)
from z_mount_product_database.validation.research import (
    _load_research_set,
    _research_results_for_cross_checks,
    _research_source_metadata_diagnostics,
)
from z_mount_product_database.validation.schemas import (
    SCHEMA_PATHS,
    _configuration_diagnostics,
    _schema_registry,
    _schema_set_diagnostics,
)

__all__ = ["Diagnostic", "validate_repository"]


def validate_repository(root: Path, *, include_generated: bool = True) -> list[Diagnostic]:
    """Validate source data before checking the committed artifacts.

    Args:
        root: Repository root containing configuration, schemas, and product data.
        include_generated: Defaults to True to compare artifacts after the inputs pass.
            Generation sets this to False before replacing the artifacts.

    Returns:
        Unique diagnostics sorted by path and message, or an empty list on success.
        Invalid schema structures or reference target types stop validation before
        any product data is checked.

    Raises:
        RepositoryError: An input or distribution cannot be read as a JSON object.
        OSError: Dataset directories cannot be compared or a committed artifact cannot be read.
        GenerationError: A dataset payload cannot be canonicalized for hashing.
        Unresolvable: A reference needed to validate a document cannot be resolved.
        UnknownType: A schema uses an unsupported type name during validation.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    schemas, registry = _schema_registry(root)
    diagnostics, can_validate = _schema_set_diagnostics(root, schemas, registry)
    if not can_validate:
        return sorted(diagnostics)
    configuration_errors, data_version_date = _configuration_diagnostics(root, schemas)
    diagnostics.extend(configuration_errors)
    expected_schema_paths = {root / "schemas" / path for path in SCHEMA_PATHS}
    actual_schema_paths = set((root / "schemas").rglob("*.schema.json"))
    for path in sorted(actual_schema_paths - expected_schema_paths):
        diagnostics.append(Diagnostic(_relative(root, path), "obsolete or unsupported schema"))

    supported_record_paths = {*record_paths(root), *adapter_record_paths(root)}
    records_root = root / "data" / "records"
    actual_record_paths = set(records_root.rglob("*.json"))
    # Match the two directory levels followed by the record loaders. Following links
    # recursively below the brands could loop back to an ancestor.
    for dataset in ("lenses", "adapters"):
        directory = records_root / dataset
        for candidate in (directory, *directory.glob("*")):
            if candidate.is_symlink() and candidate.is_dir():
                actual_record_paths.update(candidate.rglob("*.json"))
    for path in sorted(actual_record_paths - supported_record_paths):
        diagnostics.append(
            Diagnostic(
                _relative(root, path),
                "records must be data/records/<lenses|adapters>/<brand-id>/<record-id>.json",
            )
        )
    lens_records, lens_record_diagnostics = _load_record_set(
        root,
        Path("data/records/lenses"),
        schemas["lenses/product-record.schema.json"],
        registry,
        "lens-dataset product",
    )
    diagnostics.extend(lens_record_diagnostics)
    diagnostics.extend(_official_name_diagnostics(root, lens_records))
    lens_ids = {
        record_id
        for record_id, (_path, record) in lens_records.items()
        if record.get("productType") == "lens"
    }
    for path, record in lens_records.values():
        diagnostics.extend(_record_semantics(root, path, record, lens_ids))

    adapter_records, adapter_record_diagnostics = _load_record_set(
        root,
        Path("data/records/adapters"),
        schemas["adapters/adapter-record.schema.json"],
        registry,
        "mount adapter",
    )
    diagnostics.extend(adapter_record_diagnostics)
    diagnostics.extend(_official_name_diagnostics(root, adapter_records))

    manufacturers, brands, registry_diagnostics = _load_registry(
        root,
        schemas["internal/product-manufacturer-brand-registry.schema.json"],
        registry,
    )
    diagnostics.extend(registry_diagnostics)
    diagnostics.extend(_registry_record_diagnostics(root, lens_records, manufacturers, brands))
    diagnostics.extend(_registry_record_diagnostics(root, adapter_records, manufacturers, brands))

    mount_system_ids, mount_registry_diagnostics = _load_mount_registry(
        root,
        schemas["internal/mount-system-registry.schema.json"],
        registry,
    )
    diagnostics.extend(mount_registry_diagnostics)
    for path, record in lens_records.values():
        diagnostics.extend(_lens_mount_system_diagnostics(root, path, record, mount_system_ids))
    for path, record in adapter_records.values():
        diagnostics.extend(_adapter_record_semantics(root, path, record, mount_system_ids))

    checked_results: dict[Path, JsonObject] = {}
    for dataset, records in (("lenses", lens_records), ("adapters", adapter_records)):
        results, research_diagnostics = _load_research_set(
            root,
            Path("research/results") / dataset,
            schemas[f"{dataset}/research-result.schema.json"],
            registry,
            records,
            manufacturers,
            brands,
            data_version_date,
        )
        checked_results.update(results)
        diagnostics.extend(research_diagnostics)
    research_results, layout_diagnostics = _research_results_for_cross_checks(root, checked_results)
    diagnostics.extend(layout_diagnostics)
    diagnostics.extend(_research_source_metadata_diagnostics(research_results))
    diagnostics.extend(
        _registry_usage_diagnostics(
            research_results,
            lens_records,
            adapter_records,
            manufacturers,
            brands,
            mount_system_ids,
        )
    )
    if include_generated and not diagnostics:
        diagnostics.extend(
            _generated_diagnostics(root, schemas, registry, manufacturers, brands, mount_system_ids)
        )
    return sorted(set(diagnostics))
