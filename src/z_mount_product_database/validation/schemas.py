"""Check version settings, schema references, and JSON instances against the repository schemas."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable

from z_mount_product_database.generation import SCHEMA_BASE_URL
from z_mount_product_database.repository import JsonObject, load_json
from z_mount_product_database.validation.common import Diagnostic, _json_object

PUBLIC_SCHEMA_PATHS = (
    "shared/reference-data.schema.json",
    "shared/shared-definitions.schema.json",
    "lenses/dataset-full.schema.json",
    "lenses/dataset-light.schema.json",
    "lenses/product-components.schema.json",
    "lenses/product-full.schema.json",
    "lenses/product-light.schema.json",
    "lenses/product-record.schema.json",
    "lenses/product-type-lens.schema.json",
    "lenses/product-type-pinhole.schema.json",
    "lenses/product-type-teleconverter.schema.json",
    "lenses/research-result.schema.json",
    "adapters/adapter-components.schema.json",
    "adapters/adapter-full.schema.json",
    "adapters/adapter-record.schema.json",
    "adapters/dataset-full.schema.json",
    "adapters/research-result.schema.json",
)
INTERNAL_SCHEMA_PATHS = (
    "internal/mount-system-registry.schema.json",
    "internal/product-manufacturer-brand-registry.schema.json",
)
SCHEMA_PATHS = (*PUBLIC_SCHEMA_PATHS, *INTERNAL_SCHEMA_PATHS)
DRAFT202012_SCHEMA = "https://json-schema.org/draft/2020-12/schema"
SEMVER_PATTERN = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)")
CALVER_PATTERN = re.compile(r"\d{4}\.\d{2}\.\d{2}")


def _schema_refs(value: Any) -> list[str]:
    """Collect references from a schema and its nested definitions.

    Args:
        value: A decoded schema or one of its nested values.

    Returns:
        String values of $ref in traversal order, including duplicates, or an empty list.
    """
    if isinstance(value, dict):
        own = [value["$ref"]] if isinstance(value.get("$ref"), str) else []
        return own + [ref for child in value.values() for ref in _schema_refs(child)]
    if isinstance(value, list):
        return [ref for child in value for ref in _schema_refs(child)]
    return []


def _schema_registry(root: Path) -> tuple[dict[str, JsonObject], Registry[Any]]:
    """Load the repository schemas and register them for local reference resolution.

    Args:
        root: Repository root containing the schemas directory.

    Returns:
        Schemas keyed by path within schemas/ and a registry keyed by $id or file URI.
        Registry resources use Draft 2020-12 so the original declarations can be checked.

    Raises:
        RepositoryError: A required schema cannot be read as a JSON object.
    """
    schemas: dict[str, JsonObject] = {}
    resources: list[tuple[str, Resource[Any]]] = []
    for relative_path in SCHEMA_PATHS:
        display_path = f"schemas/{relative_path}"
        schema = _json_object(load_json(root / display_path), display_path)
        schemas[relative_path] = schema
        schema_id = schema.get("$id")
        resource_uri = (
            schema_id if isinstance(schema_id, str) else (root / display_path).resolve().as_uri()
        )
        resource_contents = {**schema, "$schema": DRAFT202012_SCHEMA}
        resources.append((resource_uri, Resource.from_contents(resource_contents)))
    return schemas, Registry().with_resources(resources)


def _schema_set_diagnostics(
    root: Path,
    schemas: dict[str, JsonObject],
    registry: Registry[Any],
    schema_version: str | None,
) -> list[Diagnostic]:
    """Check the schema dialect, structure, references, and versioned public IDs.

    Args:
        root: Repository root used to resolve references in schemas without an ID.
        schemas: All required schemas keyed by path within schemas/.
        registry: Local resources for resolving references between schemas.
        schema_version: Configured version, or None to skip the public ID comparison
            when the version itself is invalid.

    Returns:
        Diagnostics for invalid schemas, unresolved references, or ID mismatches.
        An empty list means all applicable checks passed.

    Raises:
        KeyError: A required schema is missing from the supplied mapping.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    diagnostics: list[Diagnostic] = []
    for name in SCHEMA_PATHS:
        display_path = f"schemas/{name}"
        schema = schemas[name]
        if schema.get("$schema") != DRAFT202012_SCHEMA:
            diagnostics.append(
                Diagnostic(f"{display_path}/$schema", f"must be {DRAFT202012_SCHEMA!r}")
            )
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            diagnostics.append(
                Diagnostic(display_path, f"invalid Draft 2020-12 schema: {error.message}")
            )

        schema_id = schema.get("$id")
        base_uri = (
            schema_id if isinstance(schema_id, str) else (root / display_path).resolve().as_uri()
        )
        resolver = registry.resolver(base_uri=base_uri)
        for ref in sorted(set(_schema_refs(schema))):
            try:
                resolver.lookup(ref)
            except Unresolvable as error:
                diagnostics.append(Diagnostic(display_path, f"unresolvable $ref {ref!r}: {error}"))

    if schema_version is not None:
        for name in PUBLIC_SCHEMA_PATHS:
            expected_id = f"{SCHEMA_BASE_URL}/{schema_version}/{name}"
            if schemas[name].get("$id") != expected_id:
                diagnostics.append(Diagnostic(f"schemas/{name}/$id", f"must be {expected_id!r}"))
    return diagnostics


