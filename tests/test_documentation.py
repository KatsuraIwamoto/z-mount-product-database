"""Check bilingual documentation, license notices, and published data examples."""

from __future__ import annotations

import json
import re
import shutil
from io import BytesIO
from pathlib import Path
from textwrap import dedent
from typing import Any
from unittest.mock import patch

import pytest
from jsonschema import ValidationError

from tests.helpers import ROOT, _object
from z_mount_product_database.generation import (
    ADAPTER_FULL_PATH,
    FULL_PATH,
    LIGHT_PATH,
    _content_hash,
)
from z_mount_product_database.validation.schemas import PUBLIC_SCHEMA_PATHS


def _json_object_code_blocks(document: str) -> list[dict[str, Any]]:
    """Extract complete JSON object examples from Markdown.

    Args:
        document: Markdown text with fenced JSON examples.

    Returns:
        Decoded objects in document order, or an empty list if none qualify.
        Incomplete examples and non-object values are skipped.
    """
    blocks: list[dict[str, Any]] = []
    for section in document.split("```json")[1:]:
        payload = section.split("```", 1)[0].strip()
        try:
            value = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            blocks.append(value)
    return blocks


def _schema_property_names(value: Any) -> set[str]:
    """Collect property names from a schema and its nested definitions.

    Args:
        value: Decoded schema or a nested value within it.

    Returns:
        The distinct names declared under properties, or an empty set if none occur.
    """
    if isinstance(value, dict):
        properties = value.get("properties")
        own = set(properties) if isinstance(properties, dict) else set()
        return own | {name for child in value.values() for name in _schema_property_names(child)}
    if isinstance(value, list):
        return {name for child in value for name in _schema_property_names(child)}
    return set()


def test_license_notices_exclude_third_party_rights_and_affiliation() -> None:
    """Check that the licensing notices explain third-party rights and non-affiliation.

    Raises:
        OSError: The licensing guide or a README cannot be read.
        UnicodeDecodeError: A notice cannot be decoded as text.
    """
    licensing = (ROOT / "LICENSING.md").read_text()

    assert "> [!IMPORTANT]" in licensing
    assert "Patent and trademark rights are not licensed under CC BY 4.0." in licensing
    assert "does not claim copyright in factual product specifications" in licensing
    assert "is not affiliated with, authorized by, sponsored by, or endorsed by" in licensing
    assert "特許権と商標権は許諾されません" in licensing
    assert "提携関係になく、公認、後援、推奨を受けたものでもありません" in licensing

    for path in (ROOT / "README.md", ROOT / "README.ja.md"):
        readme = path.read_text()
        assert "> [!IMPORTANT]" in readme
        assert "LICENSING.md" in readme


def test_documentation_has_matching_japanese_and_english_pages() -> None:
    """Require matching page paths and a reference page for each public schema in both editions."""
    japanese = {
        path.relative_to(ROOT / "docs" / "ja") for path in (ROOT / "docs" / "ja").rglob("*.md")
    }
    english = {
        path.relative_to(ROOT / "docs" / "en") for path in (ROOT / "docs" / "en").rglob("*.md")
    }
    assert japanese == english
    assert {
        Path("reference/schemas") / name.replace(".schema.json", ".md")
        for name in PUBLIC_SCHEMA_PATHS
    } <= japanese


def test_japanese_entry_documents_link_to_japanese_site() -> None:
    """Check that site links in both Japanese entry documents point to the Japanese edition.

    Raises:
        OSError: The Japanese README or contribution guide cannot be read.
        UnicodeDecodeError: An entry document cannot be decoded as text.
    """
    site_root = "https://katsuraiwamoto.github.io/z-mount-product-database/"
    japanese_site_root = f"{site_root}ja/"

    for path in (ROOT / "README.ja.md", ROOT / "CONTRIBUTING.ja.md"):
        document = path.read_text()
        assert site_root in document
        assert document.count(site_root) == document.count(japanese_site_root)


