"""Check manufacturer, brand, and mount-system registries against records and research."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from referencing import Registry

from z_mount_product_database.repository import JsonObject, load_json
from z_mount_product_database.validation.common import Diagnostic, _json_object, _relative
from z_mount_product_database.validation.schemas import _schema_diagnostics


def _load_mount_registry(
    root: Path,
    schema: JsonObject,
    registry: Registry[Any],
) -> tuple[dict[str, str], list[Diagnostic]]:
    """Load the mount registry and check its entries and required Nikon Z mount.

    Args:
        root: Repository root containing the mount registry.
        schema: Internal schema for the mount registry.
        registry: Local resources used to resolve schema references.

    Returns:
        Mount names keyed by ID and any validation diagnostics. A missing or non-string
        name maps to an empty string so references to that ID can still be checked.

    Raises:
        RepositoryError: The registry file cannot be read as a JSON object.
        Unresolvable: A schema reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name during validation.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    display_path = "data/mount-system-registry.json"
    document = _json_object(load_json(root / display_path), display_path)
    diagnostics = _schema_diagnostics(document, schema, registry, display_path)
    mount_systems: dict[str, str] = {}
    names: set[str] = set()
    entries = document.get("mountSystems")
    if isinstance(entries, list):
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            entry_id = entry.get("id")
            name = entry.get("name")
            if isinstance(entry_id, str):
                if entry_id in mount_systems:
                    diagnostics.append(
                        Diagnostic(f"{display_path}/mountSystems/{index}/id", "id must be unique")
                    )
                mount_systems[entry_id] = name if isinstance(name, str) else ""
            if isinstance(name, str):
                if name in names:
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/mountSystems/{index}/name",
                            "name must be unique",
                        )
                    )
                names.add(name)
    if "nikon-z" not in mount_systems:
        diagnostics.append(Diagnostic(display_path, "mount system 'nikon-z' is required"))
    return mount_systems, diagnostics


