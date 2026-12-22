"""Check canonical product identities, names, specifications, and references."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from referencing import Registry

from z_mount_product_database.repository import JsonObject, load_json
from z_mount_product_database.validation.common import Diagnostic, _json_object, _relative
from z_mount_product_database.validation.schemas import _schema_diagnostics
from z_mount_product_database.validation.urls import _official_url_diagnostics

PRODUCT_TYPE_FIELD_PREFIXES = ("lens.", "teleconverter.", "pinhole.")
SPECIALIZED_PRODUCT_NAME_PATTERNS = (
    (re.compile(r"\b(?:cine|cinema)\b", re.IGNORECASE), "cinema"),
    (re.compile(r"\banamorphic\b", re.IGNORECASE), "anamorphic"),
    (re.compile(r"\bfisheye\b", re.IGNORECASE), "fisheye"),
    (re.compile(r"\bmacro\b", re.IGNORECASE), "macro"),
    (re.compile(r"\b(?:reflex|mirror lens)\b", re.IGNORECASE), "reflex"),
    (re.compile(r"\bprobe\b", re.IGNORECASE), "probe"),
)


def _walk_ranges(value: Any, path: str) -> list[Diagnostic]:
    """Find inverted ranges and optical group counts that exceed element counts.

    Args:
        value: Record or nested value to inspect.
        path: File and field path of that value.

    Returns:
        One diagnostic per inverted pair, or an empty list when no pairs are inverted.
        Both bounds must be numbers. Boolean values do not count as bounds.
    """
    diagnostics: list[Diagnostic] = []
    if isinstance(value, dict):
        for minimum_key, maximum_key in (
            ("minimum", "maximum"),
            ("minimumMm", "maximumMm"),
            ("minimumDiameterMm", "maximumDiameterMm"),
            ("groups", "elements"),
        ):
            minimum = value.get(minimum_key)
            maximum = value.get(maximum_key)
            # Python treats booleans as integers, but they are invalid measurement bounds.
            if (
                isinstance(minimum, int | float)
                and not isinstance(minimum, bool)
                and isinstance(maximum, int | float)
                and not isinstance(maximum, bool)
                and minimum > maximum
            ):
                diagnostics.append(Diagnostic(path, f"{minimum_key} must not exceed {maximum_key}"))
        for key, child in value.items():
            diagnostics.extend(_walk_ranges(child, f"{path}/{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            diagnostics.extend(_walk_ranges(child, f"{path}/{index}"))
    return diagnostics


def _official_name_key(value: str) -> str:
    """Normalize an official name for spelling comparisons within a brand and field.

    Args:
        value: Official name as recorded.

    Returns:
        A Unicode-normalized, case-folded key that ignores spaces and most punctuation
        while preserving meaningful symbols such as *, +, /, and &.
    """
    normalized = unicodedata.normalize("NFKC", value).casefold()
    lexical_symbols = {"*", "+", "/", "&"}
    return "".join(
        character
        for character in normalized
        if not character.isspace()
        and (not unicodedata.category(character).startswith("P") or character in lexical_symbols)
        and character not in {"®", "™", "℠"}
    )


def _walk_official_names(value: Any, path: str) -> list[tuple[str, str]]:
    """Collect official names by field so list positions do not affect comparisons.

    Args:
        value: Record or nested value to search.
        path: Dotted field path of the value, empty at the record root.

    Returns:
        Pairs of the enclosing field path and original spelling for each string
        officialName, or an empty list if there are none.
    """
    names: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "officialName" and isinstance(child, str):
                names.append((path, child))
            else:
                names.extend(_walk_official_names(child, f"{path}.{key}" if path else key))
    elif isinstance(value, list):
        for child in value:
            names.extend(_walk_official_names(child, path))
    return names


def _official_name_diagnostics(
    root: Path,
    records: dict[str, tuple[Path, JsonObject]],
) -> list[Diagnostic]:
    """Find trademark symbols and inconsistent spellings of the same official name.

    Args:
        root: Repository root for displaying record paths.
        records: Paths and canonical records keyed by product ID in one dataset.

    Returns:
        Diagnostics sorted by path and message, or an empty list. Spellings are
        compared only within the same brand and field.

    Raises:
        ValueError: A record path is outside the repository root.
    """
    variants: dict[tuple[str, str, str], dict[str, set[str]]] = {}
    diagnostics: list[Diagnostic] = []
    for record_path, record in records.values():
        identity = record.get("identity")
        brand = identity.get("brandId") if isinstance(identity, dict) else None
        if not isinstance(brand, str):
            continue
        display_path = _relative(root, record_path)
        for field_path, name in _walk_official_names(record, ""):
            normalized_name = _official_name_key(name)
            if any(symbol in name for symbol in ("®", "™", "℠")):
                diagnostics.append(
                    Diagnostic(
                        display_path,
                        f"{field_path} must omit trademark registration symbols: {name!r}",
                    )
                )
            key = (brand, field_path, normalized_name)
            entry = variants.setdefault(key, {})
            entry.setdefault(name, set()).add(display_path)

    for (brand, field_path, _key), spellings in sorted(variants.items()):
        if len(spellings) < 2:
            continue
        paths = sorted(path for spelling_paths in spellings.values() for path in spelling_paths)
        diagnostics.append(
            Diagnostic(
                paths[0],
                f"{brand} {field_path} has equivalent officialName spellings: "
                + ", ".join(repr(spelling) for spelling in sorted(spellings)),
            )
        )
    # Sort diagnostics by file path, breaking ties by message.
    return sorted(diagnostics, key=lambda diagnostic: (diagnostic.path, diagnostic.message))


def _walk_variant_references(
    value: Any,
    path: str,
    known_variant_ids: set[str],
) -> list[Diagnostic]:
    """Find references to variants the product does not declare.

    Args:
        value: Record field or nested value to search for variantId entries.
        path: File and field path of the value.
        known_variant_ids: Variant IDs declared by this product.

    Returns:
        A diagnostic at each unresolved string reference, or an empty list.
    """
    diagnostics: list[Diagnostic] = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}/{key}"
            if key == "variantId" and isinstance(child, str):
                if child not in known_variant_ids:
                    diagnostics.append(
                        Diagnostic(child_path, f"variantId {child!r} does not resolve")
                    )
            else:
                diagnostics.extend(_walk_variant_references(child, child_path, known_variant_ids))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            diagnostics.extend(
                _walk_variant_references(child, f"{path}/{index}", known_variant_ids)
            )
    return diagnostics


def _variant_diagnostics(record: JsonObject, display_path: str) -> list[Diagnostic]:
    """Check variant declarations in identity and references elsewhere in the record.

    Args:
        record: Canonical product record to inspect.
        display_path: Repository-relative path to the record.

    Returns:
        Diagnostics for duplicate declarations and unresolved references, or an empty
        list if all declared IDs are unique and all references resolve.
    """
    diagnostics: list[Diagnostic] = []
    identity = record.get("identity")
    variants = identity.get("variants") if isinstance(identity, dict) else None
    known_variant_ids: set[str] = set()
    if isinstance(variants, list):
        for index, variant in enumerate(variants):
            variant_id = variant.get("variantId") if isinstance(variant, dict) else None
            if not isinstance(variant_id, str):
                continue
            if variant_id in known_variant_ids:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/identity/variants/{index}/variantId",
                        f"duplicate variantId {variant_id!r}",
                    )
                )
            known_variant_ids.add(variant_id)
    for key, value in record.items():
        if key != "identity":
            diagnostics.extend(
                _walk_variant_references(value, f"{display_path}/{key}", known_variant_ids)
            )
    return diagnostics


def _record_semantics(
    root: Path,
    path: Path,
    record: JsonObject,
    known_lens_ids: set[str],
) -> list[Diagnostic]:
    """Check relationships among fields and references in a lens dataset record.

    Args:
        root: Repository root for displaying record paths.
        path: Canonical record file whose stem must match the product ID.
        record: Lens, teleconverter, or pinhole record to check.
        known_lens_ids: IDs of lenses eligible for teleconverter compatibility lists.

    Returns:
        Diagnostics for inconsistent specifications, names, IDs, or references.
        An empty list means all applicable checks passed.

    Raises:
        ValueError: The file path is outside the repository root.
        TypeError: A lens hood model number in a filter host is a list or object.
    """
    display_path = _relative(root, path)
    diagnostics = _walk_ranges(record, display_path)
    diagnostics.extend(_official_url_diagnostics(record, display_path))
    diagnostics.extend(_variant_diagnostics(record, display_path))
    if record.get("id") != path.stem:
        diagnostics.append(Diagnostic(display_path, "id must equal the filename stem"))
    lens = record.get("lens")
    physical = record.get("physical")
    if isinstance(lens, dict):
        identity = record.get("identity")
        product_name = identity.get("productName") if isinstance(identity, dict) else None
        specialized = lens.get("specialized")
        if isinstance(product_name, str) and isinstance(specialized, dict):
            for pattern, feature in SPECIALIZED_PRODUCT_NAME_PATTERNS:
                if pattern.search(product_name) is not None and feature not in specialized:
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/lens/specialized",
                            f"productName identifies {feature!r}, but lens.specialized.{feature} "
                            "is absent",
                        )
                    )
        aperture = lens.get("aperture")
        focus = lens.get("focus")
        autofocus = focus.get("autofocus") if isinstance(focus, dict) else None
        requires_contacts = (isinstance(autofocus, dict) and autofocus.get("present") is True) or (
            isinstance(aperture, dict) and aperture.get("controlMechanism") == "electronic"
        )
        mount = record.get("mount")
        electronic_contacts = mount.get("electronicContacts") if isinstance(mount, dict) else None
        if requires_contacts and not (
            isinstance(electronic_contacts, dict) and electronic_contacts.get("present") is True
        ):
            diagnostics.append(
                Diagnostic(
                    f"{display_path}/mount/electronicContacts",
                    "autofocus or electronic aperture requires confirmed electronic contacts",
                )
            )
        focal_length = lens.get("focalLength")
        if (
            isinstance(focal_length, dict)
            and focal_length.get("kind") == "prime"
            and isinstance(physical, dict)
            and "externalLengthDuringZoom" in physical
        ):
            diagnostics.append(
                Diagnostic(
                    f"{display_path}/physical/externalLengthDuringZoom",
                    "a prime lens must omit externalLengthDuringZoom",
                )
            )
    teleconverter = record.get("teleconverter")
    if isinstance(teleconverter, dict):
        compatible_ids = teleconverter.get("compatibleLensIds")
        if isinstance(compatible_ids, list):
            for compatible_id in compatible_ids:
                if isinstance(compatible_id, str) and compatible_id not in known_lens_ids:
                    diagnostics.append(
                        Diagnostic(display_path, f"unresolved compatibleLensId {compatible_id!r}")
                    )
    if isinstance(physical, dict):
        filters = physical.get("filterInterfaces")
        accessories = record.get("accessories")
        hood_models: set[str] = set()
        if isinstance(accessories, dict):
            hoods = accessories.get("lensHoods")
            if isinstance(hoods, list):
                for hood in hoods:
                    options = hood.get("modelNumberOptions") if isinstance(hood, dict) else None
                    if isinstance(options, list):
                        hood_models.update(item for item in options if isinstance(item, str))
        if isinstance(filters, list):
            for index, item in enumerate(filters):
                host = item.get("host") if isinstance(item, dict) else None
                if not isinstance(host, dict) or host.get("kind") != "accessory":
                    continue
                if host.get("category") != "lens-hood":
                    continue
                options = host.get("modelNumberOptions")
                if isinstance(options, list) and not set(options).issubset(hood_models):
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/physical/filterInterfaces/{index}/host",
                            "lens-hood model numbers must resolve in accessories.lensHoods",
                        )
                    )
    return diagnostics


def _lens_mount_system_diagnostics(
    root: Path,
    path: Path,
    record: JsonObject,
    mount_system_ids: set[str] | dict[str, str],
) -> list[Diagnostic]:
    """Check that the native mount listed in mount.adapter is registered.

    Args:
        root: Repository root for displaying record paths.
        path: Canonical lens record file.
        record: Product record that may declare a native mount under mount.adapter.
        mount_system_ids: Registered mount IDs or a name mapping keyed by those IDs.

    Returns:
        One diagnostic for an unknown native mount, or an empty list when the ID is
        registered or there is no string ID to check.

    Raises:
        ValueError: An offending record path is outside the repository root.
    """
    mount = record.get("mount")
    adapter = mount.get("adapter") if isinstance(mount, dict) else None
    native_mount = adapter.get("nativeMountSystemId") if isinstance(adapter, dict) else None
    if not isinstance(native_mount, str) or native_mount in mount_system_ids:
        return []
    return [
        Diagnostic(
            f"{_relative(root, path)}/mount/adapter/nativeMountSystemId",
            f"mount system {native_mount!r} is not registered",
        )
    ]


def _adapter_record_semantics(
    root: Path,
    path: Path,
    record: JsonObject,
    mount_system_ids: set[str] | dict[str, str],
) -> list[Diagnostic]:
    """Check an adapter's identity, ranges, variants, pages, and mount references.

    Args:
        root: Repository root for displaying record paths.
        path: Canonical adapter file whose stem must match the adapter ID.
        record: Adapter record with its supported mount configurations.
        mount_system_ids: Registered mount IDs or a name mapping keyed by those IDs.

    Returns:
        Diagnostics for record inconsistencies or unregistered mounts on either side
        of a configuration, or an empty list on success.

    Raises:
        ValueError: The file path is outside the repository root.
    """
    display_path = _relative(root, path)
    diagnostics = _walk_ranges(record, display_path)
    diagnostics.extend(_official_url_diagnostics(record, display_path))
    diagnostics.extend(_variant_diagnostics(record, display_path))
    if record.get("id") != path.stem:
        diagnostics.append(Diagnostic(display_path, "id must equal the filename stem"))
    configurations = record.get("mountConfigurations")
    if isinstance(configurations, list):
        for index, configuration in enumerate(configurations):
            if not isinstance(configuration, dict):
                continue
            for field in ("lensSideMountSystemId", "cameraSideMountSystemId"):
                mount_system = configuration.get(field)
                if isinstance(mount_system, str) and mount_system not in mount_system_ids:
                    diagnostics.append(
                        Diagnostic(
                            f"{display_path}/mountConfigurations/{index}/{field}",
                            f"mount system {mount_system!r} is not registered",
                        )
                    )
    return diagnostics


def _load_record_set(
    root: Path,
    relative_directory: Path,
    schema: JsonObject,
    registry: Registry[Any],
    noun: str,
) -> tuple[dict[str, tuple[Path, JsonObject]], list[Diagnostic]]:
    """Read and validate canonical records within a single product ID namespace.

    Args:
        root: Repository root containing the records.
        relative_directory: Dataset directory under the root, with one directory per brand.
        schema: Record schema for this dataset.
        registry: Local resources used to resolve schema references.
        noun: Product label used in duplicate ID messages.

    Returns:
        Paths and records keyed by string ID, plus any schema and duplicate ID
        diagnostics. The first file in path order supplies the record for a repeated ID.
        Files without a string ID are still validated but omitted from the mapping.

    Raises:
        RepositoryError: A record cannot be read as a JSON object.
        AttributeError: A null subschema for a field in a record interrupts validation
            before the function can return records or diagnostics.
        Unresolvable: A schema reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name during validation.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    diagnostics: list[Diagnostic] = []
    supported_paths = set((root / relative_directory).glob("*/*.json"))
    records: dict[str, tuple[Path, JsonObject]] = {}
    duplicate_ids: set[str] = set()
    for path in sorted(supported_paths):
        display_path = _relative(root, path)
        record = _json_object(load_json(path), display_path)
        diagnostics.extend(_schema_diagnostics(record, schema, registry, display_path))
        record_id = record.get("id")
        if isinstance(record_id, str):
            if record_id in records:
                duplicate_ids.add(record_id)
            else:
                records[record_id] = (path, record)
    for record_id in sorted(duplicate_ids):
        diagnostics.append(
            Diagnostic(relative_directory.as_posix(), f"duplicate {noun} id {record_id!r}")
        )
    return records, diagnostics
