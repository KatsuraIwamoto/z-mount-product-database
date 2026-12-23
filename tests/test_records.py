"""Check product IDs, official names, and constraints on canonical records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from referencing import Registry

from tests.helpers import copy_repository_metadata
from z_mount_product_database.validation import Diagnostic, validate_repository
from z_mount_product_database.validation.records import (
    _load_record_set,
    _official_name_diagnostics,
    _record_semantics,
)


def test_product_ids_must_be_unique_within_each_namespace(tmp_path: Path) -> None:
    """Report one duplicate ID when two brands share it within the same dataset.

    Args:
        tmp_path: Temporary repository containing the two brand directories per dataset.

    Raises:
        OSError: Creating the fixture failed and may have left partial records.
        RepositoryError: A temporary record cannot be read as JSON.
    """
    for namespace, noun in (
        ("lenses", "lens-dataset product"),
        ("adapters", "mount adapter"),
    ):
        relative_directory = Path("data/records") / namespace
        for brand in ("brand-a", "brand-b"):
            path = tmp_path / relative_directory / brand / f"{brand}.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"id": "shared-id"}))

        _records, diagnostics = _load_record_set(
            tmp_path,
            relative_directory,
            {},
            Registry[Any](),
            noun,
        )

        assert diagnostics == [
            Diagnostic(relative_directory.as_posix(), f"duplicate {noun} id 'shared-id'")
        ]


def test_product_ids_may_match_across_namespaces(tmp_path: Path) -> None:
    """Keep both records when a lens and a mount adapter have the same ID.

    Args:
        tmp_path: Temporary repository with one record in each dataset.

    Raises:
        OSError: Creating the fixture failed and may have left partial records.
        RepositoryError: A temporary record cannot be read as JSON.
    """
    records_by_namespace: dict[str, dict[str, tuple[Path, dict[str, Any]]]] = {}
    for namespace, noun in (
        ("lenses", "lens-dataset product"),
        ("adapters", "mount adapter"),
    ):
        relative_directory = Path("data/records") / namespace
        path = tmp_path / relative_directory / "example" / "shared-id.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"id": "shared-id"}))

        records, diagnostics = _load_record_set(
            tmp_path,
            relative_directory,
            {},
            Registry[Any](),
            noun,
        )
        records_by_namespace[namespace] = records
        assert diagnostics == []

    assert set(records_by_namespace["lenses"]) == {"shared-id"}
    assert set(records_by_namespace["adapters"]) == {"shared-id"}


def test_equivalent_official_name_spellings_are_rejected_within_brand_and_field(
    tmp_path: Path,
) -> None:
    """Flag a coating name that differs only in case and punctuation within one brand.

    Args:
        tmp_path: Repository root used to check the reported path of the first record.
    """
    records: dict[str, tuple[Path, dict[str, Any]]] = {}
    for record_id, name in (("lens-a", "HD Nano Coating"), ("lens-b", "HD nano-coating")):
        path = tmp_path / "data/records/lenses/example" / f"{record_id}.json"
        records[record_id] = (
            path,
            {
                "identity": {"brandId": "example"},
                "lens": {"coatings": [{"officialName": name}]},
            },
        )

    assert _official_name_diagnostics(tmp_path, records) == [
        Diagnostic(
            "data/records/lenses/example/lens-a.json",
            "example lens.coatings has equivalent officialName spellings: "
            "'HD Nano Coating', 'HD nano-coating'",
        )
    ]


def test_official_names_are_scoped_to_brand_and_field(tmp_path: Path) -> None:
    """Allow similar spellings when the names belong to different brands and fields.

    Args:
        tmp_path: Repository root for the two in-memory records.
    """
    records = {
        "lens-a": (
            tmp_path / "data/records/lenses/a/lens-a.json",
            {
                "identity": {"brandId": "brand-a"},
                "lens": {"coatings": [{"officialName": "HD Nano Coating"}]},
            },
        ),
        "lens-b": (
            tmp_path / "data/records/lenses/b/lens-b.json",
            {
                "identity": {"brandId": "brand-b"},
                "lens": {"specialElements": [{"officialName": "HD nano-coating"}]},
            },
        ),
    }

    assert _official_name_diagnostics(tmp_path, records) == []


def test_official_name_preserves_lexical_symbols_and_omits_trademark_symbols(
    tmp_path: Path,
) -> None:
    """Distinguish T* from T and flag the registered trademark symbol in T*®.

    Args:
        tmp_path: Repository root for locating spelling and trademark diagnostics.
    """
    records = {
        "lens-a": (
            tmp_path / "data/records/lenses/example/lens-a.json",
            {
                "identity": {"brandId": "example"},
                "lens": {"coatings": [{"officialName": "T* Coating"}]},
            },
        ),
        "lens-b": (
            tmp_path / "data/records/lenses/example/lens-b.json",
            {
                "identity": {"brandId": "example"},
                "lens": {"coatings": [{"officialName": "T Coating"}]},
            },
        ),
        "lens-c": (
            tmp_path / "data/records/lenses/example/lens-c.json",
            {
                "identity": {"brandId": "example"},
                "lens": {"coatings": [{"officialName": "T*® Coating"}]},
            },
        ),
    }

    assert _official_name_diagnostics(tmp_path, records) == [
        Diagnostic(
            "data/records/lenses/example/lens-a.json",
            "example lens.coatings has equivalent officialName spellings: "
            "'T* Coating', 'T*® Coating'",
        ),
        Diagnostic(
            "data/records/lenses/example/lens-c.json",
            "lens.coatings must omit trademark registration symbols: 'T*® Coating'",
        ),
    ]


def test_compatible_lens_ids_reject_non_lens_product_ids(tmp_path: Path) -> None:
    """Accept a lens ID and reject a teleconverter ID in the same compatibility list.

    Args:
        tmp_path: Temporary root for the teleconverter's record directory.

    Raises:
        OSError: Creating the record directory failed and may have left parent directories.
    """
    path = tmp_path / "data/records/lenses/example/teleconverter-a.json"
    path.parent.mkdir(parents=True)
    known_products = {
        "lens-a": {"productType": "lens"},
        "teleconverter-b": {"productType": "teleconverter"},
    }
    known_lens_ids = {
        product_id
        for product_id, product in known_products.items()
        if product["productType"] == "lens"
    }
    record: dict[str, Any] = {
        "id": "teleconverter-a",
        "productType": "teleconverter",
        "teleconverter": {"compatibleLensIds": ["lens-a", "teleconverter-b"]},
    }

    assert _record_semantics(tmp_path, path, record, known_lens_ids) == [
        Diagnostic(
            "data/records/lenses/example/teleconverter-a.json",
            "unresolved compatibleLensId 'teleconverter-b'",
        )
    ]


def test_lens_semantics_require_specialized_names_and_electronic_contacts(
    tmp_path: Path,
) -> None:
    """Flag missing macro details and unconfirmed contacts on an autofocus macro lens.

    Args:
        tmp_path: Repository root for the example lens and its field diagnostics.
    """
    path = tmp_path / "data/records/lenses/example/example.json"
    record: dict[str, Any] = {
        "id": "example",
        "identity": {"productName": "Example AF Macro Lens"},
        "mount": {"electronicContacts": None},
        "lens": {
            "aperture": {"controlMechanism": "electronic"},
            "focus": {"autofocus": {"present": True}},
            "specialized": {},
        },
    }

    assert _record_semantics(tmp_path, path, record, set()) == [
        Diagnostic(
            "data/records/lenses/example/example.json/lens/specialized",
            "productName identifies 'macro', but lens.specialized.macro is absent",
        ),
        Diagnostic(
            "data/records/lenses/example/example.json/mount/electronicContacts",
            "autofocus or electronic aperture requires confirmed electronic contacts",
        ),
    ]


@pytest.mark.parametrize(
    ("product_name", "feature"),
    [
        ("Example Cine Lens", "cinema"),
        ("Example Cinema Lens", "cinema"),
        ("Example Anamorphic Lens", "anamorphic"),
        ("Example Fisheye Lens", "fisheye"),
        ("Example Macro Lens", "macro"),
        ("Example Reflex Lens", "reflex"),
        ("Example Mirror Lens", "reflex"),
        ("Example Probe Lens", "probe"),
    ],
)
def test_lens_semantics_recognize_every_specialized_product_name_pattern(
    tmp_path: Path,
    product_name: str,
    feature: str,
) -> None:
    """Require a matching specialization when a product name identifies a lens feature.

    Args:
        tmp_path: Repository root for the example lens.
        product_name: Lens name containing the feature or one of its synonyms.
        feature: Specialization key expected in the diagnostic.
    """
    path = tmp_path / "data/records/lenses/example/example.json"
    record: dict[str, Any] = {
        "id": "example",
        "identity": {"productName": product_name},
        "lens": {"specialized": {}},
    }

    assert _record_semantics(tmp_path, path, record, set()) == [
        Diagnostic(
            "data/records/lenses/example/example.json/lens/specialized",
            f"productName identifies {feature!r}, but lens.specialized.{feature} is absent",
        )
    ]


def test_lens_semantics_do_not_match_specialized_name_substrings(tmp_path: Path) -> None:
    """Check that the word Macron does not trigger the macro lens rule.

    Args:
        tmp_path: Repository root for the example lens.
    """
    path = tmp_path / "data/records/lenses/example/example.json"
    record: dict[str, Any] = {
        "id": "example",
        "identity": {"productName": "Example Macron Lens"},
        "lens": {"specialized": {}},
    }

    assert _record_semantics(tmp_path, path, record, set()) == []


def test_hood_model_lookup_checks_strings_alongside_invalid_options(tmp_path: Path) -> None:
    """Report malformed options and flag only the host with an unknown hood model.

    Args:
        tmp_path: Temporary repository for a lens with two filter interfaces.

    Raises:
        OSError: Preparing the temporary repository failed.
        RepositoryError: A repository input could not be read.
        Unresolvable: A copied schema reference could not be resolved.
        AssertionError: Validation missed the type error or flagged the wrong host.
    """
    copy_repository_metadata(tmp_path)
    path = "data/records/lenses/example/a.json"
    interfaces = [
        {
            "type": "front-thread",
            "diameterMm": 52,
            "host": {"kind": "accessory", "category": "lens-hood", "modelNumberOptions": options},
        }
        for options in ([{}, "H1"], [[], "H2"])
    ]
    record = {
        "id": "a",
        "physical": {"filterInterfaces": interfaces},
        "accessories": {"lensHoods": [{"modelNumberOptions": ["H1"]}]},
    }
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_text(json.dumps(record), encoding="utf-8")

    diagnostics = validate_repository(tmp_path, include_generated=False)

    filters = f"{path}/physical/filterInterfaces"
    assert any(error.path == filters for error in diagnostics)
    assert [error for error in diagnostics if error.path.endswith("/host")] == [
        Diagnostic(
            f"{filters}/1/host", "lens-hood model numbers must resolve in accessories.lensHoods"
        )
    ]


def test_optical_construction_groups_must_not_exceed_elements(tmp_path: Path) -> None:
    """Reject an optical construction with seven groups but only six elements.

    Args:
        tmp_path: Repository root for the lens and its optical construction diagnostic.
    """
    path = tmp_path / "data/records/lenses/example/example.json"
    record: dict[str, Any] = {
        "id": "example",
        "lens": {"opticalConstruction": {"groups": 7, "elements": 6}},
    }
    assert _record_semantics(tmp_path, path, record, set()) == [
        Diagnostic(
            "data/records/lenses/example/example.json/lens/opticalConstruction",
            "groups must not exceed elements",
        )
    ]
