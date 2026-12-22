"""Checks for the local canonical-record review tool."""

from __future__ import annotations

import subprocess
from collections import Counter
from importlib.resources import files
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock, patch

from tests.helpers import ROOT, _object
from z_mount_product_database.repository import (
    JsonObject,
    adapter_record_paths,
    load_json,
    record_paths,
)
from z_mount_product_database.review import build_catalog, main, open_in_vscode
from z_mount_product_database.validation import Diagnostic

AURORA_ID = "sirui-aurora-85mm-f1-4-full-frame-autofocus-lens"


def test_review_catalog_contains_every_research_result_and_optional_record() -> None:
    """Match every catalog entry to its research result and any included record.

    The integration test runs the validator. This test supplies a successful result
    and checks the catalog against the actual product and research files.

    Raises:
        RepositoryError: A source file cannot be read or decoded as JSON.
        ReviewError: A result or record has an unexpected structure.
        KeyError: A required catalog, registry, or source field is missing.
        AssertionError: A source is not an object or the catalog differs from its inputs.
        IndexError: An example lacks an expected source.
    """
    with patch("z_mount_product_database.review.validate_repository", return_value=[]) as validate:
        catalog = build_catalog(ROOT)
    validate.assert_called_once_with(ROOT)
    products = cast("list[JsonObject]", catalog["products"])
    assert catalog["validation"] == []
    by_key = {(item["dataset"], item["id"]): item for item in products}
    assert len(by_key) == len(products)

    expected_keys: set[tuple[str, str]] = set()
    for dataset, record_count in (
        ("lenses", len(record_paths(ROOT))),
        ("adapters", len(adapter_record_paths(ROOT))),
    ):
        statuses: Counter[str] = Counter()
        for path in sorted((ROOT / "research/results" / dataset).glob("*/*.json")):
            research = _object(path)
            key = (dataset, research["id"])
            expected_keys.add(key)
            entry = by_key[key]
            assert entry["researchPath"] == path.relative_to(ROOT).as_posix()
            assert entry["research"] == research
            decision = research["decision"]
            assert entry["status"] == decision["status"]
            statuses[entry["status"]] += 1
            if decision["status"] == "included":
                record_path = (
                    Path("data/records")
                    / dataset
                    / path.parent.name
                    / f"{decision['recordId']}.json"
                )
                assert entry["recordPath"] == record_path.as_posix()
                assert entry["record"] == _object(ROOT / record_path)
            else:
                assert entry["recordPath"] is None
                assert entry["record"] is None
        assert statuses["included"] == record_count
        assert statuses["needs-review"] > 0
        assert statuses["excluded"] > 0
    assert set(by_key) == expected_keys

    product = by_key["lenses", AURORA_ID]
    assert product["status"] == "included"
    sources = cast("list[JsonObject]", product["sources"])
    assert [source["url"] for source in sources] == [
        "https://store.sirui.com/products/sirui-aurora-series-85mm-full-frame-autofocus-lens",
        "https://store.sirui.com/collections/z-mount-nikon-1",
        "https://store.sirui.com/pages/lens-firmware-download",
        "https://sirui-jp.com/products/aurora-85-f1-4",
        "https://cdn.shopify.com/s/files/1/0449/9344/6037/files/"
        "2_ec7bdd70-c852-44f0-98d4-35964db2b3a6.jpg?v=1762397179",
    ]
    assert sources[0]["kind"] == "officialProductPage"
    assert sources[0]["description"] == (
        "manufacturer-or-brand · product-page · fields: productType, identity, lifecycle, "
        "officialProductPages, mount, mount.electronicContacts, physical, "
        "physical.filterInterfaces, physical.tripodSupport, controls, accessories, "
        "lens.focalLength, lens.aperture, lens.anglesOfView, lens.coverage, "
        "lens.opticalConstruction, lens.focus, lens.stabilization, lens.specialElements, "
        "physical.officialEnvironmentalProtectionClaims, lens.coatings · decision: availability"
    )
    assert sources[1]["kind"] == "researchSource"

    excluded = by_key["lenses", "7artisans-50mm-f1-4-tilt-shift"]
    assert excluded["status"] == "excluded"
    decision = cast("JsonObject", cast("JsonObject", excluded["research"])["decision"])
    assert decision["status"] == "excluded"
    assert isinstance(decision["reason"], str)
    assert len(cast("list[JsonObject]", excluded["sources"])) == 1

    needs_review = by_key["lenses", "caye-135mm-f2-5-iii"]
    assert needs_review["status"] == "needs-review"
    needs_review_sources = cast("list[JsonObject]", needs_review["sources"])
    assert [source["url"] for source in needs_review_sources] == [
        "https://www.photogear4fun.com/all-alternative-lenses-with-nikon-z-mount.html"
    ]
    assert needs_review_sources[0]["kind"] == "researchSource"

    adapter = by_key["adapters", "mount-adapter-ftz"]
    assert adapter["status"] == "included"
    assert adapter["recordPath"] == "data/records/adapters/nikon/mount-adapter-ftz.json"
    assert adapter["researchPath"] == "research/results/adapters/nikon/mount-adapter-ftz.json"
    adapter_sources = cast("list[JsonObject]", adapter["sources"])
    assert adapter_sources[0]["description"] == (
        "manufacturer-or-brand · product-page · fields: identity, identity.alternateNames, "
        "officialProductPages, mountConfigurations, electronics, electronicServices, "
        "mechanisms, physical.dimensionMeasurements, physical.weightMeasurements, "
        "physical.officialEnvironmentalProtectionClaims"
    )


