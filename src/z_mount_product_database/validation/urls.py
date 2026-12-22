"""Check source URLs and the selection and order of official product pages."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlsplit

from z_mount_product_database.repository import JsonObject
from z_mount_product_database.validation.common import Diagnostic

TRACKING_QUERY_PARAMETERS = {
    "_ga",
    "_gl",
    "dclid",
    "fbclid",
    "gad_campaignid",
    "gad_source",
    "gbraid",
    "gclid",
    "msclkid",
    "srsltid",
    "wbraid",
    "yclid",
}

NIKON_PAGE_FAMILIES = ("global", "nikon-imaging-japan", "usa")
OTHER_PAGE_FAMILIES = ("home-country", "global", "japan", "usa")


def _url_diagnostics(url: str, path: str) -> list[Diagnostic]:
    """Check a source URL for fragments and tracking parameters.

    Args:
        url: URL recorded for the source or official page.
        path: File and field containing the URL.

    Returns:
        Diagnostics for a nonempty fragment or tracking parameters. Returns an empty
        list for a clean URL or a URL the parser cannot split. The schema checks syntax.
    """
    diagnostics: list[Diagnostic] = []
    try:
        parsed = urlsplit(url)
    except ValueError:
        return diagnostics
    if parsed.fragment:
        diagnostics.append(Diagnostic(path, "URLs must not contain fragments"))
    tracking = sorted(
        {
            name
            for name, _value in parse_qsl(parsed.query, keep_blank_values=True)
            if name.casefold().startswith("utm_") or name.casefold() in TRACKING_QUERY_PARAMETERS
        }
    )
    if tracking:
        diagnostics.append(
            Diagnostic(path, "URLs must not contain tracking parameters: " + ", ".join(tracking))
        )
    return diagnostics


def _official_url_diagnostics(record: JsonObject, display_path: str) -> list[Diagnostic]:
    """Check official page URLs and the manufacturer's required page family order.

    Args:
        record: Canonical product record containing the page list and manufacturer ID.
        display_path: Repository-relative path to the record.

    Returns:
        Diagnostics for URL issues, repeated or unsupported families, and pages out of
        order. Each page takes the position of its earliest valid family. Skip entries
        that are not objects and check the remaining pages. Return an empty list if
        no issues are found or officialProductPages is absent or is not a list.
    """
    pages = record.get("officialProductPages")
    if not isinstance(pages, list):
        return []
    diagnostics: list[Diagnostic] = []
    urls: set[str] = set()
    families: set[str] = set()
    family_positions: list[int] = []
    identity = record.get("identity")
    manufacturer = identity.get("manufacturerId") if isinstance(identity, dict) else None
    family_order = NIKON_PAGE_FAMILIES if manufacturer == "nikon" else OTHER_PAGE_FAMILIES
    for index, page in enumerate(pages):
        if not isinstance(page, dict):
            continue
        url = page.get("url")
        if isinstance(url, str):
            url_path = f"{display_path}/officialProductPages/{index}/url"
            if url in urls:
                diagnostics.append(
                    Diagnostic(url_path, "official product page URLs must be unique")
                )
            urls.add(url)
            diagnostics.extend(_url_diagnostics(url, url_path))
        page_families = page.get("pageFamilies")
        if not isinstance(page_families, list):
            continue
        positions: list[int] = []
        for family in page_families:
            if not isinstance(family, str):
                continue
            if family in families:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/officialProductPages/{index}/pageFamilies",
                        f"page family {family!r} must be represented once",
                    )
                )
            families.add(family)
            if family not in family_order:
                diagnostics.append(
                    Diagnostic(
                        f"{display_path}/officialProductPages/{index}/pageFamilies",
                        f"page family {family!r} is not valid for {manufacturer!r}",
                    )
                )
            else:
                positions.append(family_order.index(family))
        if positions:
            family_positions.append(min(positions))
    if family_positions != sorted(family_positions):
        diagnostics.append(
            Diagnostic(
                f"{display_path}/officialProductPages",
                "official product pages are not in the required family order",
            )
        )
    return diagnostics