def test_distribution_metadata_examples_are_current() -> None:
    """Compare the metadata examples in both languages with the three committed distributions.

    Raises:
        RepositoryError: A distribution cannot be read as JSON.
        OSError: A documentation page cannot be read.
        UnicodeDecodeError: A documentation page cannot be decoded as text.
        KeyError: A distribution or data model example lacks a required metadata field.
    """
    distributions = {
        ("products", "full"): _object(ROOT / FULL_PATH),
        ("products", "light"): _object(ROOT / LIGHT_PATH),
        ("adapters", "full"): _object(ROOT / ADAPTER_FULL_PATH),
    }
    metadata_fields = (
        "$schema",
        "datasetName",
        "datasetVariant",
        "schemaVersion",
        "dataVersion",
        "creator",
        "license",
        "licenseUrl",
        "repositoryUrl",
        "recordCount",
        "contentHash",
    )
    expected_metadata = {
        key: {field: distribution[field] for field in metadata_fields}
        for key, distribution in distributions.items()
    }
    expected_model_metadata = {
        key: {
            field: distribution[field] for field in ("dataVersion", "datasetVariant", "recordCount")
        }
        for key, distribution in distributions.items()
        if key != ("products", "light")
    }

    for language in ("ja", "en"):
        use_data = _json_object_code_blocks((ROOT / "docs" / language / "use-data.md").read_text())
        documented_metadata = {
            (
                "adapters" if block["datasetName"] == "Z Mount Adapter Database" else "products",
                block["datasetVariant"],
            ): block
            for block in use_data
            if all(field in block for field in metadata_fields)
        }
        assert documented_metadata == expected_metadata

        data_model = _json_object_code_blocks(
            (ROOT / "docs" / language / "data-model.md").read_text()
        )
        documented_model_metadata = {
            (array_name, block["datasetVariant"]): {
                field: block[field] for field in ("dataVersion", "datasetVariant", "recordCount")
            }
            for block in data_model
            for array_name in ("products", "adapters")
            if array_name in block and "dataVersion" in block
        }
        assert documented_model_metadata == expected_model_metadata


@pytest.mark.parametrize("language", ["ja", "en"])
@pytest.mark.parametrize(
    "page",
    [
        "research.md",
        "reference/schemas/lenses/research-result.md",
        "reference/schemas/adapters/research-result.md",
    ],
)
def test_research_examples_match_cited_results(language: str, page: str) -> None:
    """Check decision tabs against their headings, datasets, cited results, and unique source URLs.

    Args:
        language: Documentation edition to check.
        page: Markdown path relative to that edition.

    Raises:
        OSError: The page cannot be read.
        UnicodeDecodeError: The page cannot be decoded as text.
        ValueError: A tab lacks a unique citation or a complete JSON example.
        RepositoryError: A cited result cannot be read as JSON.
        KeyError: A field is missing or a decision has no matching label.
        TypeError: An example has an unexpected JSON type.
        AssertionError: A cited result is not an object or an example violates the checks.
    """
    tabs = (ROOT / "docs" / language / page).read_text().split("\n=== ")[1:]
    assert len(tabs) == 3
    japanese_labels = {"included": "収録", "excluded": "除外", "needs-review": "要確認"}
    statuses = set()
    for tab in tabs:
        intro, block = tab.split("```json")
        (path,) = re.findall(r"`(research/results/(?:lenses|adapters)/[\w-]+/[\w-]+\.json)`", intro)
        # Only the general research guide draws its examples from both datasets.
        if page != "research.md":
            assert path.startswith(f"research/results/{Path(page).parent.name}/"), path
        result = _object(ROOT / path)
        subject = result["subject"]
        assert isinstance(subject, dict), path
        assert any(name in intro for name in [subject["name"], *subject.get("aliases", [])]), path

        payload, _ = block.split("```", 1)
        example = json.loads(payload)
        status = example["decision"]["status"]
        assert isinstance(status, str), path
        if language == "ja":
            title = f"{japanese_labels[status]}（{status}）"
        else:
            title = status.replace("-", " ").capitalize()
            if page == "research.md":
                title += f" (`{status}`)"
        assert intro.partition("\n")[0].strip() == f'"{title}"', path
        statuses.add(status)
        if status == "needs-review":
            assert "unresolved" in example, path
        if page == "research.md":
            assert {"$schema", "id", "subject", "reviewedOn", "sources"} <= example.keys(), path
        for field, value in example.items():
            # The guide omits aliases and selects individual sources from the full list.
            if field == "subject":
                assert isinstance(value, dict), path
                assert {"manufacturerId", "brandId", "name"} <= value.keys(), path
                assert value == {key: subject[key] for key in value}, path
            elif field == "sources":
                assert isinstance(value, list) and bool(value) == bool(result["sources"]), path
                assert len({source["url"] for source in value}) == len(value), path
                for source in value:
                    assert source in result["sources"], path
            else:
                assert value == result[field], (path, field)
    assert statuses == {"included", "excluded", "needs-review"}