def test_review_catalog_includes_validation_errors(tmp_path: Path) -> None:
    """Show the file path and reason for each validation error even with an empty catalog.

    Args:
        tmp_path: Empty repository directory supplied by pytest.

    Raises:
        OSError: Setup failed and may have left an incomplete registry under tmp_path.
        RepositoryError: The registry could not be read as JSON.
        ReviewError: The registry did not contain a JSON object.
    """
    registry = tmp_path / "data/product-manufacturer-brand-registry.json"
    registry.parent.mkdir()
    registry.write_text('{"manufacturers": [], "brands": []}', encoding="utf-8")
    errors = [Diagnostic("PRODUCTS.md", "generated file is missing")]
    with patch("z_mount_product_database.review.validate_repository", return_value=errors):
        catalog = build_catalog(tmp_path)
    assert catalog["validation"] == ["PRODUCTS.md: generated file is missing"]


def test_review_html_has_the_primary_controls() -> None:
    """Check the packaged review page for controls, empty-value handling, and load order.

    Raises:
        OSError: The bundled HTML file cannot be read.
        UnicodeDecodeError: The file is not valid UTF-8.
        IndexError: The empty-value helper is missing.
        ValueError: The catalog assignment or the loaded notification is missing.
    """
    html = files("z_mount_product_database").joinpath("review.html").read_text(encoding="utf-8")
    for expected in (
        "Z Product Compare",
        '<html lang="en" data-theme="system">',
        'data-theme="system"',
        'id="datasetSelect"',
        'id="themeSelect"',
        'id="languageSelect"',
        'id="scopeSelect"',
        'id="decisionStatus"',
        'id="decisionSummary"',
        'id="reviewedOn"',
        'id="previousSource"',
        'id="sourcePosition"',
        'id="sourceUrl"',
        'id="copyProductName"',
        'id="openVSCode"',
        'id="dataKindSelect"',
        'id="toggleEmpty"',
        'id="recordTable"',
        'id="jsonView"',
        'type: "zproduct:navigate"',
        'localStorage.setItem("zproduct-review-theme"',
        'language: localStorage.getItem("zproduct-review-language") || "en"',
        "kind: state.dataKind",
        "dataset: state.product.dataset",
        'dataset: ["lenses", "adapters"].includes(savedDataset) ? savedDataset : "lenses"',
        'scope: "included"',
        "light-dark(",
        "--canvas: light-dark(#ffffff, #202124)",
    ):
        assert expected in html
    assert 'id="productSearch"' not in html
    assert 'id="sourceFrame"' not in html
    assert 'class="divider"' not in html
    assert "<iframe" not in html

    empty_value_function = html.split("const isEmptyValue", 1)[1].split("const flatten", 1)[0]
    assert "value === false" not in empty_value_function
    assert html.index('type: "zproduct:loaded"') > html.index(
        "state.catalog = await response.json()"
    )


