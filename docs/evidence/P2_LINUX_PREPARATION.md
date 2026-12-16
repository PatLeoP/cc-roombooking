# P2 Linux deployment preparation

30 November 2026. This continuation closes two local preparation gaps discovered by independent review. It does **not** close P2.1–P2.3: no authorized Azure target, credentials, account/resource operation, registry token/push/pull, hosted binding invocation, actual spend or human rehearsal was supplied or performed.

The previous goal turn made implementation/verification progress. At continuation start, all 44 recorded source identities still matched, no `infra/target.local.json` existed, and no deployment recovery state existed. Repeating the passing macOS suites alone would not advance the missing cloud evidence. A focused target-runtime check was justified because the original image acceptance was arm64 and the intended host requires Linux/amd64.

## Linux/amd64 web acceptance

Microsoft requires Linux x86-64 images for Container Apps. [Official requirement, checked 30 November 2026](https://learn.microsoft.com/en-us/azure/container-apps/containers)

Commands from `Final_Project/`:

```bash
docker build --platform linux/amd64 -f src/web/Dockerfile -t campus-booking:azure-amd64 .
.venv312/bin/python scripts/container_check.py --image campus-booking:azure-amd64 --expected-architecture amd64 --output docs/evidence/CONTAINER_AMD64_CHECK.json
```

Actual: build passed; image `sha256:3e6bfaf64e8c7bbfcc22469b10f3039a0283cd13d58381a749bc13220b929eb7`, architecture `amd64`, Python 3.12.16, UID 10001. The same real HTTP checks passed: health/readiness, root/static assets, shared-library and exclusive-group bookings, session and both bookings after removing/recreating the container with only its named volume retained, and cancellation afterward. Invalid production settings stopped before serving. Temporary test container/volume were removed. The source app and Dockerfile were unchanged; the acceptance script now accepts an image/output and optional expected architecture, preserving native defaults.

[Build output](DOCKER_BUILD_AMD64.txt), [result/identity](CONTAINER_AMD64_CHECK.json), [acceptance log](CONTAINER_AMD64_CHECK_LOG.txt). Original native arm64 evidence remains intact. Local emulation does not prove Azure ingress, identity, own-ACR pull or managed data.

## Staged Function package under Linux/Python 3.12

Generated the existing self-contained ZIP with `python infra/deploy.py package --output .cache/function-linux-check/functions.zip`. Artifact SHA-256: `c0c387c8035fac767d687be9f95eee97da0cba0d4f0bc7dff5e690451a5a243d`, 13 files. It contains the actual staged `booking_app` package, not host virtual-environment imports.

An isolated `python:3.12-slim` Linux/amd64 image installed the artifact's Function requirements successfully on the first build. A later redundant rebuild, requested only to strengthen validation, timed out downloading a public PyPI metadata file; its failed [build output](FUNCTION_PACKAGE_LINUX_BUILD.txt) is retained and is **not** described as a successful build. The already-installed first image was retained unchanged and used for the strengthened offline checks. Its [identity](FUNCTION_PACKAGE_LINUX_IMAGE.txt) is `sha256:da11a2d99ecd3f63edf559cb849f8871976a5f27c40c40fbc6d912a1b427bcfe`, Linux/amd64. No dependency or assertion was removed to work around that network timeout.

The retained image passed `python -m pip check` with networking disabled: [dependency output](FUNCTION_PACKAGE_LINUX_DEPS.txt). The current [artifact validator](../../scripts/validate_function_package.py) was mounted read-only and executed with `--network none`. It loaded `pydantic_core`, cryptography's native binding, Azure Tables/Identity/Queue SDKs and the artifact's `function_app`. Three actual SDK registrations matched timer/queue/poison trigger types. A local persisted booking/event produced one simulated receipt under duplicate processing without changing its allocation. No Azure worker factory or hosted trigger was called.

```bash
docker run --rm --platform linux/amd64 --network none campus-booking:function-package-check python -m pip check
docker run --rm --platform linux/amd64 --network none --mount type=bind,source=[project]/scripts/validate_function_package.py,target=/check/validate_function_package.py,readonly campus-booking:function-package-check
```

Actual [result](FUNCTION_PACKAGE_LINUX_CHECK.json): Linux x86_64/Python 3.12.16; Functions 1.26.0, Queue 12.18.1, Tables 12.7.0, Identity 1.27.0, Pydantic 2.14.4; native imports and duplicate-safe simulated receipt passed; imported module path was inside the extracted artifact. The SDK emits an informational auth-level warning for a non-HTTP app ([stderr](FUNCTION_PACKAGE_LINUX_STDERR.txt)); it does not invalidate registrations. This is a native-dependency/artifact check, not a Flex/Oryx host replica or live binding test. [Microsoft package/build guidance](https://learn.microsoft.com/en-us/azure/azure-functions/python-build-options)

To recreate the validation image after a fresh clone, package the ZIP, copy it and `scripts/validate_function_package.py` into a disposable build directory, use `FROM python:3.12-slim`, extract the ZIP, install `package/requirements.txt`, then run the validator. Keep package-download failures distinct from successful execution; no host home or credential directories are required.

## Students-compatible image publication

Microsoft currently warns ACR Tasks funded by free credits are paused. Applicability to a particular Students subscription is unknown until an authorized target exists. This is a concrete provider dependency in the previous unconditional `az acr build` path. [Official notice](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-tasks-overview)

The target now explicitly requires `image_build: local|acr`, with `local` in the example/default plan. The local path validates a local Linux Docker engine before Azure operations, builds/inspects Linux/amd64, then uses the approved registry's actual returned login server and an apply-only short-lived token/push. A private temporary Docker configuration avoids changing unrelated credentials. No token reaches argv/logs/environment/recovery state; ordinary cleanup is tested and hard-kill cleanup is documented. Remote Tasks is opt-in, pins the same platform and never acts as an automatic fallback. A builder change invalidates the target fingerprint of an interrupted run. [Implementation/review evidence](P2_IMAGE_PUBLICATION_PREP.md), [deployment guide](../../infra/README.md).

Beyond 43 injected infrastructure safety tests, the lead ran the real local publisher build phase through `scripts/check_isolated_builder.py`: actual Docker preflight/build/inspection with its isolated client configuration passed. A test gate stopped the first attempted registry operation **before any Azure CLI command, credential/token request or push**. The temporary configuration was removed. This verifies the local CLI plugin/context behavior rather than relying only on mocked argv; authentication/publication remains unverified. [Result](ISOLATED_LOCAL_BUILDER_CHECK.json), [log](ISOLATED_LOCAL_BUILDER_LOG.txt).

No subscription, offer, region, registry or spending boundary was silently changed. Deployment metadata and `infra/` are now excluded from the web Docker build context. This preparation does not replace actual image publication, managed-identity pull or a teammate fresh-clone deployment.

## Integrated verification and next action

New builder safety cases extend infrastructure tests from 29 to 43; app/security/search/worker behavior is unchanged. The lead reruns the full suite at this integration boundary; final results are retained in [Python 3.12 output](LINUX_FOLLOWUP_PYTHON312_TESTS.txt) and [Python 3.14 output](LINUX_FOLLOWUP_PYTHON314_TESTS.txt). Independent review covers Linux evidence and builder scope/credentials/recovery; see [review](P2_LINUX_PREPARATION_REVIEW.md).

The remaining external inputs are unchanged: approved Students subscription/allowed region/new group, credit and spending boundary; then real own-ACR publication/pull, managed data, timer/Queue/poison invocation/recovery, interrupted-run recovery/teardown, actual spend/cloud load and human teammate/course gates. The optional school connector stays inactive. See [the current checkpoint](DEVELOPMENT_CHECKPOINT.md); P2 remains unchecked.
