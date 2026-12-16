#!/usr/bin/env python3
"""Build a deterministic public handoff; never use a whole-workspace archive."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import tempfile
from urllib.parse import quote, unquote, urlsplit, urlunsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "SUBMISSION_MANIFEST.json"
ROOT_FILES = ("README.md", "AI_USE.md", "AGENTS.md", "lessons.md", ".gitignore", ".dockerignore",
              "pyproject.toml", "requirements.lock", "requirements-dev.lock", "package.json",
              "package-lock.json", "playwright.config.js", "tasks/todo.md")
INFRA_FILES = {".gitignore", "README.md", "deploy.py", "deploy.sh", "target.example.json"}
FUNCTION_FILES = {".funcignore", "README.md", "booking_worker.py", "function_app.py", "host.json", "requirements.txt"}
EXCLUDED_DIRS = {".git", ".cache", ".data", ".pytest_cache", ".venv", ".venv312", "__pycache__",
                 "node_modules", "dist", "build", "memory", "content_mds", "final-patricio",
                 ".terraform", "playwright-report", "test-results", ".superdesign"}
EXCLUDED_SUFFIXES = {".pdf", ".pem", ".key", ".pfx", ".p12", ".pyc", ".pyo", ".sqlite", ".sqlite3",
                     ".db", ".log", ".zip", ".tfstate"}
TEXT_SUFFIXES = {".md", ".py", ".js", ".json", ".txt", ".toml", ".lock", ".html", ".css", ".sh"}
MEDIA_SUFFIXES = {".png", ".webm"}
GENERATED_NAMES = {MANIFEST.lower(), "submission_package_check.json", "submission_bundle_check.json"}
LINK = re.compile(r"!?\[[^\]\n]*\]\((?P<inline><[^>]+>|[^\s)]+)(?:\s+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?\)"
                  r"|^\s*\[[^\]]+\]:\s*(?P<reference>\S+)", re.M)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})")
SENSITIVE = (
    re.compile(r"AccountKey=[A-Za-z0-9+/]{24,}={0,2}", re.I),
    re.compile(r"SharedAccessSignature=[^\s\"']{24,}", re.I),
    re.compile(r"[?&]sig=[A-Za-z0-9%/+]{24,}", re.I),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{16,}\.eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
)
PUBLIC_AGENTS = """# Submission project guidance

This standalone bundle contains the independently implemented fictional room-booking project.
Read [the report and setup](README.md), [public project decisions](docs/PROJECT_DECISIONS.md),
[the checklist](tasks/todo.md) and [AI use](AI_USE.md). Keep commands relative to this root.

