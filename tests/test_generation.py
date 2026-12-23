"""Check deterministic distributions, the product list, and recovery from interrupted writes."""

from __future__ import annotations

import hashlib
import os
import stat
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest
import rfc8785
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from tests.helpers import ROOT, _object
from z_mount_product_database.generation import (
    ADAPTER_FULL_PATH,
    FULL_PATH,
    LIGHT_PATH,
    PRODUCTS_PATH,
    GenerationError,
    ResearchSummary,
    _content_hash,
    _greatest_reproduction_magnifications,
    _json_bytes,
    _lifecycle_statistics,
    _research_markdown_lines,
    _write_transaction,
    build_artifacts,
)
from z_mount_product_database.repository import adapter_record_paths, record_paths
from z_mount_product_database.validation.schemas import PUBLIC_SCHEMA_PATHS


def _payload_hash(value: Any) -> str:
    """Compute the expected distribution hash independently of the generator.

    Args:
        value: Reference data and the ordered record array included in the hash.

    Returns:
        The sha256: prefix followed by the lowercase hex digest of the RFC 8785 bytes.

    Raises:
        CanonicalizationError: The payload cannot be represented in canonical JSON.
    """
    payload = rfc8785.dumps(value)
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def _is_ordered_recursive_subset(subset: Any, source: Any) -> bool:
    """Verify that retained Light fields and array entries occur in the matching Full record.

    Args:
        subset: Value in the Light distribution.
        source: Corresponding Full value.

    Returns:
        True if fields match recursively, retained array entries stay in order, and
        scalar types and values match exactly. Otherwise returns False.
    """
    if isinstance(subset, dict):
        return isinstance(source, dict) and all(
            key in source and _is_ordered_recursive_subset(value, source[key])
            for key, value in subset.items()
        )
    if isinstance(subset, list):
        if not isinstance(source, list):
            return False
        source_index = 0
        for item in subset:
            while source_index < len(source) and not _is_ordered_recursive_subset(
                item, source[source_index]
            ):
                source_index += 1
            if source_index == len(source):
                return False
            source_index += 1
        return True
    return type(subset) is type(source) and subset == source


def _magnification_upper_bound(measurement: dict[str, Any]) -> int | float:
    """Find the largest reproduction ratio represented by one focus measurement.

    Args:
        measurement: An object containing a value, a maximum, or a nonempty list of ratios.

    Returns:
        The single value, upper endpoint, or greatest listed ratio.

    Raises:
        KeyError: None of the supported measurement fields is present.
        ValueError: The list of ratios is empty.
    """
    if "value" in measurement:
        return cast("int | float", measurement["value"])
    if "maximum" in measurement:
        return cast("int | float", measurement["maximum"])
    return max(cast("list[int | float]", measurement["values"]))


def _public_validator(name: str) -> Draft202012Validator:
    """Build a validator using only schema resources available to distribution users.

    Args:
        name: Public schema path relative to schemas/.

    Returns:
        A Draft 2020-12 validator with format checks and local public references.

    Raises:
        RepositoryError: A public schema cannot be read as JSON.
        KeyError: The requested schema is missing or a resource lacks its public ID.
        CannotDetermineSpecification: A public schema omits the dialect declaration.
        UnknownDialect: A public schema declares an unsupported dialect.
    """
    resources: list[tuple[str, Resource[Any]]] = []
    schemas: dict[str, dict[str, Any]] = {}
    for schema_name in PUBLIC_SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / schema_name)
        schemas[schema_name] = schema
        resources.append((cast("str", schema["$id"]), Resource.from_contents(schema)))
    return Draft202012Validator(
        schemas[name],
        registry=Registry[Any]().with_resources(resources),
        format_checker=FormatChecker(),
    )


def test_generated_files_are_exact_and_deterministic() -> None:
    """Require two builds to produce identical bytes for all four committed artifacts.

    Raises:
        RepositoryError: A generation input cannot be read as JSON.
        GenerationError: A payload cannot be canonicalized for hashing.
        OSError: A committed file cannot be read for comparison.
    """
    outputs = build_artifacts(ROOT)
    assert set(outputs) == {FULL_PATH, LIGHT_PATH, ADAPTER_FULL_PATH, PRODUCTS_PATH}
    for path, content in outputs.items():
        assert (ROOT / path).read_bytes() == content
    assert outputs == build_artifacts(ROOT)


