"""Check bilingual documentation, license notices, and published data examples."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tests.helpers import ROOT, _object
from z_mount_product_database.generation import ADAPTER_FULL_PATH, FULL_PATH, LIGHT_PATH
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