def test_browser_extension_uses_the_native_side_panel_without_extra_permissions() -> None:
    """Check that the extension requests only sidePanel and includes its navigation code.

    Raises:
        RepositoryError: The manifest cannot be read as JSON.
        KeyError: A required manifest field is absent.
        OSError: A side panel resource cannot be read.
        UnicodeDecodeError: A resource is not valid UTF-8.
    """
    extension = ROOT / "tools/z-product-compare-extension"
    manifest = cast("JsonObject", load_json(extension / "manifest.json"))
    assert manifest["manifest_version"] == 3
    assert manifest["name"] == "Z Product Compare"
    assert manifest["version"] == "1.0.0"
    assert manifest["permissions"] == ["sidePanel"]
    assert manifest["side_panel"] == {"default_path": "sidepanel.html"}

    for name in ("service-worker.js", "sidepanel.css", "sidepanel.html", "sidepanel.js"):
        assert (extension / name).is_file()

    sidepanel = (extension / "sidepanel.html").read_text(encoding="utf-8")
    script = (extension / "sidepanel.js").read_text(encoding="utf-8")
    assert "uv run --locked zproduct-review" in sidepanel
    assert "Z Product Compare" in sidepanel
    assert "--no-open" not in sidepanel
    assert '<html lang="en">' in sidepanel
    assert "local server" in sidepanel
    assert '<meta name="color-scheme" content="light dark">' in sidepanel
    assert "background: light-dark(#ffffff, #202124)" in (extension / "sidepanel.css").read_text(
        encoding="utf-8"
    )
    assert 'allow="clipboard-write"' in sidepanel
    assert "chrome.tabs.update" in script
    assert "event.origin !== REVIEW_ORIGIN" in script
    assert "ローカルサーバーに接続できませんでした" in script
    assert 'new Error("unsupportedUrl")' in script
    assert 'new Error("activeTabNotFound")' in script


def test_review_opens_the_standalone_ui_only_when_requested() -> None:
    """Check that the review command launches a browser only with --open.

    The server and browser are mocked so the test opens no port or browser window.
    """
    server = MagicMock(server_port=8765)
    patches = (
        patch("z_mount_product_database.review.find_repository_root", return_value=ROOT),
        patch("z_mount_product_database.review.build_catalog", return_value={"products": []}),
        patch("z_mount_product_database.review.ReviewHTTPServer", return_value=server),
        patch("z_mount_product_database.review.webbrowser.open"),
    )

    with (
        patches[0],
        patches[1],
        patches[2],
        patches[3] as open_browser,
        patch("sys.argv", ["zproduct-review"]),
    ):
        main()
    open_browser.assert_not_called()

    server.reset_mock()
    with (
        patches[0],
        patches[1],
        patches[2],
        patches[3] as open_browser,
        patch("sys.argv", ["zproduct-review", "--open"]),
    ):
        main()
    open_browser.assert_called_once_with("http://127.0.0.1:8765/")


def test_open_in_vscode_reuses_the_active_window_and_targets_a_line() -> None:
    """Check that the VS Code command targets the requested line in the active window.

    The subprocess is mocked so the test leaves the editor unchanged.
    """
    record = (
        ROOT / "data/records/lenses/sirui/sirui-aurora-85mm-f1-4-full-frame-autofocus-lens.json"
    )
    completed = subprocess.CompletedProcess[Any]([], 0)
    with (
        patch("z_mount_product_database.review.shutil.which", return_value="/usr/local/bin/code"),
        patch("z_mount_product_database.review.subprocess.run", return_value=completed) as run,
    ):
        open_in_vscode(ROOT, record, 8)

    assert run.call_args.args[0] == [
        "/usr/local/bin/code",
        "--reuse-window",
        "--goto",
        f"{record}:8:1",
    ]
    assert run.call_args.kwargs["cwd"] == ROOT