def test_content_hash_uses_rfc8785_reference_vector() -> None:
    """Verify that reordering keys preserves the reference hash and reversing an array changes it.

    Raises:
        CanonicalizationError: The reference data cannot be serialized to canonical JSON.
        GenerationError: The generator cannot hash a valid variation of the test vector.
    """
    products: list[Any] = [
        {
            "z": ["line\nbreak", 9007199254740991],
            "nested": {"雪": 1e-7, "a": -0.0},
            "one": 1.0,
        }
    ]
    canonical = (
        b'[{"nested":{"a":0,"\xe9\x9b\xaa":1e-7},"one":1,"z":["line\\nbreak",9007199254740991]}]'
    )
    expected_hash = "sha256:7ebf6770e78df4de82d8b19aa6b038a568a682bd2e0b80ef18fe1426b7d5bccc"

    assert rfc8785.dumps(products) == canonical
    assert _content_hash(products) == expected_hash
    assert (
        _content_hash(
            [
                {
                    "one": 1.0,
                    "nested": {"a": -0.0, "雪": 1e-7},
                    "z": ["line\nbreak", 9007199254740991],
                }
            ]
        )
        == expected_hash
    )
    assert _content_hash([{**products[0], "z": list(reversed(products[0]["z"]))}]) != expected_hash

    first_root: dict[str, Any] = {"schemaVersion": "1.0.0", "products": products}
    second_root: dict[str, Any] = {"schemaVersion": "9.0.0", "products": products}
    assert _content_hash(first_root["products"]) == _content_hash(second_root["products"])


@pytest.mark.parametrize("value", [9007199254740992, float("nan"), float("inf")])
def test_content_hash_rejects_values_outside_rfc8785_domain(value: int | float) -> None:
    """Require a generation error when a number cannot be represented by RFC 8785.

    Args:
        value: An integer outside the safe range or a non-finite floating-point value.
    """
    with pytest.raises(GenerationError, match="Cannot canonicalize contentHash payload"):
        _content_hash([value])


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_json_encoding_rejects_nonfinite_numbers(value: float) -> None:
    """Reject non-finite values even when they originate in memory.

    Args:
        value: Non-finite number to encode inside a JSON document.
    """
    with pytest.raises(ValueError, match="JSON"):
        _json_bytes({"value": value})


def test_generated_files_are_world_readable(tmp_path: Path) -> None:
    """Check that both new and replaced artifacts have file mode 0644.

    Args:
        tmp_path: Temporary repository with one existing artifact and one new destination.

    Raises:
        GenerationError: Staging or replacing either artifact failed.
        OSError: Preparing the existing artifact, resolving the root, or reading file modes failed.
    """
    path = Path("dist/example.json")
    existing = Path("PRODUCTS.md")
    (tmp_path / existing).write_bytes(b"old")
    (tmp_path / existing).chmod(0o600)
    _write_transaction(tmp_path, {path: b"{}\n", existing: b"new"})
    assert stat.S_IMODE((tmp_path / path).stat().st_mode) == 0o644
    assert stat.S_IMODE((tmp_path / existing).stat().st_mode) == 0o644


