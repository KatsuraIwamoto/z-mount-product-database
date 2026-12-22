"""Check research decisions, source relationships, and coverage of product fields."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest
from referencing.exceptions import Unresolvable

from tests.helpers import ROOT, _object, copy_repository_metadata
from z_mount_product_database.repository import JsonObject, record_paths
from z_mount_product_database.validation import Diagnostic, validate_repository
from z_mount_product_database.validation.research import (
    ADAPTER_RESEARCH_COVERAGE_PATHS,
    LENS_RESEARCH_COVERAGE_PATHS,
    _accepted_checked_paths,
    _lifecycle_review_diagnostics,
    _research_coverage_diagnostics,
    _research_source_metadata_diagnostics,
)


def test_research_loader_distinguishes_datasets_and_reports_misplaced_files(tmp_path: Path) -> None:
    """Read same-named results once per path and report misplaced files and unknown datasets.

    Results in unknown datasets still participate in cross-dataset metadata checks.

    Args:
        tmp_path: Empty temporary repository for the research and registry checks.

    Raises:
        OSError: Setup failed and may have left partial files under tmp_path.
        RepositoryError: A fixture cannot be read as a JSON object.
        Unresolvable: A copied schema reference cannot be resolved.
    """
    copy_repository_metadata(tmp_path)
    lenses = Path("research/results/lenses/example/shared.json")
    adapters = Path("research/results/adapters/example/shared.json")
    other = Path("research/results/other/example/shared.json")
    misplaced = Path("research/results/lenses/misplaced.json")
    for path in (lenses, adapters, other, misplaced):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("{}", encoding="utf-8")

    # An unknown dataset still participates in cross-dataset source checks.
    source = {
        "url": "https://example.com/shared",
        "publisherRelationship": "manufacturer-or-brand",
        "sourceType": "catalog",
    }
    (tmp_path / other).write_text(json.dumps({"sources": [source]}), encoding="utf-8")
    (tmp_path / lenses).write_text(
        json.dumps({"sources": [{**source, "sourceType": "product-page"}]}), encoding="utf-8"
    )
    # Count reads across all validation modules, including the registry checks.
    with patch.object(Path, "open", autospec=True, side_effect=Path.open) as read:
        diagnostics = validate_repository(tmp_path, include_generated=False)

    reads = Counter(
        call.args[0]
        for call in read.call_args_list
        if call.args[0].is_relative_to(tmp_path / "research/results")
    )
    assert reads == Counter([tmp_path / lenses, tmp_path / adapters, tmp_path / other])
    assert {d.path for d in diagnostics if d.message.startswith("research results must be")} == {
        other.as_posix(),
        misplaced.as_posix(),
    }
    assert any("inconsistent metadata" in d.message for d in diagnostics)


def test_shared_source_checks_use_the_dataset_name_on_disk(tmp_path: Path) -> None:
    """Read a result under Lenses once and report its source error with that spelling.

    A case-insensitive file system also finds this file when scanning lenses.

    Args:
        tmp_path: Empty repository for the mixed-case dataset directory.

    Raises:
        OSError: Setup left an incomplete fixture or the dataset directories could not be compared.
        RepositoryError: A fixture cannot be read as a JSON object.
        Unresolvable: A copied schema reference cannot be resolved.
    """
    copy_repository_metadata(tmp_path)
    path = tmp_path / "research/results/Lenses/example/one.json"
    path.parent.mkdir(parents=True)
    source = {
        "url": "https://example.com/one",
        "publisherRelationship": "authorized-retailer",
        "sourceType": "retailer-listing",
    }
    path.write_text(json.dumps({"sources": [source]}), encoding="utf-8")

    with patch.object(Path, "open", autospec=True, side_effect=Path.open) as read:
        diagnostics = validate_repository(tmp_path, include_generated=False)

    assert sum(call.args[0].name == "one.json" for call in read.call_args_list) == 1
    assert [d.path for d in diagnostics if d.message == "use 'retailer' for retail sources"] == [
        "research/results/Lenses/example/one.json/sources/0/publisherRelationship"
    ]


@pytest.mark.parametrize("dataset", ["lenses", "adapters"])
def test_linked_research_directory_reports_misplaced_results(tmp_path: Path, dataset: str) -> None:
    """Report misplaced JSON under a linked dataset directory using its repository path.

    Args:
        tmp_path: Empty temporary repository for the link and its target.
        dataset: Research dataset whose directory is a symbolic link.

    Raises:
        OSError: Fixture setup failed and may have left partial files under tmp_path.
        RepositoryError: A copied input cannot be read as a JSON object.
        Unresolvable: A copied schema reference cannot be resolved.
    """
    copy_repository_metadata(tmp_path)
    target = tmp_path / "target"
    target.mkdir()
    (target / "misplaced.json").write_text("{}", encoding="utf-8")
    directory = tmp_path / "research/results" / dataset
    directory.parent.mkdir(parents=True)
    directory.symlink_to(target, target_is_directory=True)

    expected = Diagnostic(
        f"research/results/{dataset}/misplaced.json",
        f"research results must be research/results/{dataset}/<brand-id>/<result-id>.json",
    )
    assert expected in validate_repository(tmp_path, include_generated=False)


@pytest.mark.parametrize("later_dataset", ["lenses", "adapters"])
def test_research_checks_each_result_before_reading_the_next(
    tmp_path: Path, later_dataset: str
) -> None:
    """Raise the first lens schema error before decoding a later malformed result.

    Args:
        tmp_path: Empty repository for temporary schemas and research results.
        later_dataset: Dataset containing the unreadable result after the first lens.

    Raises:
        OSError: Fixture setup failed and may have left partial files under tmp_path.
        RepositoryError: A copied input or the first result cannot be read.
        AssertionError: The copied schema is not an object.
    """
    copy_repository_metadata(tmp_path)
    schema = tmp_path / "schemas/lenses/research-result.schema.json"
    schema.write_text(
        json.dumps({**_object(schema), "$ref": "missing.schema.json"}), encoding="utf-8"
    )
    first = tmp_path / "research/results/lenses/example/a.json"
    later = tmp_path / "research/results" / later_dataset / "example/b.json"
    first.parent.mkdir(parents=True)
    later.parent.mkdir(parents=True, exist_ok=True)
    first.write_text("{}", encoding="utf-8")
    later.write_text("{", encoding="utf-8")

    with pytest.raises(Unresolvable, match="missing[.]schema[.]json"):
        validate_repository(tmp_path, include_generated=False)


@pytest.mark.parametrize(
    ("brand", "relationship", "source_type", "conflict"),
    [
        ("example", "manufacturer-or-brand", "collection", True),
        ("other", "authorized-distributor", "collection", True),
        ("example", "authorized-distributor", "catalog", True),
        ("other", "authorized-distributor", "catalog", False),
    ],
)
def test_shared_source_type_is_global_and_relationship_is_per_brand(
    brand: str, relationship: str, source_type: str, conflict: bool
) -> None:
    """For each URL, require one source type across datasets and one publisher role per brand.

    Args:
        brand: Brand of the lens in the shared catalog.
        relationship: Publisher's role for the lens brand.
        source_type: Page type recorded for the lens.
        conflict: Whether the two source entries should trigger a diagnostic.
    """
    results: dict[Path, JsonObject] = {}
    for dataset, brand_id, role, page_type in (
        ("adapters", "example", "manufacturer-or-brand", "catalog"),
        ("lenses", brand, relationship, source_type),
    ):
        path = Path("research/results") / dataset / brand_id / f"{dataset}.json"
        results[path] = {
            "subject": {"brandId": brand_id},
            "sources": [
                {
                    "url": "https://example.com/products",
                    "publisherRelationship": role,
                    "sourceType": page_type,
                }
            ],
        }

    diagnostics = _research_source_metadata_diagnostics(results)
    if conflict:
        assert len(diagnostics) == 1
        assert diagnostics[0].path == "research/results/adapters/example/adapters.json/sources/0"
        assert "source URL 'https://example.com/products' has inconsistent metadata" in (
            diagnostics[0].message
        )
        assert "manufacturer-or-brand/catalog" in diagnostics[0].message
        assert f"{relationship}/{source_type}" in diagnostics[0].message
    else:
        assert diagnostics == []


def test_data_version_date_covers_every_research_review() -> None:
    """Require the data version to be at least as recent as the latest research review.

    Raises:
        RepositoryError: A version file or research result cannot be read as JSON.
        KeyError: A required date field is missing.
        ValueError: A date is invalid or no research results exist.
    """
    data_version_date = date.fromisoformat(
        cast("str", _object(ROOT / "config/versions.json")["dataVersion"]).replace(".", "-")
    )
    reviewed_on = [
        date.fromisoformat(cast("str", _object(path)["reviewedOn"]))
        for path in sorted((ROOT / "research" / "results").rglob("*.json"))
    ]
    assert max(reviewed_on) <= data_version_date


def test_every_record_has_one_paired_included_research_result() -> None:
    """Pair each lens dataset record with exactly one included result under the same brand.

    Raises:
        RepositoryError: A lens record or research result cannot be read as JSON.
        KeyError: An ID or decision field needed to pair the files is missing.
    """
    records = {_object(path)["id"]: path for path in record_paths(ROOT)}
    included: list[str] = []
    for path in sorted((ROOT / "research" / "results" / "lenses").glob("*/*.json")):
        result = _object(path)
        assert "schemaVersion" not in result
        decision = cast("dict[str, Any]", result["decision"])
        if decision["status"] == "included":
            record_id = cast("str", decision["recordId"])
            included.append(record_id)
            assert record_id in records
            assert path.parent.name == records[record_id].parent.name
    assert len(included) == len(set(included))
    assert set(included) == set(records)


def test_decided_research_results_have_sources() -> None:
    """Require at least one source for each included or excluded research result.

    Raises:
        RepositoryError: A research result cannot be read as JSON.
        KeyError: The decision, status, or sources field is missing.
    """
    for path in sorted((ROOT / "research" / "results").rglob("*.json")):
        result = _object(path)
        decision = cast("dict[str, Any]", result["decision"])
        sources = cast("list[Any]", result["sources"])
        if decision["status"] in {"included", "excluded"}:
            assert sources, path


def test_research_checked_coverage_tracks_canonical_field_groups() -> None:
    """Require evidence for reported facts, declared specializations, and each official URL."""
    record: dict[str, Any] = {
        "identity": {"productName": "Example"},
        "officialProductPages": [
            {
                "url": "https://example.com/product",
            }
        ],
        "electronics": {
            "electronicContacts": False,
            "autofocus": False,
        },
        "conversionOptics": {"present": False},
    }
    diagnostics = _research_coverage_diagnostics(
        "research/results/adapters/example.json",
        record,
        [
            {
                "url": "https://example.com/other-page",
                "publisherRelationship": "manufacturer-or-brand",
                "checked": ["identity", "officialProductPages", "conversionOptics"],
            }
        ],
        ("identity", "officialProductPages", "electronics", "conversionOptics"),
    )
    assert diagnostics == [
        Diagnostic(
            "research/results/adapters/example.json/sources",
            "official product page 'https://example.com/product' has no matching checked source",
        ),
        Diagnostic(
            "research/results/adapters/example.json/sources",
            "canonical field group 'electronics' has no checked source coverage",
        ),
    ]
    assert (
        _research_coverage_diagnostics(
            "research/results/adapters/example.json",
            record,
            [
                {
                    "url": "https://example.com/product",
                    "publisherRelationship": "manufacturer-or-brand",
                    "checked": ["identity", "officialProductPages"],
                }
            ],
            ("identity", "officialProductPages"),
        )
        == []
    )
    assert (
        _research_coverage_diagnostics(
            "research/results/adapters/example.json",
            record,
            None,
            ("identity",),
        )[0].message
        == "canonical field group 'identity' has no checked source coverage"
    )

    specialized_record: dict[str, Any] = {"lens": {"specialized": {"cinema": {}}}}
    assert _research_coverage_diagnostics(
        "research/results/lenses/example.json",
        specialized_record,
        [{"publisherRelationship": "manufacturer-or-brand", "checked": []}],
        ("lens.specialized",),
    ) == [
        Diagnostic(
            "research/results/lenses/example.json/sources",
            "canonical field group 'lens.specialized' has no checked source coverage",
        )
    ]


def test_research_checked_coverage_uses_exact_paths_and_value_states() -> None:
    """Require exact paths for empty lists and false values while allowing uncovered nulls."""
    record: dict[str, Any] = {
        "physical": {
            "weightMeasurements": [],
            "officialEnvironmentalProtectionClaims": None,
        },
        "mount": {"electronicContacts": {"present": False}},
    }

    assert _research_coverage_diagnostics(
        "research/results/lenses/example.json",
        record,
        [
            {
                "publisherRelationship": "manufacturer-or-brand",
                "checked": ["physical", "mount"],
            }
        ],
        (
            "physical.weightMeasurements",
            "physical.officialEnvironmentalProtectionClaims",
            "mount.electronicContacts",
        ),
    ) == [
        Diagnostic(
            "research/results/lenses/example.json/sources",
            "canonical field group 'physical.weightMeasurements' has no checked source coverage",
        ),
        Diagnostic(
            "research/results/lenses/example.json/sources",
            "canonical field group 'mount.electronicContacts' has no checked source coverage",
        ),
    ]


def test_research_checked_coverage_respects_source_relationships() -> None:
    """Count all checked paths for distributors and only eligible paths for retailer images."""
    record: dict[str, Any] = {
        "identity": {
            "productName": "Example",
            "modelNumberOptions": ["EXAMPLE-1"],
        },
        "mountConfigurations": [
            {
                "lensSideMountSystemId": "example",
                "cameraSideMountSystemId": "nikon-z",
            }
        ],
        "electronics": {"electronicContacts": False},
        "physical": {"weightMeasurements": []},
    }
    coverage_paths = (
        "identity",
        "identity.modelNumberOptions",
        "mountConfigurations",
        "electronics",
        "physical.weightMeasurements",
    )

    assert (
        _research_coverage_diagnostics(
            "research/results/adapters/example.json",
            record,
            [
                {
                    "publisherRelationship": "authorized-distributor",
                    "checked": list(coverage_paths),
                }
            ],
            coverage_paths,
        )
        == []
    )

    assert _accepted_checked_paths(
        {
            "url": "https://www.bhphotovideo.com/images/adapter.jpg",
            "publisherRelationship": "retailer",
            "sourceType": "image",
            "checked": [
                "identity",
                "electronics",
                "mechanisms",
                "physical.tripodSupport",
                "physical.weightMeasurements",
            ],
        }
    ) == {"identity", "electronics", "mechanisms", "physical.tripodSupport"}
    assert (
        _accepted_checked_paths(
            {
                "publisherRelationship": "retailer",
                "sourceType": "image",
                "checked": ["electronics"],
            }
        )
        == set()
    )

    assert len(
        _research_coverage_diagnostics(
            "research/results/adapters/example.json",
            record,
            [
                {
                    "publisherRelationship": "retailer",
                    "checked": list(coverage_paths),
                }
            ],
            coverage_paths,
        )
    ) == len(coverage_paths)


def test_invalid_publisher_relationship_cannot_support_product_fields() -> None:
    """Ignore all checked fields when the publisher relationship is not a string."""
    assert (
        _accepted_checked_paths({"publisherRelationship": ["retailer"], "checked": ["identity"]})
        == set()
    )


@pytest.mark.parametrize("host", ["bhphotovideo.com", "www.bhphotovideo.com"])
def test_major_retailer_supplemental_coverage(host: str) -> None:
    """Count the weight field for a B&H listing and exclude it for an image at the same URL.

    Args:
        host: Approved B&H listing hostname, with or without the www prefix.
    """
    source = {
        "url": f"https://{host}/c/product/example.html",
        "publisherRelationship": "retailer",
        "sourceType": "retailer-listing",
        "checked": ["lens.stabilization", "physical.weightMeasurements", "officialProductPages"],
    }
    assert _accepted_checked_paths(source) == {
        "lens.stabilization",
        "physical.weightMeasurements",
    }
    source["sourceType"] = "image"
    assert _accepted_checked_paths(source) == {"lens.stabilization"}


def test_bh_image_host_only_supports_visible_fields_from_images() -> None:
    """Count electronics coverage for images on static.bhphoto.com.

    Exclude weight and official page paths for images and all paths for listings on that host."""
    source = {
        "url": "https://static.bhphoto.com/images/adapter.jpg",
        "publisherRelationship": "retailer",
        "sourceType": "image",
        "checked": ["electronics", "physical.weightMeasurements", "officialProductPages"],
    }
    assert _accepted_checked_paths(source) == {"electronics"}

    source["sourceType"] = "retailer-listing"
    assert _accepted_checked_paths(source) == set()


@pytest.mark.parametrize("source_type", ["retailer-listing", "image"])
@pytest.mark.parametrize(
    "url",
    [
        "https://bhphoto.com/images/example.jpg",
        "https://static.bhphoto.com.example.org/images/example.jpg",
        "https://bhphotovideo.com.example.org/product",
        "https://bhphotovideo.com@example.org/product",
        "https://example.org/bhphotovideo.com/product",
        "https://[invalid/product",
    ],
)
def test_major_retailer_coverage_rejects_other_hosts(url: str, source_type: str) -> None:
    """Reject unlisted or malformed hosts even if the URL contains a recognized retailer name.

    Args:
        url: Source URL with an unlisted or malformed host.
        source_type: Listing or image classification to apply to the URL.
    """
    assert (
        _accepted_checked_paths(
            {
                "url": url,
                "publisherRelationship": "retailer",
                "sourceType": source_type,
                "checked": ["lens.stabilization"],
            }
        )
        == set()
    )


def test_major_retailer_images_preserve_mount_and_model_number_coverage() -> None:
    """Count the mount and model number paths checked for an eligible retailer image."""
    paths = {"identity.modelNumberOptions", "mount", "mount.adapter", "mountConfigurations"}
    assert (
        _accepted_checked_paths(
            {
                "url": "https://www.bhphotovideo.com/images/example.jpg",
                "publisherRelationship": "retailer",
                "sourceType": "image",
                "checked": list(paths),
            }
        )
        == paths
    )


@pytest.mark.parametrize("dataset", ["lenses", "adapters"])
def test_research_rejects_legacy_retailer_relationship(dataset: str) -> None:
    """Reject the legacy value even for a listed retailer used only to check availability.

    Args:
        dataset: Research directory to check.
    """
    path = Path("research/results") / dataset / "example/example.json"
    source = {
        "url": "https://www.bhphotovideo.com/c/product/example.html",
        "publisherRelationship": "authorized-retailer",
        "sourceType": "retailer-listing",
        "decisionChecks": ["availability"],
    }
    results: dict[Path, JsonObject] = {path: {"sources": [source]}}

    assert _research_source_metadata_diagnostics(results) == [
        Diagnostic(
            f"research/results/{dataset}/example/example.json/sources/0/publisherRelationship",
            "use 'retailer' for retail sources",
        )
    ]
    assert _accepted_checked_paths({**source, "checked": ["identity"]}) == set()


def test_lifecycle_dates_must_not_postdate_the_paired_research_review(tmp_path: Path) -> None:
    """Flag only the announcement and designation dates after the paired review date.

    Args:
        tmp_path: Repository root for the example record and its dated field diagnostics.
    """
    path = tmp_path / "data/records/lenses/example/example.json"
    record: dict[str, Any] = {
        "lifecycle": {
            "announcementDate": "2026-09-03",
            "officialDesignations": [
                {"observedOn": "2026-09-01"},
                {"observedOn": "2026-09-04"},
            ],
        }
    }

    assert _lifecycle_review_diagnostics(tmp_path, path, record, date(2026, 9, 2)) == [
        Diagnostic(
            "data/records/lenses/example/example.json/lifecycle/announcementDate",
            "must not be later than paired research reviewedOn",
        ),
        Diagnostic(
            "data/records/lenses/example/example.json/lifecycle/officialDesignations/1/observedOn",
            "must not be later than paired research reviewedOn",
        ),
    ]


def test_research_coverage_paths_follow_checked_schema_paths() -> None:
    """Match coverage paths to both schemas, excluding the lens parent path physical.

    Raises:
        RepositoryError: A research result schema cannot be read as JSON.
        KeyError: A schema lacks the enumeration of checkable product fields.
    """
    lens_schema = _object(ROOT / "schemas/lenses/research-result.schema.json")
    adapter_schema = _object(ROOT / "schemas/adapters/research-result.schema.json")
    lens_paths = set(lens_schema["$defs"]["productFieldPath"]["enum"])
    adapter_paths = set(adapter_schema["$defs"]["productFieldPath"]["enum"])

    assert set(LENS_RESEARCH_COVERAGE_PATHS) == lens_paths - {"physical"}
    assert set(ADAPTER_RESEARCH_COVERAGE_PATHS) == adapter_paths
