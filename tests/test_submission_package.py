from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("submission_package_under_test", ROOT / "scripts/package_submission.py")
package = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = package
SPEC.loader.exec_module(package)


def fixture_project(tmp_path):
    root = tmp_path / "project"
    for name in package.ROOT_FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n" if path.suffix == ".json" else "fixture\n")
    for name in ["src/web/booking_app/main.py", "src/functions/booking_worker.py", "tests/test_example.py",
                 "scripts/example.py", "infra/deploy.py", "infra/target.example.json",
                 "docs/PROJECT_DECISIONS.md", "docs/evidence/actual.json"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n" if path.suffix == ".json" else "fixture\n")
    (root / "README.md").write_text("[Evidence](docs/evidence/actual.json)\n")
    (root / "infra/target.example.json").write_text('{"subscription_id":"","authorization_confirmed":false}\n')
    return root


def test_export_preserves_code_and_evidence_outcomes_with_relative_provenance(tmp_path):
    root = fixture_project(tmp_path)
    code = b"print('unchanged application source')\n"
    (root / "src/web/booking_app/main.py").write_bytes(code)
    original = json.dumps({"status": "FAILED", "p95": 2880.838, "path": str(root / "example.txt")}).encode()
    (root / "docs/evidence/actual.json").write_bytes(original)
    (root / "README.md").write_text("[Evidence](" + str(root / "docs/evidence/actual.json") + ")\n")
    (root / "lessons.md").write_text("[Memory](../memory/private.md)\n")
    entries, manifest = package.collect(root)
    assert entries["src/web/booking_app/main.py"] == code
    assert b"(docs/evidence/actual.json)" in entries["README.md"]
    assert b"docs/PROJECT_DECISIONS.md" in entries["lessons.md"]
    observed = json.loads(entries["docs/evidence/actual.json"])
    assert observed == {"status": "FAILED", "p95": 2880.838, "path": "[project]/example.txt"}
    row = next(x for x in manifest["entries"] if x["path"] == "docs/evidence/actual.json")
    assert row["source_sha256"] == hashlib.sha256(original).hexdigest()
    assert row["export_sha256"] != row["source_sha256"]
    assert row["transformations"] == ["developer_project_prefix_redacted"]
    assert str(root) not in json.dumps(manifest)
    assert (root / "docs/evidence/actual.json").read_bytes() == original


def test_private_files_are_never_read_or_selected(tmp_path, monkeypatch):
    root = fixture_project(tmp_path)
    denied = set()
    for name in [".env", ".deployment_state.json", "infra/target.local.json", "infra/target.old.local.json",
                 ".cache/payload.txt", "Final-Patricio/.env", "docs/evidence/credential.key",
                 "docs/evidence/handout.pdf", "docs/evidence/SUBMISSION_PACKAGE_CHECK.json",
                 "src/functions/private-settings.json"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("do not read")
        denied.add(path)
    original = Path.read_bytes
    def guarded(path):
        assert path not in denied
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", guarded)
    entries, _ = package.collect(root)
    assert not ({p.relative_to(root).as_posix() for p in denied} & entries.keys())


@pytest.mark.parametrize("target", ["../../outside.md", "/definitely/existing/host.md", "../infra/target.local.json", "file:///tmp/host.md"])
def test_links_cannot_escape_or_include_excluded_files_even_if_host_file_exists(tmp_path, target):
    root = fixture_project(tmp_path)
    (tmp_path / "outside.md").write_text("private host material")
    (root / "docs/guide.md").write_text("[bad](" + target + ")\n")
    with pytest.raises(package.PackageError, match="link"):
        package.collect(root)


def test_legacy_reference_links_remain_honest_without_copying_reference_code(tmp_path):
    root = fixture_project(tmp_path)
    (root / "docs/guide.md").write_text("Historical [code](../Final-Patricio/app/main.py).\n")
    entries, manifest = package.collect(root)
    assert b"historical reference excluded" in entries["docs/guide.md"]
    assert not any("Final-Patricio" in name for name in entries)
    assert any("historical_reference_link_to_unbundled_provenance_text" in row["transformations"] for row in manifest["entries"])


def test_symlink_source_rejected_before_reading_external_target(tmp_path):
    root = fixture_project(tmp_path)
    outside = tmp_path / "private.py"
    outside.write_text("not public")
    (root / "scripts/leak.py").symlink_to(outside)
    with pytest.raises(package.PackageError, match="symlink_source_rejected"):
        package.collect(root)


def test_known_credential_marker_fails_closed(tmp_path):
    root = fixture_project(tmp_path)
    (root / "src/web/booking_app/main.py").write_text("Account" + "Key=" + "A" * 64)
    with pytest.raises(package.PackageError, match="sensitive_marker_rejected"):
        package.collect(root)


def test_public_example_cannot_be_a_renamed_private_target(tmp_path):
    root = fixture_project(tmp_path)
    (root / "infra/target.example.json").write_text(json.dumps({"subscription_id": "not-a-public-placeholder", "authorization_confirmed": False}))
    with pytest.raises(package.PackageError, match="public_target_example"):
        package.collect(root)


def test_encoded_spaces_in_absolute_project_links_remain_valid(tmp_path):
    root = fixture_project(tmp_path)
    attachment = root / "docs/evidence/readable note.txt"
    attachment.write_text("public text")
    (root / "README.md").write_text("[note](" + str(attachment).replace(" ", "%20") + ")\n")
    entries, _ = package.collect(root)
    assert b"readable%20note.txt" in entries["README.md"]
    assert package.verify_archive(package.archive_bytes(entries), entries)["status"] == "PASS"


def test_zip_is_repeatable_and_check_report_is_external(tmp_path):
    root = fixture_project(tmp_path)
    output = root / "dist/room-booking-submission.zip"
    first = package.build(root, output)
    payload = output.read_bytes()
    second = package.build(root, output)
    assert first == second
    assert output.read_bytes() == payload
    assert output.with_suffix(".check.json").is_file()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert package.MANIFEST in archive.namelist()
        assert not any(name.startswith("dist/") or name.endswith(".check.json") for name in archive.namelist())
        manifest = json.loads(archive.read(package.MANIFEST))
        for row in manifest["entries"]:
            assert hashlib.sha256(archive.read(row["path"])).hexdigest() == row["export_sha256"]
    assert str(root) not in output.with_suffix(".check.json").read_text()


def test_archive_link_verification_uses_extraction_not_host_workspace(tmp_path):
    root = fixture_project(tmp_path)
    entries, _ = package.collect(root)
    entries["README.md"] = b"[host](../outside.md)\n"
    manifest = json.loads(entries[package.MANIFEST])
    next(row for row in manifest["entries"] if row["path"] == "README.md")["export_sha256"] = package.digest(entries["README.md"])
    entries[package.MANIFEST] = json.dumps(manifest).encode()
    (tmp_path / "outside.md").write_text("exists only outside the extracted bundle")
    with pytest.raises(package.PackageError, match="escaping_local_link"):
        package.verify_archive(package.archive_bytes(entries), entries)


def test_output_cannot_follow_dist_symlink(tmp_path):
    root = fixture_project(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (root / "dist").symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises(package.PackageError, match="output_must"):
        package.build(root, root / "dist/bundle.zip")
    assert not list(elsewhere.iterdir())


@pytest.mark.parametrize("title", ['"double title"', "'single title'", "(parenthesized title)"])
def test_titled_escaping_link_is_validated(tmp_path, title):
    root = fixture_project(tmp_path)
    (root / "README.md").write_text("[bad](../outside.md " + title + ")\n")
    with pytest.raises(package.PackageError, match="escaping_local_link"):
        package.collect(root)


@pytest.mark.parametrize("title", ['"double title"', "'single title'", "(parenthesized title)"])
def test_titled_permitted_link_is_included(tmp_path, title):
    root = fixture_project(tmp_path)
    (root / "README.md").write_text("[evidence](docs/evidence/actual.json " + title + ")\n")
    entries, _ = package.collect(root)
    assert "docs/evidence/actual.json" in entries
    assert package.verify_archive(package.archive_bytes(entries), entries)["status"] == "PASS"


@pytest.mark.parametrize("markdown", [
    "[![image](docs/evidence/actual.json)](../outside.md)",
    "[![image](../private.png)](docs/evidence/actual.json)",
    "[nested [label]](../outside.md)",
])
def test_nested_markdown_labels_fail_closed(tmp_path, markdown):
    root = fixture_project(tmp_path)
    (root / "README.md").write_text(markdown + "\n")
    with pytest.raises(package.PackageError, match="unsupported_nested_markdown_label"):
        package.collect(root)


def test_code_brackets_do_not_become_nested_link_labels(tmp_path):
    root = fixture_project(tmp_path)
    (root / "README.md").write_text("Use `[4.*,5.0.0)` with [evidence](docs/evidence/actual.json).\n\n```python\nprint([(x['name']) for x in rows])\n```\n")
    entries, _ = package.collect(root)
    assert package.verify_archive(package.archive_bytes(entries), entries)["status"] == "PASS"