def test_generated_files_are_restored_when_replacement_is_interrupted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Restore both files and their permissions if the second rename is followed by an interrupt.

    Args:
        tmp_path: Temporary directory holding the original and replacement files.
        monkeypatch: Pytest fixture that restores os.replace after the test.

    Raises:
        OSError: Fixture setup, root resolution, or verification failed.
        GenerationError: A write failed before the interrupt, or rollback or cleanup
            failed afterward. Changed files or temporary files may remain.
    """
    outputs = {Path("one.json"): b"new one", Path("two.json"): b"new two"}
    for path in outputs:
        (tmp_path / path).write_bytes(f"old {path.stem}".encode())
    (tmp_path / "one.json").chmod(0o600)
    (tmp_path / "two.json").chmod(0o640)

    real_replace = os.replace
    replacement_count = 0

    def interrupt_second_replace(source: Any, destination: Any) -> None:
        """Interrupt the transaction immediately after replacing the second file.

        Args:
            source: Staged file to move into place.
            destination: Final path to overwrite in the temporary repository.

        Raises:
            OSError: The replacement failed after the call counter advanced.
            KeyboardInterrupt: Both files now contain the new bytes and need rollback.
        """
        nonlocal replacement_count
        replacement_count += 1
        real_replace(source, destination)
        if replacement_count == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", interrupt_second_replace)
    with pytest.raises(KeyboardInterrupt):
        _write_transaction(tmp_path, outputs)

    assert (tmp_path / "one.json").read_bytes() == b"old one"
    assert (tmp_path / "two.json").read_bytes() == b"old two"
    assert stat.S_IMODE((tmp_path / "one.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "two.json").stat().st_mode) == 0o640
    assert not list(tmp_path.glob("*.tmp"))


def test_failed_replacement_leaves_its_destination_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Restore earlier files without rewriting the file that refused replacement.

    Args:
        tmp_path: Temporary repository with one writable and one locked destination.
        monkeypatch: Pytest fixture that restores os.replace after the test.

    Raises:
        OSError: Fixture setup, root resolution, or verification failed.
    """
    first = tmp_path / "first.json"
    locked = tmp_path / "locked.json"
    first.write_bytes(b"original")
    locked.write_bytes(b"locked")
    # Rewriting identical bytes would still change the modification time.
    os.utime(locked, (1, 1))
    original_time = locked.stat().st_mtime_ns
    replace = os.replace

    def reject_locked_file(source: Path, destination: Path) -> None:
        """Refuse to replace the locked file before the rename takes effect.

        Args:
            source: Staged file in the temporary repository.
            destination: Final path requested by the transaction.

        Raises:
            PermissionError: The locked file remains untouched.
            OSError: A different replacement failed in the temporary repository.
        """
        if destination == locked:
            raise PermissionError("locked destination")
        replace(source, destination)

    monkeypatch.setattr(os, "replace", reject_locked_file)
    with pytest.raises(GenerationError, match="locked destination"):
        _write_transaction(tmp_path, {Path("first.json"): b"new", Path("locked.json"): b"new"})

    assert first.read_bytes() == b"original"
    assert locked.read_bytes() == b"locked"
    assert locked.stat().st_mtime_ns == original_time
    assert not list(tmp_path.glob("*.tmp"))


