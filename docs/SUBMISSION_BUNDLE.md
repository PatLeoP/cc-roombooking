# Clean local submission bundle

Run from the project root with Python3.12 or the installed project Python:

```bash
.venv312/bin/python scripts/package_submission.py --check-only
.venv312/bin/python scripts/package_submission.py
```

The first command builds and checks a candidate in memory and extracts it into a disposable temporary directory; it writes no archive. The second writes ignored `dist/room-booking-submission.zip` and an **external** `dist/room-booking-submission.check.json`. This is a local handoff artifact, not a Git repository, course submission, teammate fresh-clone deployment or human review.

Selection uses explicit roots/types, rather than a recursive workspace ZIP or `.gitignore` as an archive filter:

- Root README, AI-use record, generated standalone guidance, lessons/checklist, Python/Node manifests and lockfiles, Playwright configuration and ignore files.
- Python/web/Function runtime source and static assets; tests; operator/verification scripts. These source/config/lock bytes are preserved exactly, including `booking_worker.py`.
- Only `infra/.gitignore`, `infra/README.md`, `infra/deploy.py`, `infra/deploy.sh` and `infra/target.example.json`; no actual target.
- Public top-level Markdown guides, their recursively linked permitted documentation/evidence, and existing public evidence PNG/WebM attachments. This retains the failed first deployment/load target alongside the successful corrected-run proof when linked, rather than converting failures into passes.

Private target/proposal files, `.deployment_state*` (including provider journals/locks), caches, databases, environments, Node modules, credentials/keys, PDFs, workspace memory/course collection, reference app, old ZIPs/build output and symlinks are excluded. Linked excluded files fail validation instead of being copied. An allowed source-tree symlink fails the build before its target is read. Function entry files have an exact six-file allowlist, and the public target example must remain empty/unauthorized; renaming private settings to those inputs cannot silently export them. Future attachment types require an explicit policy change.

The source workspace is unchanged. Export copies alone receive these manifest-labelled transformations:

- `AGENTS.md` is generated for the standalone root and points to the included [public decisions](PROJECT_DECISIONS.md), report, AI record and checklist.
- Lessons' private memory links point to the public decisions summary. Historical reference-code links become explicit unbundled-reference provenance text; reference code is never imported into the bundle.
- Absolute in-project Markdown URLs become relative links. Developer project/workspace/home prefixes in exported report/evidence text become labelled placeholders. Application, infrastructure, operator, test and lockfile bytes are not rewritten.

`SUBMISSION_MANIFEST.json` inside the archive lists each **relative** source/export path, original SHA256, exported SHA256, sizes and transformation categories. Consequently a normalized evidence copy can differ from its original file hash without suggesting a different live observation; original evidence remains intact in the workspace and its source hash is recorded. Media bytes and embedded result/identity/hash values are preserved. The manifest does not hash itself; the external check report hashes the complete ZIP and is deliberately outside it, avoiding recursive evidence identities. Future generated reports must stay under ignored `dist/`, not become linked input evidence.

Entries are sorted, timestamps/modes fixed, compression fixed, and no host paths enter the generated manifest/report. Determinism applies to the same selected bytes and Python/zlib toolchain; concurrent source/report edits require rebuilding the candidate. Verification checks the exact entry set, excluded names/types, symlink modes, exported hashes, known credential markers and nonexample email values in report/evidence text. It extracts the ZIP and checks **all selected Markdown local file links** relative to that extraction, rejecting absolute, escaping, excluded or missing targets even when a matching file exists elsewhere on the author's computer. URL fragments and external websites are not live-validated.

Inspect the external PASS record and archive contents before sharing. Marker checks are bounded, not proof that arbitrary prose, source history or pixels contain no sensitive information; existing reviewed fictional media is included without OCR. No private configuration is read to obtain a secret denylist. No dependency install, Azure/account/network call, Git initialization/upload or student submission occurs.

The bounded Markdown checker supports ordinary links and double-quoted, single-quoted or parenthesized titles. It rejects nested labels, including image-wrapped links, and unrecognized inline link syntax instead of silently skipping their destinations. Convert such links to separate ordinary image/file links before packaging.

After extracting, follow the included README to install locked dependencies and configure a **new private** target if a separately authorized deployment is required. The original demo resources were torn down; a packaged URL/recording is historical evidence, not a currently hosted service. Another human still needs to perform the required independent setup/deployment and presentation work.

The initial operator extraction check exposed a missing setup step: pytest cannot create a nested `--basetemp=.cache/...` when `.cache` itself is absent. The README now creates that directory explicitly. The [failed setup record](evidence/SUBMISSION_EXTRACTED_INITIAL_NO_CACHE.json) and [raw output](evidence/SUBMISSION_EXTRACTED_INITIAL_NO_CACHE.txt) are retained; they are not application test failures or a successful clean run.

After that correction, a new temporary extraction passed **403 tests in42.78s on Python3.12.16**, with one inherited upstream warning. This includes24 packaging checks. The harness verified `booking_app` imported from extracted source and recomputed the same application identity as the actual Azure release. It reused installed locked dependencies; no fresh dependency installation or human deployment was performed. [Result and tested input identities](evidence/SUBMISSION_EXTRACTED_CHECK.json), [raw passing output](evidence/SUBMISSION_EXTRACTED_PYTHON312_TESTS.txt). Final documentation/test-log inclusion changes the final ZIP identity, so compare code/config input hashes and use the final external `dist/room-booking-submission.check.json` for the handoff ZIP's own hash.