@pytest.mark.parametrize("language", ["ja", "en"])
@pytest.mark.parametrize("path, array", [(FULL_PATH, "products"), (ADAPTER_FULL_PATH, "adapters")])
@pytest.mark.parametrize("distinct_ids", [False, True], ids=["published", "distinct-ids"])
def test_python_example_prints_first_product(
    language: str,
    path: Path,
    array: str,
    distinct_ids: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check that the reader resolves manufacturer and brand names from their respective IDs.

    Args:
        language: Documentation edition to exercise.
        path: Repository-relative path to the Full distribution.
        array: Root array containing the records in this distribution.
        distinct_ids: Use a single record with different manufacturer and brand IDs.
        tmp_path: Isolated directory for the downloaded file.
        monkeypatch: Restores the working directory after the test.
        capsys: Captures the JSON printed by the example.

    Raises:
        OSError: The guide or the temporary distribution could not be read or written.
        UnicodeDecodeError: The guide or the temporary distribution is not valid UTF-8.
        RepositoryError: The committed distribution could not be decoded.
        IndexError: A code block or the first record is missing.
        KeyError: A required field or reference is missing.
        ValueError: The example did not print valid JSON.
        SyntaxError: The published code does not compile.
    """
    guide = ROOT / "docs" / language / "use-data.md"
    section = guide.read_text().split("{#read-data}", 1)[1].split("\n## ", 1)[0]
    reader = dedent(section.split("```python\n", 1)[1].split("```", 1)[0])
    data = _object(ROOT / path)
    first = data[array][0]
    identity = first["identity"]
    references = data["referenceData"]
    if distinct_ids:
        # The published first record can have identical IDs and names, hiding swapped lookups.
        identity["manufacturerId"] = "example-maker"
        identity["brandId"] = "example-brand"
        references["manufacturers"] = {"example-maker": {"name": "Example Manufacturer"}}
        references["brands"] = {"example-brand": {"name": "Example Brand"}}
        data[array] = [first]
        data["recordCount"] = 1
        (tmp_path / path.name).write_text(json.dumps(data), encoding="utf-8")
    else:
        shutil.copyfile(ROOT / path, tmp_path / path.name)
    monkeypatch.chdir(tmp_path)
    exec(compile(reader.replace(FULL_PATH.name, path.name), f"{guide}#read-data", "exec"), {})
    output = json.loads(capsys.readouterr().out)

    expected = {
        "id": first["id"],
        "identity": {
            "manufacturerId": identity["manufacturerId"],
            "manufacturerName": references["manufacturers"][identity["manufacturerId"]]["name"],
            "brandId": identity["brandId"],
            "brandName": references["brands"][identity["brandId"]]["name"],
            "productName": identity["productName"],
        },
    }
    if path == FULL_PATH:
        expected["productType"] = first["productType"]
        if not distinct_ids:
            assert output == _json_object_code_blocks(section)[0]
    assert output == {
        "dataVersion": data["dataVersion"],
        "recordCount": len(data[array]),
        "firstProduct": expected,
    }


@pytest.mark.parametrize("language", ["ja", "en"])
@pytest.mark.parametrize("case", ["valid", "component-schema", "invalid-product"])
def test_update_example_replaces_only_valid_lens_full(
    language: str, case: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Download Lens Full from the selected release and replace the file only after validation.

    The example leaves the previous file intact if schema loading or validation fails.

    Args:
        language: Documentation edition to exercise.
        case: Valid download or the single schema violation to introduce.
        tmp_path: Isolated directory for local schemas and the current file.
        monkeypatch: Restores the working directory after the test.

    Raises:
        OSError: Reading the guide or accessing temporary files failed.
        UnicodeDecodeError: The guide or a local schema is not valid UTF-8.
        RepositoryError: A committed distribution or schema could not be decoded.
        IndexError: The validation example or first product is missing.
        KeyError: The fixture lacks a required field.
        GenerationError: The fixture cannot be hashed.
        SyntaxError: The published code does not compile.
        SchemaError: A local schema fails the Draft 2020-12 schema check.
        Unresolvable: A schema reference cannot be resolved from the local files.
        ValueError: The example rejects valid metadata or a matching hash.
        ValidationError: The example rejects a valid distribution.
    """
    guide = ROOT / "docs" / language / "use-data.md"
    section = guide.read_text().split("{#validate-data}", 1)[1].split("\n## ", 1)[0]
    example = section.split("```python\n", 1)[1].split("```", 1)[0]
    data = _object(ROOT / FULL_PATH)
    script = compile(
        example.replace("YYYY.MM.DD", data["dataVersion"]), f"{guide}#validate-data", "exec"
    )
    data["products"] = data["products"][:1]
    data["recordCount"] = 1
    if case == "component-schema":
        data["$schema"] = _object(ROOT / "schemas/lenses/product-components.schema.json")["$id"]
    elif case == "invalid-product":
        del data["products"][0]["id"]
    # Keep the count and hash valid so only schema validation can reject the modified record.
    data["contentHash"] = _content_hash(
        {"referenceData": data["referenceData"], "products": data["products"]}
    )
    raw = json.dumps(data).encode()
    shutil.copytree(ROOT / "schemas", tmp_path / "schemas")
    monkeypatch.chdir(tmp_path)
    current = tmp_path / "current" / FULL_PATH.name
    current.parent.mkdir()
    current.write_bytes(b"previous")
    with patch("urllib.request.urlopen", return_value=BytesIO(raw)) as download:
        if case == "valid":
            exec(script, {})
            assert current.read_bytes() == raw
        else:
            with pytest.raises(ValueError if case == "component-schema" else ValidationError):
                exec(script, {})
            assert current.read_bytes() == b"previous"
    download.assert_called_once_with(
        "https://github.com/KatsuraIwamoto/z-mount-product-database/"
        f"releases/download/{data['dataVersion']}/{FULL_PATH.name}",
        timeout=30,
    )


def test_schema_fields_are_documented_in_both_languages() -> None:
    """Require every public property name to appear in both schema reference pages.

    Raises:
        RepositoryError: A public schema cannot be read as JSON.
        OSError: A reference page cannot be read.
        UnicodeDecodeError: A reference page cannot be decoded as text.
    """
    for name in PUBLIC_SCHEMA_PATHS:
        schema = _object(ROOT / "schemas" / name)
        reference_name = name.replace(".schema.json", ".md")
        japanese = (ROOT / "docs" / "ja" / "reference" / "schemas" / reference_name).read_text()
        english = (ROOT / "docs" / "en" / "reference" / "schemas" / reference_name).read_text()
        for field in _schema_property_names(schema):
            assert field in japanese, f"{name}: {field} is missing from Japanese reference"
            assert field in english, f"{name}: {field} is missing from English reference"