def test_rollback_reports_each_failure_and_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Restore earlier outputs and remove new files even when two restorations fail.

    Args:
        tmp_path: Temporary repository with three existing files.
        monkeypatch: Pytest fixture that restores os.replace after the test.

    Raises:
        OSError: Fixture setup, root resolution, or reading the remaining files failed.
    """
    for name in ("first", "second", "third"):
        (tmp_path / name).write_bytes(b"old")
    replace = os.replace

    def simulate_failures(source: Path, destination: Path) -> None:
        """Fail the last update and two subsequent attempts to restore old bytes.

        Args:
            source: Temporary file holding the new or original bytes.
            destination: Output being updated or restored.

        Raises:
            PermissionError: The requested update or restoration was refused.
            OSError: Reading or moving a temporary file failed.
        """
        if destination.name == "last":
            raise PermissionError("update failed")
        if destination.name in {"second", "third"} and source.read_bytes() == b"old":
            raise PermissionError("restore failed")
        replace(source, destination)

    monkeypatch.setattr(os, "replace", simulate_failures)
    outputs = {Path(name): b"new" for name in ("first", "added", "second", "third", "last")}
    with pytest.raises(GenerationError) as failure:
        _write_transaction(tmp_path, outputs)
    message = str(failure.value)
    assert "update failed" in message
    assert "second" in message and "third" in message
    assert (tmp_path / "first").read_bytes() == b"old"
    assert (tmp_path / "second").read_bytes() == b"new"
    assert (tmp_path / "third").read_bytes() == b"new"
    assert not (tmp_path / "added").exists()
    assert not (tmp_path / "last").exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_transaction_rejects_external_destinations(tmp_path: Path) -> None:
    """Reject absolute paths, parent traversal, and symbolic links in destination paths.

    Args:
        tmp_path: Parent of the temporary repository and its external neighbor.

    Raises:
        OSError: Directory, link, or file setup or verification failed.
    """
    root = tmp_path / "repo"
    root.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    target = external / "output.json"
    target.write_bytes(b"original")
    (root / "dist").symlink_to(external, target_is_directory=True)
    (root / "file.json").symlink_to(target)
    for path in (
        target,
        Path("../external/output.json"),
        Path("dist/output.json"),
        Path("file.json"),
    ):
        with pytest.raises(GenerationError):
            _write_transaction(root, {path: b"new"})
        assert target.read_bytes() == b"original"
        assert (root / "file.json").is_symlink()
        assert not list(external.glob("*.tmp"))


def test_lifecycle_statistics_count_each_designation_once_per_product() -> None:
    """Count one product per designation type even when two regions report it.

    Raises:
        AssertionError: The count includes the same product twice or omits a product or type.
    """
    records: list[dict[str, Any]] = [
        {
            "lifecycle": {
                "announcementDate": None,
                "officialDesignations": [
                    {"type": "discontinued", "region": "JP"},
                    {"type": "discontinued", "region": "US"},
                    {"type": "sales-ended", "region": "JP"},
                ],
            }
        },
        {
            "lifecycle": {
                "announcementDate": None,
                "officialDesignations": [{"type": "discontinued", "region": "JP"}],
            }
        },
    ]
    _, _, _, counts = _lifecycle_statistics(records)
    assert counts == {"discontinued": 2, "sales-ended": 1}


def test_warning_counts_an_excluded_result_with_multiple_questions_once() -> None:
    """Count only the excluded candidate with open questions, once in each language.

    Raises:
        KeyError: The example source lacks a URL.
        AssertionError: A warning omits the excluded count or counts candidates incorrectly.
    """
    # Only one of the three excluded candidates appears in the attention table.
    summary: ResearchSummary = (
        Counter(excluded=3),
        [
            (
                1,
                "excluded",
                "Example lens",
                "https://example.org/result",
                ["Which mounts were sold?", "Was a second version released?"],
                "2026-01-01",
                [{"url": "https://example.org/product"}],
            )
        ],
        2,
        0,
    )
    lines = _research_markdown_lines("lenses", summary)
    assert any("1 marked `excluded`" in line for line in lines)
    assert any("`excluded` が 1件" in line for line in lines)


def test_products_markdown_is_a_linked_brand_inventory() -> None:
    """Check inventories, research totals, bilingual warnings, and links against the source files.

    Raises:
        OSError: The product list cannot be read.
        UnicodeDecodeError: The product list cannot be decoded as text.
        RepositoryError: A record, research result, or version file cannot be read as JSON.
        KeyError: An input lacks a required inventory field.
        IndexError: The lens section heading is missing.
        ValueError: An expected section, notice, or license link is missing.
        StopIteration: No lens without an official page or no matching research result
            is available to exercise the fallback link.
    """
    markdown = (ROOT / PRODUCTS_PATH).read_text()
    records = [_object(path) for path in record_paths(ROOT)]
    adapters = [_object(path) for path in adapter_record_paths(ROOT)]
    brands = {record["identity"]["brandId"] for record in records}
    adapter_brands = {record["identity"]["brandId"] for record in adapters}
    lens_research_results = [
        _object(path)
        for path in sorted((ROOT / "research" / "results" / "lenses").glob("*/*.json"))
    ]
    adapter_research_results = [
        _object(path)
        for path in sorted((ROOT / "research" / "results" / "adapters").glob("*/*.json"))
    ]
    lens_status_counts = Counter(result["decision"]["status"] for result in lens_research_results)
    adapter_status_counts = Counter(
        result["decision"]["status"] for result in adapter_research_results
    )
    lens_attention = [result for result in lens_research_results if result.get("unresolved")]
    adapter_attention = [result for result in adapter_research_results if result.get("unresolved")]
    product_type_counts = Counter(record["productType"] for record in records)
    published_announcement_dates = sum(
        record["lifecycle"]["announcementDate"] is not None for record in records
    )
    data_version = _object(ROOT / "config" / "versions.json")["dataVersion"]
    blob_url = f"https://github.com/KatsuraIwamoto/z-mount-product-database/blob/{data_version}"
    lens_heading = (
        "## Lens and related optical product dataset / レンズと関連光学製品のデータセット"
    )
    adapter_heading = "## Mount adapter dataset / マウントアダプターのデータセット"
    lens_section, adapter_section = markdown.split(lens_heading, maxsplit=1)[1].split(
        adapter_heading, maxsplit=1
    )

    assert markdown.startswith("# Products / 製品一覧\n")
    assert "> [!NOTE]" in markdown
    assert markdown.index("> Generated from") < markdown.index("> レンズと関連光学製品")
    assert "It does not mean the product is currently sold, in stock, or available." in markdown
    assert "現在販売中、在庫あり、入手可能であることを意味しません。" in markdown
    assert markdown.index("> [!NOTE]") < markdown.index("> [!WARNING]")
    assert markdown.index("> [!WARNING]") < markdown.index("**Included:**")
    assert markdown.index("**Included:**") < markdown.index("**収録:**")
    assert markdown.index("**収録:**") < markdown.index("[Report a correction or addition")
    assert (
        '"Source mount" identifies the lens-side mount in the marketed adapter configuration.'
        in adapter_section
    )
    assert (
        "すべてのレンズ、カメラ、ファームウェアの組み合わせで動作することは保証しません。"
        in adapter_section
    )
    assert (
        f"**Included:** Lens and related optical product dataset: {len(records)} products "
        f"across {len(brands)} brands; mount adapter dataset: {len(adapters)} products "
        f"across {len(adapter_brands)} brands.\n"
        "\n"
        f"**収録:** レンズと関連光学製品のデータセット：{len(records)}製品、"
        f"{len(brands)}ブランド。マウントアダプターのデータセット："
        f"{len(adapters)}製品、{len(adapter_brands)}ブランド。"
    ) in markdown
    h2_headings = [line for line in markdown.splitlines() if line.startswith("## ")]
    assert h2_headings == [
        "## Contents / 目次",
        "## Dataset overview / データセット概要",
        lens_heading,
        adapter_heading,
    ]
    for anchor in (
        "statistics",
        "lens-dataset",
        "lens-statistics",
        "lens-needs-attention",
        "lens-products-by-brand",
        "adapter-dataset",
        "adapter-statistics",
        "adapter-needs-attention",
        "adapter-products-by-brand",
    ):
        assert f"](#{anchor})" in markdown
    assert markdown.count("\n### ") == 6
    assert markdown.count("\n#### ") == len(brands) + len(adapter_brands) + 4
    assert markdown.count("\n| [") == len(records) + len(adapters)
    assert markdown.count("| [Research result: lenses/") == len(records)
    assert markdown.count("| [Research result: adapters/") == len(adapters)
    assert "](data/" not in markdown
    assert "](research/" not in markdown
    for product_type in ("lens", "teleconverter", "pinhole"):
        assert (
            f"| `productType: {product_type}` | {product_type_counts[product_type]} |"
            in lens_section
        )
    assert (
        f"| Published `announcementDate` / 発売発表日あり | {published_announcement_dates} |"
        in lens_section
    )
    assert (
        f"| `announcementDate: null` | {len(records) - published_announcement_dates} |" in markdown
    )
    for section, products in ((lens_section, records), (adapter_section, adapters)):
        for designation in ("legacy-product", "sales-ended", "production-ended", "discontinued"):
            # A product can carry the same designation in multiple regions.
            count = sum(
                any(
                    item["type"] == designation
                    for item in record["lifecycle"]["officialDesignations"] or []
                )
                for record in products
            )
            assert f"| `officialDesignations: {designation}` | {count} |" in section
    assert f"| Research results / 調査結果データ | {len(lens_research_results)} |" in lens_section
    assert (
        f"| Research results / 調査結果データ | {len(adapter_research_results)} |"
        in adapter_section
    )
    for status in ("included", "excluded", "needs-review"):
        assert f"| `{status}` | {lens_status_counts[status]} |" in lens_section
        assert f"| `{status}` | {adapter_status_counts[status]} |" in adapter_section
    for section, attention, totals in (
        (lens_section, lens_attention, lens_status_counts),
        (adapter_section, adapter_attention, adapter_status_counts),
    ):
        assert (
            f"| Results with unresolved questions / 未解決事項あり | {len(attention)} |" in section
        )
        counts = Counter(result["decision"]["status"] for result in attention)
        assert counts["needs-review"] == totals["needs-review"]
        for status in ("needs-review", "included", "excluded"):
            assert section.count(f"\n| `{status}` | [") == counts[status]
        assert (
            "> **Needs attention:** Results with unresolved questions include "
            f"{counts['needs-review']} marked `needs-review`, {counts['included']} marked "
            f"`included`, and {counts['excluded']} marked `excluded`."
        ) in section
        assert (
            "> **対応が必要:** 未解決事項が残る調査結果は、`needs-review` が "
            f"{counts['needs-review']}件、`included` が {counts['included']}件、"
            f"`excluded` が {counts['excluded']}件です。"
        ) in section
    assert markdown.count("> [!WARNING]") == 3
    zeiss_count = sum(record["identity"]["brandId"] == "zeiss" for record in records)
    assert f"\n#### ZEISS ({zeiss_count})\n" in lens_section
    assert "\n#### Carl Zeiss AG " not in lens_section
    assert (
        "| [ZEISS Otus ML 1.4/35]"
        f"({blob_url}/data/records/lenses/zeiss/zeiss-otus-ml-35mm-f1p4.json)"
    ) in markdown
    assert (
        "[Research result: lenses/zeiss-otus-ml-35mm-f1p4 / 調査結果]"
        f"({blob_url}/research/results/lenses/zeiss/zeiss-otus-ml-35mm-f1p4.json)"
    ) in markdown
    assert "16mm F1.4 DC DN \\| Contemporary" in markdown
    assert (
        f"| [Mount Adapter FTZ]({blob_url}/data/records/adapters/nikon/mount-adapter-ftz.json) "
        "| `mount-adapter-ftz` | Nikon F"
    ) in adapter_section
    assert (
        "[Research result: adapters/mount-adapter-ftz / 調査結果]"
        f"({blob_url}/research/results/adapters/nikon/mount-adapter-ftz.json)"
    ) in adapter_section
    for record in records + adapters:
        for page in record["officialProductPages"]:
            region = page["region"] or "global"
            label = f"{page['publisher']['name']} ({region}/{page['language']})"
            assert f"[{label}](<{page['url']}>)" in markdown
    record_without_page = next(record for record in records if not record["officialProductPages"])
    result_without_page = next(
        result for result in lens_research_results if result["id"] == record_without_page["id"]
    )
    assert (
        f"| `{record_without_page['id']}` | {result_without_page['reviewedOn']} | — | "
        f"[Research result: lenses/{record_without_page['id']} / 調査結果]"
    ) in lens_section
    for result in lens_attention + adapter_attention:
        assert f"| {result['reviewedOn']} |" in markdown
        for index, source in enumerate(result["sources"], 1):
            assert f"[{index}](<{source['url']}>)" in markdown
    assert (
        "https://github.com/KatsuraIwamoto/z-mount-product-database/"
        "issues/new?template=data-correction.yml"
    ) in markdown
    english_license = f"This list is available under [CC BY 4.0]({blob_url}/LICENSES/CC-BY-4.0.txt)"
    japanese_license = f"この一覧は [CC BY 4.0]({blob_url}/LICENSES/CC-BY-4.0.txt)"
    assert markdown.index(english_license) < markdown.index(japanese_license)


def test_full_and_light_contracts() -> None:
    """Check lens metadata, payload hashes, product order, and values retained in Light.

    Raises:
        RepositoryError: The version file or a lens distribution cannot be read as JSON.
        KeyError: A required metadata or product field is missing.
        CanonicalizationError: A distribution payload cannot be hashed as canonical JSON.
    """
    versions = _object(ROOT / "config" / "versions.json")
    full = _object(ROOT / FULL_PATH)
    light = _object(ROOT / LIGHT_PATH)
    full_products = cast("list[Any]", full["products"])
    light_products = cast("list[Any]", light["products"])

    assert set(versions) == {"schemaVersion", "dataVersion"}
    assert full["schemaVersion"] == light["schemaVersion"] == versions["schemaVersion"]
    assert full["dataVersion"] == light["dataVersion"] == versions["dataVersion"]
    assert "releasedOn" not in full and "releasedOn" not in light
    assert "generator" not in full and "generator" not in light
    assert full["license"] == light["license"] == "CC-BY-4.0"
    assert (
        full["licenseUrl"] == light["licenseUrl"] == "https://creativecommons.org/licenses/by/4.0/"
    )
    assert full["referenceData"] == light["referenceData"]
    assert full["contentHash"] == _payload_hash(
        {"referenceData": full["referenceData"], "products": full_products}
    )
    assert light["contentHash"] == _payload_hash(
        {"referenceData": light["referenceData"], "products": light_products}
    )
    assert [item["id"] for item in full_products] == [item["id"] for item in light_products]
    assert all(
        _is_ordered_recursive_subset(light_product, full_product)
        for full_product, light_product in zip(full_products, light_products, strict=True)
    )


def test_adapter_full_contract() -> None:
    """Check adapter versions, record count, ID order, schema markers, and payload hash.

    Raises:
        RepositoryError: The version file or adapter distribution cannot be read as JSON.
        KeyError: A required metadata or adapter field is missing.
        CanonicalizationError: The adapter payload cannot be hashed as canonical JSON.
    """
    versions = _object(ROOT / "config" / "versions.json")
    full = _object(ROOT / ADAPTER_FULL_PATH)
    adapters = cast("list[Any]", full["adapters"])

    assert full["datasetName"] == "Z Mount Adapter Database"
    assert full["datasetVariant"] == "full"
    assert full["schemaVersion"] == versions["schemaVersion"]
    assert full["dataVersion"] == versions["dataVersion"]
    assert full["recordCount"] == len(adapters) == len(adapter_record_paths(ROOT))
    assert full["contentHash"] == _payload_hash(
        {"referenceData": full["referenceData"], "adapters": adapters}
    )
    adapter_ids = [cast("str", adapter["id"]) for adapter in adapters]
    assert adapter_ids == sorted(adapter_ids)
    assert all("$schema" not in adapter for adapter in adapters)


def test_full_datasets_reject_record_schema_markers() -> None:
    """Require both Full schemas to reject a record with its own $schema field.

    Only the in-memory copy of the first record in each distribution is changed.

    Raises:
        RepositoryError: A distribution or schema cannot be read as JSON.
        KeyError: A required record array or public schema ID is missing.
        IndexError: A distribution has no record to modify.
        CannotDetermineSpecification: A public schema omits the dialect declaration.
        UnknownDialect: A public schema declares an unsupported dialect.
        Unresolvable: A schema reference cannot be resolved during validation.
    """
    for path, collection_name, schema_name in (
        (FULL_PATH, "products", "lenses/dataset-full.schema.json"),
        (ADAPTER_FULL_PATH, "adapters", "adapters/dataset-full.schema.json"),
    ):
        dataset = _object(ROOT / path)
        records = cast("list[dict[str, Any]]", dataset[collection_name])
        records[0]["$schema"] = "https://example.com/unexpected.schema.json"
        assert not _public_validator(schema_name).is_valid(dataset)


def test_light_preserves_tied_maximum_magnifications_in_full_order() -> None:
    """Keep tied maxima in Full order without changing any input measurements.

    Raises:
        AssertionError: The selected measurements, their order, or the input values changed.
    """
    # A maximum in the middle exposes both sorting in place and picking the last ratio.
    measurements: list[dict[str, Any]] = [
        {"kind": "maximum", "value": 0.5, "conditions": {}},
        {"kind": "fixed", "value": 0.25, "conditions": {}},
        {"kind": "discrete", "values": [0.4, 0.5, 0.3], "conditions": {}},
    ]
    original = deepcopy(measurements)
    assert _greatest_reproduction_magnifications(measurements) == [original[0], original[2]]
    assert measurements == original


def test_light_focus_arrays_follow_the_existing_website_contract() -> None:
    """Check that Light preserves nulls and keeps all measurements tied at each extreme.

    Retain the shortest focus distances and highest magnifications in their Full order.

    Raises:
        RepositoryError: A lens distribution cannot be read as JSON.
        KeyError: A required product, focus, or measurement field is missing.
        ValueError: The product counts differ or a measurement has an empty values list.
    """
    full_products = cast("list[dict[str, Any]]", _object(ROOT / FULL_PATH)["products"])
    light_products = cast("list[dict[str, Any]]", _object(ROOT / LIGHT_PATH)["products"])
    for full, light in zip(full_products, light_products, strict=True):
        if full["productType"] != "lens":
            continue
        full_focus = cast("dict[str, Any]", cast("dict[str, Any]", full["lens"])["focus"])
        light_focus = cast("dict[str, Any]", cast("dict[str, Any]", light["lens"])["focus"])

        distances = cast("list[dict[str, Any]] | None", full_focus["minimumFocusDistances"])
        expected_distances = (
            [
                entry
                for entry in distances
                if entry["distanceM"] == min(x["distanceM"] for x in distances)
            ]
            if distances
            else distances
        )
        assert light_focus["minimumFocusDistances"] == expected_distances

        magnifications = cast(
            "list[dict[str, Any]] | None", full_focus["reproductionMagnifications"]
        )
        expected_magnifications = (
            [
                entry
                for entry in magnifications
                if _magnification_upper_bound(entry)
                == max(_magnification_upper_bound(x) for x in magnifications)
            ]
            if magnifications
            else magnifications
        )
        assert light_focus["reproductionMagnifications"] == expected_magnifications