def _schema_diagnostics(
    instance: Any,
    schema: JsonObject,
    registry: Registry[Any],
    display_path: str,
) -> list[Diagnostic]:
    """Report schema violations at the affected fields of one JSON document.

    Args:
        instance: Decoded document to validate, including any malformed fields.
        schema: Draft 2020-12 schema for this document.
        registry: Local resources used to resolve schema references.
        display_path: Repository-relative file path to prefix each field location.

    Returns:
        Diagnostics ordered by the path within the document, or an empty list on success.

    Raises:
        Unresolvable: Validation needs a schema reference the registry cannot resolve.
        UnknownType: Validation encounters a type name the schema dialect does not support.
        AttributeError: The validator encounters a null subschema for a property
            present in the document and stops before returning diagnostics.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    validator = Draft202012Validator(
        schema,
        registry=registry,
        format_checker=FormatChecker(),
    )
    diagnostics: list[Diagnostic] = []
    # Use each error's path components as the sort key to keep array indices numeric.
    for error in sorted(validator.iter_errors(instance), key=lambda item: list(item.absolute_path)):
        location = display_path
        if error.absolute_path:
            location += "/" + "/".join(str(part) for part in error.absolute_path)
        diagnostics.append(Diagnostic(location, error.message))
    return diagnostics


def _configuration_diagnostics(
    root: Path,
    schemas: dict[str, JsonObject],
    registry: Registry[Any],
) -> tuple[list[Diagnostic], date | None]:
    """Check the version file and the schema declarations that depend on it.

    Args:
        root: Repository root containing config/versions.json.
        schemas: All required schemas keyed by path within schemas/.
        registry: Local resources used to check schema references.

    Returns:
        A possibly empty list of configuration and schema diagnostics, and the data
        version as a date. The date is None if the value is absent or invalid.

    Raises:
        RepositoryError: The version file cannot be read as a JSON object.
        KeyError: A required schema is missing from the supplied mapping.
        ValueError: A schema $id or $ref contains a URI the resolver cannot parse.
    """
    path = "config/versions.json"
    config = _json_object(load_json(root / path), path)
    diagnostics: list[Diagnostic] = []
    if set(config) != {"schemaVersion", "dataVersion"}:
        diagnostics.append(Diagnostic(path, "version configuration has unexpected fields"))
    schema_version = config.get("schemaVersion")
    if not isinstance(schema_version, str) or SEMVER_PATTERN.fullmatch(schema_version) is None:
        diagnostics.append(Diagnostic(f"{path}/schemaVersion", "must be major.minor.patch SemVer"))
    valid_schema_version = (
        schema_version
        if isinstance(schema_version, str) and SEMVER_PATTERN.fullmatch(schema_version)
        else None
    )
    diagnostics.extend(_schema_set_diagnostics(root, schemas, registry, valid_schema_version))
    for name in INTERNAL_SCHEMA_PATHS:
        if "$id" in schemas[name]:
            diagnostics.append(
                Diagnostic(
                    f"schemas/{name}/$id",
                    "repository-only schema must not declare a public identifier",
                )
            )
    data_version = config.get("dataVersion")
    data_version_date: date | None = None
    if not isinstance(data_version, str) or CALVER_PATTERN.fullmatch(data_version) is None:
        diagnostics.append(Diagnostic(f"{path}/dataVersion", "must be a YYYY.MM.DD date"))
    else:
        try:
            data_version_date = date.fromisoformat(data_version.replace(".", "-"))
        except ValueError:
            diagnostics.append(Diagnostic(f"{path}/dataVersion", "must be a valid calendar date"))
    return diagnostics, data_version_date
