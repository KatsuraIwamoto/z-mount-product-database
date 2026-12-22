"""Serve Z Product Compare and open catalog files in VS Code on request."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

from z_mount_product_database.repository import (
    JsonObject,
    RepositoryError,
    find_repository_root,
    load_json,
)
from z_mount_product_database.validation import validate_repository

HOST = "127.0.0.1"
DEFAULT_PORT = 8765


class ReviewError(Exception):
    """Raised when the local review tool cannot start or complete an action."""


def _object(path: Path) -> JsonObject:
    """Read a JSON object for the review catalog.

    Args:
        path: Path to a registry, research result, or canonical record.

    Returns:
        The decoded top-level object.

    Raises:
        RepositoryError: The file cannot be read or decoded as JSON.
        ReviewError: The decoded value is not an object.
    """
    value = load_json(path)
    if not isinstance(value, dict):
        raise ReviewError(f"{path}: expected a JSON object")
    return cast("JsonObject", value)


def _source_description(source: JsonObject) -> str:
    """Summarize a source's role, type, checked fields, decision checks, and note.

    Args:
        source: One source entry from a research result.

    Returns:
        The available details separated by middle dots, or an empty string if none apply.
    """
    parts = [
        value
        for key in ("publisherRelationship", "sourceType")
        if isinstance(value := source.get(key), str)
    ]
    checked = source.get("checked")
    if isinstance(checked, list):
        parts.append("fields: " + ", ".join(str(value) for value in checked))
    decision_checks = source.get("decisionChecks")
    if isinstance(decision_checks, list):
        parts.append("decision: " + ", ".join(str(value) for value in decision_checks))
    note = source.get("note")
    if isinstance(note, str):
        parts.append(note)
    return " · ".join(parts)


def _sources(record: JsonObject, research: JsonObject) -> list[JsonObject]:
    """List official pages first and attach research details by exact URL.

    Args:
        record: Canonical record, or an empty object for a candidate without one.
        research: The product's research result.

    Returns:
        Official pages in record order followed by additional research URLs in first-seen
        order. A repeated research URL updates the description. Entries without string
        URLs are skipped. The list is empty if neither input supplies a URL.
    """
    sources: list[JsonObject] = []
    by_url: dict[str, JsonObject] = {}

    pages = record.get("officialProductPages")
    if isinstance(pages, list):
        for page in pages:
            if not isinstance(page, dict) or not isinstance(page.get("url"), str):
                continue
            url = cast("str", page["url"])
            source: JsonObject = {
                "url": url,
                "kind": "officialProductPage",
                "description": "",
                "pageFamilies": page.get("pageFamilies"),
                "region": page.get("region"),
                "language": page.get("language"),
            }
            sources.append(source)
            by_url[url] = source

    research_sources = research.get("sources")
    if isinstance(research_sources, list):
        for item in research_sources:
            if not isinstance(item, dict) or not isinstance(item.get("url"), str):
                continue
            url = cast("str", item["url"])
            description = _source_description(item)
            existing = by_url.get(url)
            if existing is not None:
                existing["description"] = description
                continue
            source = {
                "url": url,
                "kind": "researchSource",
                "description": description,
                "pageFamilies": None,
                "region": None,
                "language": None,
            }
            sources.append(source)
            by_url[url] = source

    return sources


def build_catalog(root: Path) -> JsonObject:
    """Load a snapshot of research results, paired records, sources, and validation messages.

    Args:
        root: Repository containing both datasets, their registries, and generated files.

    Returns:
        Products in display order and a list of validation messages. A product has
        a canonical record and record path only for an included decision. Validation
        diagnostics remain visible even when no products are listed.

    Raises:
        RepositoryError: A repository input cannot be read or decoded.
        ReviewError: A catalog file is not an object, required research fields are
            malformed, or an included result lacks a string record ID.
        KeyError: A required registry field is missing.
        TypeError: A registry entry or a product field has an incompatible structure.
        AttributeError: A null property schema interrupts validation before the
            catalog and its diagnostics can be returned.
        OSError: Validation cannot compare dataset directories or read an artifact.
        GenerationError: Validation cannot compute an expected distribution hash.
        Unresolvable: A required schema reference cannot be resolved.
        UnknownType: A schema uses an unsupported type name.
        ValueError: A schema URI cannot be parsed or a record path lies outside root.
    """
    registry = _object(root / "data/product-manufacturer-brand-registry.json")
    manufacturer_names = {
        cast("str", entry["id"]): cast("str", entry["name"])
        for entry in cast("list[JsonObject]", registry["manufacturers"])
    }
    brand_names = {
        cast("str", entry["id"]): cast("str", entry["name"])
        for entry in cast("list[JsonObject]", registry["brands"])
    }
    products: list[JsonObject] = []
    for dataset in ("lenses", "adapters"):
        research_root = root / "research" / "results" / dataset
        for research_path in sorted(research_root.glob("*/*.json")):
            research = _object(research_path)
            subject = research.get("subject")
            decision = research.get("decision")
            if not isinstance(subject, dict) or not isinstance(decision, dict):
                raise ReviewError(f"{research_path}: subject and decision must be objects")

            product_id = research.get("id")
            brand_id = subject.get("brandId")
            manufacturer_id = subject.get("manufacturerId")
            product_name = subject.get("name")
            status = decision.get("status")
            reviewed_on = research.get("reviewedOn")
            if not all(
                value is None or isinstance(value, str) for value in (brand_id, manufacturer_id)
            ):
                raise ReviewError(
                    f"{research_path}: subject brandId/manufacturerId must be strings or null"
                )
            if not all(
                isinstance(value, str) for value in (product_id, product_name, status, reviewed_on)
            ):
                raise ReviewError(
                    f"{research_path}: id, subject name, decision status, and reviewedOn "
                    "must be strings"
                )
            brand = (
                brand_names.get(brand_id)
                if isinstance(brand_id, str)
                else manufacturer_names.get(manufacturer_id)
                if isinstance(manufacturer_id, str)
                else None
            ) or "—"

            record: JsonObject | None = None
            record_path: Path | None = None
            if status == "included":
                record_id = decision.get("recordId")
                if not isinstance(record_id, str):
                    raise ReviewError(f"{research_path}: included result requires recordId")
                record_path = (
                    root
                    / "data"
                    / "records"
                    / dataset
                    / research_path.parent.name
                    / f"{record_id}.json"
                )
                record = _object(record_path)

            products.append(
                {
                    "dataset": dataset,
                    "id": product_id,
                    "brand": brand,
                    "productName": product_name,
                    "status": status,
                    "reviewedOn": reviewed_on,
                    "recordPath": (
                        record_path.relative_to(root).as_posix()
                        if record_path is not None
                        else None
                    ),
                    "researchPath": research_path.relative_to(root).as_posix(),
                    "record": record,
                    "research": research,
                    "sources": _sources(record or {}, research),
                }
            )

    products.sort(
        # Show lenses first, then order each dataset by brand and product name ignoring case.
        key=lambda item: (
            0 if item["dataset"] == "lenses" else 1,
            str(item["brand"]).casefold(),
            str(item["productName"]).casefold(),
        )
    )
    diagnostics = [str(diagnostic) for diagnostic in validate_repository(root)]
    return {
        "products": products,
        "validation": diagnostics,
    }


def _code_executable() -> str:
    """Locate the VS Code command for opening a review file.

    Returns:
        The code command found on PATH, or the bundled command in the standard
        macOS installation if PATH has no match.

    Raises:
        ReviewError: Neither location provides a command.
    """
    command = shutil.which("code")
    if command is not None:
        return command
    if sys.platform == "darwin":
        app_command = Path("/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code")
        if app_command.is_file():
            return str(app_command)
    raise ReviewError(
        "VS Code command was not found. Run \"Shell Command: Install 'code' command in PATH\" "
        "from the VS Code Command Palette."
    )


def open_in_vscode(root: Path, json_path: Path, line: int = 1) -> None:
    """Ask VS Code to reuse its last active window and move to the requested line.

    Args:
        root: Working directory of the VS Code command.
        json_path: Path to the record or research result selected from the catalog.
        line: One-based line number. Defaults to 1 and is clamped to at least 1.

    Raises:
        ReviewError: The command was not found, could not start, timed out after
            ten seconds, or exited unsuccessfully. The editor may already be open.
    """
    target = f"{json_path}:{max(1, line)}:1"
    try:
        result = subprocess.run(
            [_code_executable(), "--reuse-window", "--goto", target],
            cwd=root,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReviewError(f"could not open VS Code: {error}") from error
    if result.returncode != 0:
        raise ReviewError(f"VS Code command exited with status {result.returncode}")


class ReviewHTTPServer(ThreadingHTTPServer):
    """Serve a fixed catalog and resolve editor requests against its file paths."""

    def __init__(self, root: Path, port: int, catalog: JsonObject) -> None:
        """Bind the loopback server and prepare the responses shared by all requests.

        The socket is already bound when the server loads the HTML and indexes the catalog.

        Args:
            root: Repository root for resolving paths from the catalog.
            port: TCP port to bind. Use 0 to let the OS choose an available port.
            catalog: Snapshot returned by build_catalog, including its products list.

        Raises:
            OSError: The socket cannot bind or the packaged HTML cannot be read.
            OverflowError: The port is outside the range accepted by the socket.
            TypeError: Catalog data cannot be serialized or used to build the path index.
            ValueError: Catalog data cannot be encoded as UTF-8 JSON.
            KeyError: A product lookup key or research path is missing.
        """
        super().__init__((HOST, port), ReviewRequestHandler)
        self.root = root
        self.html = files("z_mount_product_database").joinpath("review.html").read_bytes()
        self.catalog = json.dumps(catalog, ensure_ascii=False, separators=(",", ":")).encode()
        self.review_files: dict[tuple[str, str, str], Path] = {}
        for product in cast("list[JsonObject]", catalog["products"]):
            dataset = cast("str", product["dataset"])
            product_id = cast("str", product["id"])
            self.review_files[(dataset, product_id, "research")] = root / cast(
                "str", product["researchPath"]
            )
            record_path = product.get("recordPath")
            if isinstance(record_path, str):
                self.review_files[(dataset, product_id, "record")] = root / record_path


class ReviewRequestHandler(BaseHTTPRequestHandler):
    """Serve the review UI and its two local API endpoints."""

    server: ReviewHTTPServer

    def _send(self, content: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        """Send a response with a byte count, caching restrictions, and the review page policy.

        Args:
            content: Encoded response body.
            content_type: Content-Type header, including the charset for text.
            status: HTTP response status. Defaults to 200 OK.

        Raises:
            OSError: The connection failed. Headers or part of the body may have been sent.
        """
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self' https: data:; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; frame-src 'none'; connect-src 'self'",
        )
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, value: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        """Encode a response as UTF-8 JSON before sending its headers.

        Args:
            value: JSON-serializable response value.
            status: HTTP response status. Defaults to 200 OK.

        Raises:
            TypeError: A value cannot be serialized.
            ValueError: The response cannot be encoded as UTF-8 JSON.
            OSError: The connection failed and the response may be incomplete.
        """
        content = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
        self._send(content, "application/json; charset=utf-8", status)

    def _same_origin(self) -> bool:
        """Check the optional Origin header before processing an editor request.

        Returns:
            True if Origin is absent or uses HTTP with 127.0.0.1 or localhost and the
            server's explicit port. Returns False for other well-formed origins.

        Raises:
            ValueError: The origin URL or its port cannot be parsed.
        """
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        parsed = urlsplit(origin)
        return (
            parsed.scheme == "http"
            and parsed.hostname in {HOST, "localhost"}
            and (parsed.port == self.server.server_port)
        )

    def do_GET(self) -> None:  # noqa: N802
        """Serve the review page or catalog from memory and return 404 for unknown paths.

        Raises:
            ValueError: The request URL cannot be parsed.
            OSError: The connection failed and the response may be incomplete.
        """
        path = urlsplit(self.path).path
        if path in {"/", "/index.html"}:
            self._send(self.server.html, "text/html; charset=utf-8")
            return
        if path == "/api/catalog":
            self._send(self.server.catalog, "application/json; charset=utf-8")
            return
        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        """Open a catalog file selected by dataset, product ID, and data kind.

        Reject unknown routes with 404 and disallowed origins with 403. Invalid requests
        receive 400. A failed editor command receives 503. Success means the command
        exited successfully, without checking which document the editor displays.

        Raises:
            ValueError: The request URL or origin could not be parsed before body validation.
            OSError: Reading or responding failed. The editor may already have opened the file.
        """
        if urlsplit(self.path).path != "/api/open-vscode":
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        if not self._same_origin():
            self._send_json({"error": "forbidden origin"}, HTTPStatus.FORBIDDEN)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("invalid request size")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get("id"), str):
                raise ValueError("id is required")
            dataset = payload.get("dataset")
            if not isinstance(dataset, str) or dataset not in {"lenses", "adapters"}:
                raise ValueError("dataset must be lenses or adapters")
            kind = payload.get("kind")
            if not isinstance(kind, str) or kind not in {"record", "research"}:
                raise ValueError("kind must be record or research")
            # Accept only catalog keys so a client cannot supply an arbitrary file path.
            json_path = self.server.review_files.get((dataset, payload["id"], kind))
            if json_path is None:
                raise ValueError("unknown review file")
            line_value = payload.get("line", 1)
            if not isinstance(line_value, int) or isinstance(line_value, bool):
                raise ValueError("line must be an integer")
            if not 1 <= line_value <= 1_000_000:
                raise ValueError("line is out of range")
            open_in_vscode(self.server.root, json_path, line_value)
        except (json.JSONDecodeError, ValueError) as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        except ReviewError as error:
            self._send_json({"error": str(error)}, HTTPStatus.SERVICE_UNAVAILABLE)
            return
        self._send_json({"ok": True})

    def log_message(self, format: str, *args: object) -> None:
        """Suppress the default HTTP request log in the local review terminal.

        Args:
            format: Unused log format supplied by the HTTP handler.
            *args: Unused values for the format string.
        """
        return


def main() -> None:
    """Start Z Product Compare on loopback and open a browser only with --open.

    Print the bound URL, serve the startup snapshot until interrupted, and close
    the server when the request loop ends.

    Raises:
        SystemExit: Argument parsing stopped or a startup error was reported on stderr.
        OverflowError: The requested port is outside the socket's range.
        KeyError: A required registry or catalog field is missing.
        TypeError: A record or registry entry has an incompatible structure.
        AttributeError: A null property schema interrupts catalog validation
            before the server starts.
        ValueError: A schema URI, file path, or catalog value is invalid.
        GenerationError: Validation could not compute a distribution hash.
        Unresolvable: A required schema reference cannot be resolved.
        UnknownType: A schema uses an unsupported type name.
        OSError: The running server could not process a socket operation or close.
    """
    parser = argparse.ArgumentParser(
        description="Review investigated products against evidence sources"
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--open", action="store_true", help="open the standalone browser UI")
    args = parser.parse_args()

    try:
        root = find_repository_root()
        catalog = build_catalog(root)
        server = ReviewHTTPServer(root, args.port, catalog)
    except (OSError, RepositoryError, ReviewError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from None

    url = f"http://{HOST}:{server.server_port}/"
    print(f"Z Product Compare: {url}")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
