"""Check which registry entries are used by records and research results."""

from __future__ import annotations

from pathlib import Path

from z_mount_product_database.validation import Diagnostic
from z_mount_product_database.validation.registries import _registry_usage_diagnostics


def test_source_registries_reject_entries_unused_by_records_or_research() -> None:
    """Report only IDs unused by records, alternate names, adapter mounts, and research."""
    research_results = {
        Path("research/results/lenses/research-brand/candidate.json"): {
            "subject": {
                "manufacturerId": "research-manufacturer",
                "brandId": "research-brand",
            }
        }
    }
    lens_records = {
        "example": (
            Path("data/records/lenses/record-brand/example.json"),
            {
                "identity": {
                    "manufacturerId": "record-manufacturer",
                    "brandId": "record-brand",
                    "alternateNames": [{"brandId": "alternate-brand"}],
                },
                "mount": {
                    "systemId": "nikon-z",
                    "adapter": {"nativeMountSystemId": "t-mount"},
                },
            },
        )
    }
    adapter_records = {
        "adapter": (
            Path("data/records/adapters/record-brand/adapter.json"),
            {
                "mountConfigurations": [
                    {
                        "lensSideMountSystemId": "leica-m",
                        "cameraSideMountSystemId": "nikon-z",
                    }
                ]
            },
        )
    }

    assert _registry_usage_diagnostics(
        research_results,
        lens_records,
        adapter_records,
        {
            "record-manufacturer": "Record Manufacturer",
            "research-manufacturer": "Research Manufacturer",
            "unused-manufacturer": "Unused Manufacturer",
        },
        {
            "record-brand": "Record Brand",
            "alternate-brand": "Alternate Brand",
            "research-brand": "Research Brand",
            "unused-brand": "Unused Brand",
        },
        {
            "nikon-z": "Nikon Z",
            "t-mount": "T-mount",
            "leica-m": "Leica M",
            "unused-mount": "Unused Mount",
        },
    ) == [
        Diagnostic(
            "data/product-manufacturer-brand-registry.json/manufacturers",
            "unused manufacturer ID 'unused-manufacturer'",
        ),
        Diagnostic(
            "data/product-manufacturer-brand-registry.json/brands",
            "unused brand ID 'unused-brand'",
        ),
        Diagnostic(
            "data/mount-system-registry.json/mountSystems",
            "unused mount-system ID 'unused-mount'",
        ),
    ]