def _load_registry(
    root: Path,
    schema: JsonObject,
    registry: Registry[Any],
) -> tuple[dict[str, str], dict[str, str], list[Diagnostic]]:
    """Index manufacturers and brands and check uniqueness within each list.

    Args:
        root: Repository root containing the manufacturer and brand registry.
        schema: Internal schema for the combined registry.
        registry: Local resources used to resolve schema references.

    Returns:
        Separate manufacturer and brand name mappings keyed by ID, followed by any
        diagnostics. Only entries with a string ID and a string name enter the mappings.

    Raises:
        RepositoryError: The registry file cannot be read as a JSON object.
        Unresolvable: A schema reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name during validation.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    display_path = "data/product-manufacturer-brand-registry.json"
    document = _json_object(load_json(root / display_path), display_path)
    diagnostics = _schema_diagnostics(document, schema, registry, display_path)
    indexes: list[dict[str, str]] = []
    for field in ("manufacturers", "brands"):
        entries = document.get(field)
        by_id: dict[str, str] = {}
        names: set[str] = set()
        ids: set[str] = set()
        if isinstance(entries, list):
            for index, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    continue
                entry_id = entry.get("id")
                name = entry.get("name")
                if isinstance(entry_id, str):
                    if entry_id in ids:
                        diagnostics.append(
                            Diagnostic(f"{display_path}/{field}/{index}/id", "id must be unique")
                        )
                    ids.add(entry_id)
                if isinstance(name, str):
                    if name in names:
                        diagnostics.append(
                            Diagnostic(
                                f"{display_path}/{field}/{index}/name",
                                "name must be unique",
                            )
                        )
                    names.add(name)
                if isinstance(name, str) and isinstance(entry_id, str):
                    by_id[entry_id] = name
        indexes.append(by_id)
    return indexes[0], indexes[1], diagnostics


def _registry_record_diagnostics(
    root: Path,
    records: dict[str, tuple[Path, JsonObject]],
    manufacturers: dict[str, str],
    brands: dict[str, str],
) -> list[Diagnostic]:
    """Check product identities and brand directories against the shared registry.

    Args:
        root: Repository root for displaying record paths.
        records: Canonical file paths and records keyed by product ID.
        manufacturers: Registered manufacturer names keyed by ID.
        brands: Registered brand names keyed by ID, including brands for alternate names.

    Returns:
        Diagnostics for unknown manufacturers or brands and misplaced product files,
        or an empty list when all references and directories match.

    Raises:
        ValueError: A record path is outside the repository root.
    """
    diagnostics: list[Diagnostic] = []
    for path, record in records.values():
        display_path = _relative(root, path)
        identity = record.get("identity")
        if not isinstance(identity, dict):
            continue
        manufacturer_id = identity.get("manufacturerId")
        brand_id = identity.get("brandId")
        if isinstance(manufacturer_id, str) and manufacturer_id not in manufacturers:
            diagnostics.append(
                Diagnostic(
                    f"{display_path}/identity/manufacturerId",
                    f"manufacturer ID {manufacturer_id!r} is not registered",
                )
            )
        if isinstance(brand_id, str):
            if brand_id not in brands:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/identity/brandId",
                        f"brand ID {brand_id!r} is not registered",
                    )
                )
            elif path.parent.name != brand_id:
                diagnostics.append(
                    Diagnostic(display_path, f"brand directory must be {brand_id!r}")
                )
        alternate_names = identity.get("alternateNames")
        if isinstance(alternate_names, list):
            for index, alternate_name in enumerate(alternate_names):
                alternate_brand_id = (
                    alternate_name.get("brandId") if isinstance(alternate_name, dict) else None
                )
                if isinstance(alternate_brand_id, str) and alternate_brand_id not in brands:
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/identity/alternateNames/{index}/brandId",
                            f"brand ID {alternate_brand_id!r} is not registered",
                        )
                    )
    return diagnostics


def _registry_usage_diagnostics(
    research_results: dict[Path, JsonObject],
    lens_records: dict[str, tuple[Path, JsonObject]],
    adapter_records: dict[str, tuple[Path, JsonObject]],
    manufacturers: dict[str, str],
    brands: dict[str, str],
    mount_systems: dict[str, str],
) -> list[Diagnostic]:
    """Find registry entries unused by both canonical records and research candidates.

    Args:
        research_results: Research results keyed by repository-relative path.
        lens_records: Lens record paths and contents keyed by product ID.
        adapter_records: Adapter record paths and contents keyed by product ID.
        manufacturers: Registered manufacturer names keyed by ID.
        brands: Registered brand names keyed by ID.
        mount_systems: Registered mount system names keyed by ID.

    Returns:
        One diagnostic per unused ID, or an empty list when every ID is used.
    """
    used_manufacturers: set[str] = set()
    used_brands: set[str] = set()
    used_mount_systems: set[str] = set()

    for _path, record in (*lens_records.values(), *adapter_records.values()):
        identity = record.get("identity")
        if isinstance(identity, dict):
            manufacturer_id = identity.get("manufacturerId")
            brand_id = identity.get("brandId")
            if isinstance(manufacturer_id, str):
                used_manufacturers.add(manufacturer_id)
            if isinstance(brand_id, str):
                used_brands.add(brand_id)
            alternate_names = identity.get("alternateNames")
            if isinstance(alternate_names, list):
                for alternate_name in alternate_names:
                    alternate_brand_id = (
                        alternate_name.get("brandId") if isinstance(alternate_name, dict) else None
                    )
                    if isinstance(alternate_brand_id, str):
                        used_brands.add(alternate_brand_id)

        mount = record.get("mount")
        if isinstance(mount, dict):
            system_id = mount.get("systemId")
            if isinstance(system_id, str):
                used_mount_systems.add(system_id)
            adapter = mount.get("adapter")
            native_mount_system_id = (
                adapter.get("nativeMountSystemId") if isinstance(adapter, dict) else None
            )
            if isinstance(native_mount_system_id, str):
                used_mount_systems.add(native_mount_system_id)

        mount_configurations = record.get("mountConfigurations")
        if isinstance(mount_configurations, list):
            for configuration in mount_configurations:
                if not isinstance(configuration, dict):
                    continue
                for field in ("lensSideMountSystemId", "cameraSideMountSystemId"):
                    mount_system_id = configuration.get(field)
                    if isinstance(mount_system_id, str):
                        used_mount_systems.add(mount_system_id)

    for result in research_results.values():
        subject = result.get("subject")
        if not isinstance(subject, dict):
            continue
        manufacturer_id = subject.get("manufacturerId")
        brand_id = subject.get("brandId")
        if isinstance(manufacturer_id, str):
            used_manufacturers.add(manufacturer_id)
        if isinstance(brand_id, str):
            used_brands.add(brand_id)

    diagnostics = [
        Diagnostic(
            "data/product-manufacturer-brand-registry.json/manufacturers",
            f"unused manufacturer ID {entry_id!r}",
        )
        for entry_id in sorted(set(manufacturers) - used_manufacturers)
    ]
    diagnostics.extend(
        Diagnostic(
            "data/product-manufacturer-brand-registry.json/brands",
            f"unused brand ID {entry_id!r}",
        )
        for entry_id in sorted(set(brands) - used_brands)
    )
    diagnostics.extend(
        Diagnostic(
            "data/mount-system-registry.json/mountSystems",
            f"unused mount-system ID {entry_id!r}",
        )
        for entry_id in sorted(set(mount_systems) - used_mount_systems)
    )
    return diagnostics