Use fictional rooms; preserve shared-seat and whole-room booking rules. Do not use school
credentials or infer human review, cost, deployment or submission success from local tests.
Private workspace memory, reference code and course collections are deliberately excluded.
The public decisions and course-requirements documents preserve the necessary scope/policy
summaries. This generated guidance replaces workspace-only startup links in the export;
the original workspace instructions remain unchanged.
"""


class PackageError(RuntimeError):
    """Messages identify relative paths or fixed labels, never private contents."""


def markdown_links(text, document):
    # Nested labels (including linked images) need a full Markdown parser. Refuse
    # them rather than skipping an outer destination or its inner attachment.
    def mask(match):
        return re.sub(r"[^\n]", " ", match.group())
    prose = re.sub(r"^```[^\n]*\n.*?^```[^\n]*$", mask, text, flags=re.M | re.S)
    prose = re.sub(r"`[^`\n]*`", mask, prose)
    if re.search(r"\[[^\]\n]*\[[^\n]*\]\(", prose):
        raise PackageError("unsupported_nested_markdown_label: " + document)
    matches = list(LINK.finditer(text))
    for opener in re.finditer(r"\]\(", prose):
        if not any(match.start() <= opener.start() < match.end() for match in matches):
            raise PackageError("unsupported_markdown_link_syntax: " + document)
    return matches


def digest(data):
    return hashlib.sha256(data).hexdigest()


def excluded(name):
    p = PurePosixPath(name)
    lower = p.name.lower()
    return (any(part.lower() in EXCLUDED_DIRS or part.lower().endswith(".egg-info") for part in p.parts)
            or lower.startswith((".env", ".deployment_state")) or lower in {"local.settings.json", ".ds_store"}
            or (lower.startswith("target") and lower.endswith(".local.json"))
            or lower.endswith(".tfstate.backup") or p.suffix.lower() in EXCLUDED_SUFFIXES
            or lower in GENERATED_NAMES)


def admissible(name):
    if excluded(name):
        return False
    p = PurePosixPath(name)
    if name in ROOT_FILES:
        return True
    if p.parts[0] == "infra":
        return len(p.parts) == 2 and p.name in INFRA_FILES
    if p.parts[0] == "src":
        return ((p.parts[:2] == ("src", "functions") and len(p.parts) == 3 and p.name in FUNCTION_FILES)
                or name == "src/web/Dockerfile"
                or (p.parts[:3] == ("src", "web", "booking_app") and len(p.parts) == 4 and p.suffix == ".py")
                or (p.parts[:4] == ("src", "web", "booking_app", "static") and len(p.parts) == 5
                    and p.name in {"app.js", "index.html", "styles.css"}))
    if p.parts[0] == "tests":
        return p.suffix.lower() in {".py", ".js"}
    if p.parts[0] == "scripts":
        return p.suffix.lower() in {".py", ".js"}
    if p.parts[0] == "docs":
        return p.suffix.lower() in {".md", ".json", ".txt", *MEDIA_SUFFIXES}
    return False


def source_path(root, name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or not admissible(name):
        raise PackageError("excluded_or_invalid_source_path: " + name)
    target = root
    for part in p.parts:
        target = target / part
        if target.is_symlink():
            raise PackageError("symlink_source_rejected: " + name)
    if not target.is_file():
        raise PackageError("missing_source_file: " + name)
    return target


def public_tree(root, directory):
    start = root / directory
    if start.is_symlink():
        raise PackageError("symlink_source_rejected: " + directory)
    if not start.is_dir():
        raise PackageError("missing_source_directory: " + directory)
    for parent, dirs, files in os.walk(start, followlinks=False):
        kept = []
        for child in sorted(dirs):
            path = Path(parent) / child
            name = path.relative_to(root).as_posix()
            if excluded(name):
                continue
            if path.is_symlink():
                raise PackageError("symlink_source_rejected: " + name)
            kept.append(child)
        dirs[:] = kept
        for child in sorted(files):
            path = Path(parent) / child
            name = path.relative_to(root).as_posix()
            if admissible(name):
                source_path(root, name)
                yield name


def local_target(document, value):
    value = value.strip("<>")
    parsed = urlsplit(value)
    if parsed.scheme in {"http", "https", "mailto"}:
        return None
    if parsed.scheme or parsed.netloc:
        raise PackageError("unsupported_or_host_absolute_link: " + document)
    if not parsed.path:
        return None
    path = unquote(parsed.path)
    if path.startswith(("/", "\\")) or "\\" in path or re.match(r"^[A-Za-z]:", path):
        raise PackageError("host_absolute_link: " + document)
    target = posixpath.normpath(posixpath.join(posixpath.dirname(document), path))
    if target == ".." or target.startswith("../"):
        raise PackageError("escaping_local_link: " + document)
    if not admissible(target):
        raise PackageError("excluded_local_link: " + document)
    return target


def transform_markdown(root, name, text, changes):
    markdown_links(text, name)
    def replace(match):
        group = "inline" if match.group("inline") is not None else "reference"
        raw = match.group(group)
        parsed = urlsplit(raw.strip("<>"))
        if parsed.scheme or parsed.netloc or not parsed.path:
            return match.group()
        path = unquote(parsed.path)
        if name == "lessons.md" and path.startswith("../memory/"):
            path = "docs/PROJECT_DECISIONS.md"
            fragment = "workspace-and-collaboration"
            changes.add("workspace_memory_link_to_public_decisions")
        else:
            fragment = parsed.fragment
            if Path(path).is_absolute():
                candidate = Path(path)
                try:
                    path = candidate.relative_to(root).as_posix()
                except ValueError:
                    raise PackageError("host_absolute_link: " + name) from None
                changes.add("absolute_project_markdown_link_to_relative")
            else:
                path = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        if PurePosixPath(path).parts[0].lower() == "final-patricio":
            if group != "inline":
                raise PackageError("excluded_reference_definition: " + name)
            changes.add("historical_reference_link_to_unbundled_provenance_text")
            label = match.group().split("](", 1)[0].lstrip("![")
            return label + " (`" + path + "`, historical reference excluded)"
        relative = posixpath.relpath(path, posixpath.dirname(name) or ".")
        replacement = urlunsplit(("", "", quote(relative, safe="/"), parsed.query, fragment))
        if raw.startswith("<"):
            replacement = "<" + replacement + ">"
        start, stop = match.span(group)
        start -= match.start()
        stop -= match.start()
        return match.group()[:start] + replacement + match.group()[stop:]
    return LINK.sub(replace, text)


def exported(root, name, original):
    changes = set()
    if name == "AGENTS.md":
        return PUBLIC_AGENTS.encode(), ["generated_standalone_guidance"]
    # Source, tests, operator programs, locks and infrastructure remain byte-identical.
    if name not in {"README.md", "AI_USE.md", "lessons.md", "tasks/todo.md"} and not name.startswith("docs/"):
        return original, []
    if PurePosixPath(name).suffix.lower() not in TEXT_SUFFIXES:
        return original, []
    try:
        text = original.decode("utf-8")
    except UnicodeDecodeError:
        raise PackageError("text_not_utf8: " + name) from None
    if name.endswith(".md"):
        text = transform_markdown(root, name, text, changes)
    for prefix, replacement, category in ((str(root), "[project]", "developer_project_prefix_redacted"),
                                           (str(root.parent), "[workspace]", "developer_workspace_prefix_redacted")):
        if prefix in text:
            text = text.replace(prefix, replacement)
            changes.add(category)
    text, count = re.subn(r"/(?:Users|home)/[^/\s\"'`<>()]+(?=/|\b)", "[home]", text)
    if count:
        changes.add("developer_home_prefix_redacted")
    return text.encode(), sorted(changes)


def check_sensitive(name, data):
    if PurePosixPath(name).suffix.lower() in MEDIA_SUFFIXES:
        return
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise PackageError("unexpected_binary_file: " + name) from None
    if any(pattern.search(text) for pattern in SENSITIVE):
        raise PackageError("sensitive_marker_rejected: " + name)
    if name == "infra/target.example.json":
        defaults = {"subscription_offer": "Azure for Students", "image_build": "local", "resource_group_mode": "new",
                    "authorization_confirmed": False, "permitted_regions": [], "monthly_budget_amount": 0,
                    "authorized_spend_limit": 0}
        try:
            example = json.loads(text)
        except ValueError:
            raise PackageError("public_target_example_must_be_empty_and_unauthorized") from None
        if (not isinstance(example, dict) or example.get("authorization_confirmed") is not False
                or any(value != defaults.get(key, "") for key, value in example.items())):
            raise PackageError("public_target_example_must_be_empty_and_unauthorized")
    if name.startswith("docs/") or name in {"README.md", "AI_USE.md", "lessons.md"}:
        for match in EMAIL.finditer(text):
            domain = match[1].lower()
            if domain not in {"example.com", "example.net", "example.org"} and not domain.endswith((".test", ".invalid", ".example", ".localhost")):
                raise PackageError("nonexample_email_rejected: " + name)


def collect(root):
    root = root.resolve()
    selected = set(ROOT_FILES)
    for folder in ("src", "tests", "scripts", "infra"):
        selected.update(public_tree(root, folder))
    selected.update(path.relative_to(root).as_posix() for path in (root / "docs").glob("*.md"))
    # Keep all reviewed screenshot/video attachments, including names stated in code fences.
    for name in public_tree(root, "docs/evidence"):
        if PurePosixPath(name).suffix.lower() in MEDIA_SUFFIXES:
            selected.add(name)
    queue, entries, records = deque(sorted(selected)), {}, []
    while queue:
        name = queue.popleft()
        if name in entries:
            continue
        path = source_path(root, name)
        original = path.read_bytes()
        output, changes = exported(root, name, original)
        check_sensitive(name, output)
        entries[name] = output
        records.append({"path": name, "source_path": name, "source_sha256": digest(original),
                        "export_sha256": digest(output), "source_bytes": len(original), "export_bytes": len(output),
                        "transformations": changes})
        if name.endswith(".md"):
            for match in markdown_links(output.decode(), name):
                target = local_target(name, match.group("inline") or match.group("reference"))
                if target and target not in entries:
                    source_path(root, target)
                    queue.append(target)
    manifest = {"format_version": 1, "scope": "Local public handoff; not human fresh-clone, repository, submission or new cloud evidence.",
                "entries": sorted(records, key=lambda row: row["path"]),
                "selection": "Runtime/tests/operator sources and locks; public infra example; public top-level guides and linked evidence; reviewed evidence media.",
                "excluded": sorted(EXCLUDED_DIRS | EXCLUDED_SUFFIXES | {"target*.local.json", ".deployment_state*", "local.settings.json", ".env*", "symlinks"}),
                "verification_report": "External dist artifact; deliberately absent from this ZIP to avoid recursive evidence hashes."}
    entries[MANIFEST] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    return entries, manifest


def archive_bytes(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = ((stat.S_IFREG | (0o755 if name == "infra/deploy.sh" else 0o644)) << 16)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    return stream.getvalue()


def verify_archive(payload, expected):
    checked_links = 0
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise PackageError("archive_entry_set_mismatch")
        for info in archive.infolist():
            name = info.filename
            p = PurePosixPath(name)
            if (p.is_absolute() or ".." in p.parts or "\\" in name or info.is_dir()
                    or stat.S_ISLNK(info.external_attr >> 16)
                    or (name != MANIFEST and not admissible(name))):
                raise PackageError("unsafe_archive_entry")
            if archive.read(name) != expected[name]:
                raise PackageError("archive_content_mismatch: " + name)
        manifest = json.loads(archive.read(MANIFEST))
        if {row["path"] for row in manifest["entries"]} != set(names) - {MANIFEST}:
            raise PackageError("manifest_entry_set_mismatch")
        for row in manifest["entries"]:
            if row["source_path"] != row["path"] or digest(expected[row["path"]]) != row["export_sha256"]:
                raise PackageError("manifest_export_hash_mismatch")
        with tempfile.TemporaryDirectory(prefix="submission-links-") as directory:
            archive.extractall(directory)  # Names/types were validated before extraction.
            extracted = Path(directory).resolve()
            for name in names:
                if not name.endswith(".md"):
                    continue
                for match in markdown_links((extracted / name).read_text(), name):
                    target = local_target(name, match.group("inline") or match.group("reference"))
                    if target:
                        path = extracted / target
                        if target not in expected or not path.is_file() or not path.resolve().is_relative_to(extracted):
                            raise PackageError("missing_extracted_local_link: " + name)
                        checked_links += 1
    return {"status": "PASS", "entries": len(names), "local_markdown_links_checked": checked_links,
            "archive_sha256": digest(payload), "archive_bytes": len(payload),
            "source_and_export_hashes": MANIFEST, "scope": "Local packaging only; no cloud, Git, human verification or submission claim."}


def build(root, output=None):
    root = root.resolve()
    entries, manifest = collect(root)
    payload = archive_bytes(entries)
    report = verify_archive(payload, entries)
    report["transformed_entries"] = sum(bool(row["transformations"]) for row in manifest["entries"])
    if output is not None:
        output = Path(output)
        if not output.is_absolute():
            output = root / output
        dist = root / "dist"
        if dist.is_symlink() or output.parent != dist or output.suffix != ".zip" or output.is_symlink():
            raise PackageError("output_must_be_a_regular_zip_directly_under_dist")
        dist.mkdir(exist_ok=True)
        report_path = output.with_suffix(".check.json")
        if report_path.is_symlink():
            raise PackageError("symlink_verification_output_rejected")
        for path, data in ((output, payload), (report_path, (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())):
            descriptor, temporary = tempfile.mkstemp(prefix=".submission-", dir=dist)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(data)
                os.replace(temporary, path)
            finally:
                Path(temporary).unlink(missing_ok=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="Validate an in-memory candidate and extracted links; write no archive/report.")
    args = parser.parse_args(argv)
    try:
        report = build(ROOT, None if args.check_only else ROOT / "dist/room-booking-submission.zip")
    except PackageError as error:
        print(json.dumps({"status": "FAIL", "reason": str(error)}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
