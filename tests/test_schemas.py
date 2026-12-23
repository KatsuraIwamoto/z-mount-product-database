"""Check published schemas, their references, and the product combinations they allow."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, cast
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from tests.helpers import ROOT, _object
from z_mount_product_database.validation.schemas import (
    DRAFT202012_SCHEMA,
    INTERNAL_SCHEMA_PATHS,
    PUBLIC_SCHEMA_PATHS,
    SCHEMA_PATHS,
    _schema_registry,
    _schema_set_diagnostics,
)


def _schema_refs(value: Any) -> list[str]:
    """Extract reference strings independently of the validator for the relative URL check.

    Args:
        value: Decoded schema or any nested value.

    Returns:
        All string $ref values in traversal order, or an empty list if none exist.
    """
    if isinstance(value, dict):
        own = [value["$ref"]] if isinstance(value.get("$ref"), str) else []
        return own + [ref for child in value.values() for ref in _schema_refs(child)]
    if isinstance(value, list):
        return [ref for child in value for ref in _schema_refs(child)]
    return []


def _schema_objects(value: Any) -> list[dict[str, Any]]:
    """Find schema objects at any depth, including those inside arrays.

    Args:
        value: Decoded schema or any nested value.

    Returns:
        Each object followed by its nested objects, or an empty list for a scalar.
    """
    if isinstance(value, dict):
        return [value, *(item for child in value.values() for item in _schema_objects(child))]
    if isinstance(value, list):
        return [item for child in value for item in _schema_objects(child)]
    return []


def test_uri_format_validation_is_active() -> None:
    """Confirm the format checker accepts an HTTPS URI and rejects ordinary text."""
    checker = FormatChecker()
    assert checker.conforms("https://example.com/product", "uri")
    assert not checker.conforms("not a URI", "uri")


def test_uri_fields_accept_only_http_urls() -> None:
    """Check that public URI fields accept HTTP and HTTPS and reject non-web schemes.

    Raises:
        RepositoryError: A public schema cannot be read as JSON.
        Unresolvable: A URI field requires a schema reference unavailable in isolation.
    """
    for name in PUBLIC_SCHEMA_PATHS:
        for schema in _schema_objects(_object(ROOT / "schemas" / name)):
            if schema.get("format") != "uri":
                continue
            validator = Draft202012Validator(schema, format_checker=FormatChecker())
            assert validator.is_valid("https://example.com/product")
            assert validator.is_valid("http://example.com/product")
            for value in ("javascript:alert(1)", "file:///etc/passwd", "mailto:a@example.com"):
                assert not validator.is_valid(value)


def test_schema_set_is_small_and_explicit() -> None:
    """Check the schema inventory, dialect, licensing, relative references, and public IDs.

    Raises:
        RepositoryError: A schema, registry, or version file cannot be read as JSON.
        KeyError: A required version, license comment, dialect, or public ID is missing.
        SchemaError: A schema violates Draft 2020-12.
        ValueError: A reference cannot be parsed as a URL.
    """
    schema_version = cast("str", _object(ROOT / "config/versions.json")["schemaVersion"])
    actual = {
        path.relative_to(ROOT / "schemas").as_posix()
        for path in (ROOT / "schemas").rglob("*.schema.json")
    }
    assert actual == set(SCHEMA_PATHS)
    for name in SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / name)
        assert schema["$comment"] == (
            "SPDX-FileCopyrightText: 2026 Katsura Iwamoto\nSPDX-License-Identifier: MIT"
        )
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        Draft202012Validator.check_schema(schema)
        assert "x-schemaVersion" not in schema
        assert all(not urlsplit(ref).scheme for ref in _schema_refs(schema))
    for name in PUBLIC_SCHEMA_PATHS:
        assert _object(ROOT / "schemas" / name)["$id"] == (
            f"https://cercidiphyllum.jp/schemas/{schema_version}/{name}"
        )
    for name in INTERNAL_SCHEMA_PATHS:
        assert "$id" not in _object(ROOT / "schemas" / name)

    registry = _object(ROOT / "data" / "product-manufacturer-brand-registry.json")
    assert "schemaVersion" not in registry
    mount_registry = _object(ROOT / "data" / "mount-system-registry.json")
    assert "schemaVersion" not in mount_registry


def test_schema_reference_validation_finds_unresolvable_targets() -> None:
    """Report a missing target without blocking documents that do not need it.

    Raises:
        RepositoryError: A schema cannot be read as JSON.
        KeyError: The lens schema or its properties are missing.
        ValueError: A schema URI cannot be parsed.
        AssertionError: The missing reference was ignored or blocked document validation.
    """
    schemas, registry = _schema_registry(ROOT)
    broken = {**schemas}
    name = "lenses/product-full.schema.json"
    broken_schema = deepcopy(schemas[name])
    cast("dict[str, Any]", broken_schema["properties"])["broken"] = {"$ref": "missing.schema.json"}
    broken[name] = broken_schema

    diagnostics, can_validate = _schema_set_diagnostics(ROOT, broken, registry)
    assert can_validate
    assert any("unresolvable $ref 'missing.schema.json'" in item.message for item in diagnostics)


def test_schema_references_accept_booleans_and_ignore_example_data() -> None:
    """Accept references to both boolean schemas and treat a literal $ref in an example as data.

    Raises:
        CannotDetermineSpecification: The fixture lacks a schema dialect.
        UnknownDialect: The fixture declares an unsupported dialect.
        ValueError: A fixture URI cannot be parsed.
        AssertionError: The valid schema produced a diagnostic or blocked validation.
    """
    uri = "https://example.com/sample.schema.json"
    schema: dict[str, Any] = {
        "$schema": DRAFT202012_SCHEMA,
        "$id": uri,
        "$defs": {"allow": True, "deny": False},
        "properties": {"a": {"$ref": "#/$defs/allow"}, "b": {"$ref": "#/$defs/deny"}},
        "title": "Example",
        "examples": [{"$ref": "#/title"}],
    }
    registry = Registry[Any]().with_resource(uri, Resource.from_contents(schema))
    diagnostics, can_validate = _schema_set_diagnostics(
        ROOT, {"sample.schema.json": schema}, registry
    )
    assert diagnostics == []
    assert can_validate


def test_probe_details_are_optional_without_removing_their_definitions() -> None:
    """Allow a probe lens to omit both detail fields or supply explicit nulls.

    Raises:
        RepositoryError: The lens schema cannot be read as JSON.
        KeyError: A definition needed to locate the probe schema is missing.
    """
    lens_schema = _object(ROOT / "schemas" / "lenses" / "product-type-lens.schema.json")
    specialized = cast(
        "dict[str, Any]", cast("dict[str, Any]", lens_schema["$defs"])["specialized"]
    )
    probe = cast("dict[str, Any]", cast("dict[str, Any]", specialized["properties"])["probe"])
    validator = Draft202012Validator(probe)
    assert validator.is_valid({})
    assert validator.is_valid({"viewConfigurations": None, "integratedLights": None})


def test_optional_mount_adapter_must_be_product_dedicated() -> None:
    """Require optional adapters to be dedicated to the product.

    A supplied adapter may leave dedicatedToProduct unknown.

    Raises:
        RepositoryError: A public schema cannot be read as JSON.
        KeyError: A schema ID or the lens component schema is missing.
        CannotDetermineSpecification: A public schema omits the dialect declaration.
        UnknownDialect: A public schema declares an unsupported dialect.
        Unresolvable: The mount adapter definition or a nested reference cannot be resolved.
    """
    resources: list[tuple[str, Resource[Any]]] = []
    schemas: dict[str, dict[str, Any]] = {}
    for name in PUBLIC_SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / name)
        schemas[name] = schema
        resources.append((cast("str", schema["$id"]), Resource.from_contents(schema)))
    components = schemas["lenses/product-components.schema.json"]
    validator = Draft202012Validator(
        {"$ref": f"{components['$id']}#/$defs/officialMountAdapter"},
        registry=Registry[Any]().with_resources(resources),
    )
    supplied = {
        "relationship": "supplied",
        "dedicatedToProduct": None,
        "nativeMountSystemId": "leica-m39",
        "name": "Lens mount adapter",
        "modelNumberOptions": None,
    }
    assert validator.is_valid(supplied)
    assert validator.is_valid({**supplied, "relationship": "optional", "dedicatedToProduct": True})
    assert not validator.is_valid(
        {**supplied, "relationship": "optional", "dedicatedToProduct": False}
    )


def test_adapter_schema_is_independent_and_rejects_contradictions() -> None:
    """Check that an adapter without a lens product type obeys adapter-specific constraints.

    Vary mounts, electronics, optics, movements, and tripod interfaces in memory to
    check both accepted combinations and contradictions.

    Raises:
        RepositoryError: A public schema cannot be read as JSON.
        KeyError: A public ID or the adapter record schema is missing.
        CannotDetermineSpecification: A public schema omits the dialect declaration.
        UnknownDialect: A public schema declares an unsupported dialect.
        Unresolvable: An adapter schema reference cannot be resolved.
    """
    resources: list[tuple[str, Resource[Any]]] = []
    schemas: dict[str, dict[str, Any]] = {}
    for name in PUBLIC_SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / name)
        schemas[name] = schema
        resources.append((cast("str", schema["$id"]), Resource.from_contents(schema)))
    validator = Draft202012Validator(
        schemas["adapters/adapter-record.schema.json"],
        registry=Registry[Any]().with_resources(resources),
        format_checker=FormatChecker(),
    )
    adapter: dict[str, Any] = {
        "$schema": "../../../../schemas/adapters/adapter-record.schema.json",
        "id": "example-adapter",
        "identity": {
            "manufacturerId": "example-manufacturer",
            "brandId": "example-brand",
            "productName": "Example Adapter",
            "modelNumberOptions": None,
            "alternateNames": [],
            "variants": None,
        },
        "lifecycle": {"announcementDate": None, "officialDesignations": []},
        "officialProductPages": [],
        "mountConfigurations": [
            {
                "lensSideMountSystemId": "example-mount",
                "cameraSideMountSystemId": "nikon-z",
                "lensRetention": None,
                "lensRearProtrusionLimits": None,
            }
        ],
        "electronics": None,
        "electronicServices": None,
        "conversionOptics": {"present": False},
        "mechanisms": [],
        "physical": {
            "dimensionMeasurements": None,
            "weightMeasurements": None,
            "officialEnvironmentalProtectionClaims": None,
            "tripodSupport": None,
        },
    }
    assert validator.is_valid(adapter)
    assert "productType" not in adapter

    adapter["mountConfigurations"][0]["lensSideMountSystemId"] = "nikon-z"
    assert not validator.is_valid(adapter)
    adapter["mountConfigurations"][0]["lensSideMountSystemId"] = "example-mount"

    adapter["electronics"] = {
        "electronicContacts": False,
        "autofocus": False,
        "cameraControlledAperture": False,
        "metadataTransmission": {"present": False},
        "lensStabilizationCommunication": False,
        "manualFocusAssistance": False,
        "lensPowerTransmission": False,
        "recordingTriggerTransmission": False,
    }
    assert validator.is_valid(adapter)
    for field in (
        "autofocus",
        "cameraControlledAperture",
        "lensStabilizationCommunication",
        "manualFocusAssistance",
        "lensPowerTransmission",
        "recordingTriggerTransmission",
    ):
        adapter["electronics"][field] = True
        assert not validator.is_valid(adapter)
        adapter["electronics"][field] = False

    adapter["electronics"]["metadataTransmission"] = {"present": True, "standards": None}
    assert not validator.is_valid(adapter)
    adapter["electronics"]["metadataTransmission"] = {"present": False}

    adapter["electronicServices"] = {
        "hasPublishedFirmwareUpdate": True,
        "connections": [{"method": "camera-body", "purposes": ["firmware-update"]}],
    }
    assert not validator.is_valid(adapter)
    adapter["electronics"]["electronicContacts"] = True
    assert validator.is_valid(adapter)
    adapter["electronicServices"] = None
    adapter["electronics"]["electronicContacts"] = False

    adapter["conversionOptics"] = {
        "present": True,
        "focalLengthMultiplier": 1.4,
        "apertureChange": {
            "direction": "darker",
            "stops": 1,
            "relation": "less-than",
        },
        "opticalConstruction": {"groups": 4, "elements": 6},
        "specialElements": [{"types": ["aspherical"], "quantity": None}],
        "coatings": None,
        "supportedImageCircleDiameterMm": {
            "kind": "range",
            "minimumDiameterMm": 31,
            "maximumDiameterMm": 43.27,
        },
        "maximumSupportedAperture": {"scale": "t-number", "value": 2.8},
    }
    assert validator.is_valid(adapter)
    adapter["conversionOptics"]["apertureChange"]["direction"] = "unchanged"
    assert not validator.is_valid(adapter)
    adapter["conversionOptics"]["apertureChange"]["direction"] = "darker"

    adapter["mechanisms"] = [{"type": "shift", "conditions": {}}]
    assert not validator.is_valid(adapter)
    adapter["mechanisms"][0]["movements"] = None
    assert validator.is_valid(adapter)
    adapter["mechanisms"][0]["movements"] = {"shiftMeasurements": None}
    assert not validator.is_valid(adapter)
    adapter["mechanisms"] = [
        {
            "type": "shift",
            "conditions": {},
            "movements": {
                "shiftMeasurements": [
                    {
                        "maximumFromNeutralMm": 10,
                        "totalRangeMm": None,
                        "directionality": None,
                        "conditions": {},
                    }
                ]
            },
        },
        {
            "type": "rotation",
            "conditions": {},
            "movements": {
                "rotationMeasurements": [
                    {
                        "scope": "movement-assembly",
                        "maximumFromNeutralDegrees": None,
                        "totalRangeDegrees": 360,
                        "directionality": None,
                        "conditions": {},
                    }
                ]
            },
        },
    ]
    assert validator.is_valid(adapter)
    shift = adapter["mechanisms"][0]["movements"]["shiftMeasurements"][0]
    shift["maximumFromNeutralMm"] = 0
    assert not validator.is_valid(adapter)
    shift["maximumFromNeutralMm"] = 10
    rotation = adapter["mechanisms"][1]["movements"]["rotationMeasurements"][0]
    rotation["totalRangeDegrees"] = 361
    assert not validator.is_valid(adapter)
    rotation["totalRangeDegrees"] = 360

    adapter["mechanisms"][0]["movements"]["tiltMeasurements"] = [
        {
            "maximumFromNeutralDegrees": 10,
            "totalRangeDegrees": None,
            "directionality": None,
            "conditions": {},
        }
    ]
    assert not validator.is_valid(adapter)
    del adapter["mechanisms"][0]["movements"]["tiltMeasurements"]

    adapter["mechanisms"] = [
        {
            "type": "drop-in-filter",
            "conditions": {},
            "movements": None,
        }
    ]
    assert not validator.is_valid(adapter)
    del adapter["mechanisms"][0]["movements"]
    assert validator.is_valid(adapter)

    adapter["physical"]["tripodSupport"] = {
        "present": True,
        "components": [
            {
                "type": "body-mounting-point",
                "relationship": "integrated",
                "removable": False,
                "interfaces": [{"type": "mounting-thread"}],
                "modelNumberOptions": None,
                "quantity": 1,
                "conditions": {},
            }
        ],
    }
    assert not validator.is_valid(adapter)
    interface = adapter["physical"]["tripodSupport"]["components"][0]["interfaces"][0]
    interface["threadDesignation"] = None
    assert validator.is_valid(adapter)


def test_lens_zoom_and_physical_behavior_are_structurally_coupled() -> None:
    """Check zoom, barrel movement, contact, and service rules for prime and zoom lenses.

    Only the decoded examples change. Their canonical files remain untouched.

    Raises:
        RepositoryError: A schema or example lens cannot be read as JSON.
        KeyError: A schema ID, record schema, or field needed for a variation is missing.
        CannotDetermineSpecification: A public schema omits the dialect declaration.
        UnknownDialect: A public schema declares an unsupported dialect.
        Unresolvable: A lens schema reference cannot be resolved.
    """
    resources: list[tuple[str, Resource[Any]]] = []
    schemas: dict[str, dict[str, Any]] = {}
    for name in PUBLIC_SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / name)
        schemas[name] = schema
        resources.append((cast("str", schema["$id"]), Resource.from_contents(schema)))
    validator = Draft202012Validator(
        schemas["lenses/product-record.schema.json"],
        registry=Registry[Any]().with_resources(resources),
        format_checker=FormatChecker(),
    )

    zoom = _object(ROOT / "data/records/lenses/nikkor/nikkor-z-24-to-50mm-f4-to-6p3.json")
    assert validator.is_valid(zoom)
    zoom_block = cast("dict[str, Any]", cast("dict[str, Any]", zoom["lens"])["zoom"])
    del cast("dict[str, Any]", zoom["lens"])["zoom"]
    assert not validator.is_valid(zoom)
    cast("dict[str, Any]", zoom["lens"])["zoom"] = zoom_block

    zoom_physical = cast("dict[str, Any]", zoom["physical"])
    for field in (
        "isRetractableForStorage",
        "externalLengthDuringFocus",
        "externalLengthDuringZoom",
    ):
        value = zoom_physical.pop(field)
        assert not validator.is_valid(zoom)
        zoom_physical[field] = value

    prime = _object(ROOT / "data/records/lenses/nikkor/nikkor-z-35mm-f1p8-s.json")
    assert validator.is_valid(prime)
    electronic_services = prime.pop("electronicServices")
    assert not validator.is_valid(prime)
    prime["electronicServices"] = electronic_services
    cast("dict[str, Any]", prime["lens"])["zoom"] = {
        "drive": None,
        "opticalZoomingSystems": None,
    }
    assert not validator.is_valid(prime)
    del cast("dict[str, Any]", prime["lens"])["zoom"]
    cast("dict[str, Any]", prime["physical"])["externalLengthDuringZoom"] = None
    assert not validator.is_valid(prime)

    prime_physical = cast("dict[str, Any]", prime["physical"])
    prime_physical.pop("externalLengthDuringZoom")
    prime_physical["externalLengthDuringFocus"] = "variable"
    assert not validator.is_valid(prime)
    prime_physical["externalLengthDuringFocus"] = "constant"
    cast("dict[str, Any]", cast("dict[str, Any]", prime["mount"])["electronicContacts"])[
        "present"
    ] = False
    cast("dict[str, Any]", prime["mount"])["electronicContacts"].pop("metadataTransmission")
    assert not validator.is_valid(prime)

    zoom_block["opticalZoomingSystems"] = [{"type": "internal-zooming"}]
    assert not validator.is_valid(zoom)
    zoom_physical["externalLengthDuringZoom"] = "constant"
    assert validator.is_valid(zoom)

    manual = _object(
        ROOT / "data/records/lenses/artra-lab/artralab-nonikkor-mc-35mm-f1p4-1960s.json"
    )
    assert validator.is_valid(manual)
    manual["electronicServices"] = {
        "hasPublishedFirmwareUpdate": None,
        "connections": [
            {
                "method": "direct-usb",
                "connectorType": "usb-c",
                "purposes": ["configuration"],
            }
        ],
    }
    assert validator.is_valid(manual)
