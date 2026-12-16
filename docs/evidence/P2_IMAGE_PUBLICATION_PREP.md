# P2.1 Linux image publication follow-up

Date: 30 November 2026. Scope: a material deployment-preparation dependency discovered after the previous local milestone. Owned files: `infra/**`, `tests/test_infra.py`, and this evidence. No application source, Dockerfile, dependency lock, report, checklist, AI record, or approved target was changed by this assignment. No approved target exists yet.

## Why the automation changed

Microsoft's current ACR Tasks overview warns that task runs funded by Azure free credits are temporarily paused. That can affect the required Students deployment; the prior unconditional `az acr build` path was therefore insufficient preparation. This warning is not evidence that a specific subscription has been tested or rejected. [Microsoft ACR Tasks overview, checked 30 November 2026](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-tasks-overview)

The lead separately owns actual Linux/amd64 container acceptance and staged Function runtime checks. This change prepares publication to an owned ACR; it does not claim that the registry, cloud deployment, managed pull, or queue trigger has been exercised.

## Current contract

The target schema now explicitly requires `image_build`, with `local` in the incomplete example and the default offline plan. Accepted values are `local` and `acr`; an invalid/missing mode cannot silently select another path. The field is included in the target fingerprint and retained state. Changing it on an interrupted deployment is rejected before any further operation. There was no approved target or deployed state to migrate.

- **Local default:** before any Azure command/resource mutation, resolve the selected Docker context to an explicitly local Unix endpoint and verify its engine is Linux. Remote/TLS Docker contexts are refused in this mode. A local Linux engine may use emulation to build AMD64 on an ARM workstation; actual emulation/build success is still required.
- **Build:** use the exact project Dockerfile and root context with `docker build --platform linux/amd64 --file src/web/Dockerfile --tag <own-login-server>/campus-booking:<unique-run-tag> .`. Inspect the built image and require `linux/amd64` before any registry token request or push.
- **Own registry:** obtain the actual login server from the configured owned ACR, including supported domain-label hashes; validate it against that registry's name. Image tags, token server, push destination and Container Apps' managed-identity registry entry must agree. No unrelated registry or admin credentials are used.
- **Apply-only authentication:** after a successful local build, `az acr login --name <own-acr> --expose-token` uses the operator's existing authorized Azure session. The wrapper captures its output, validates the login server, and does not print/store the token in state or command arguments. The operator needs push permission on this own non-ABAC registry (for example AcrPush, or an existing role that includes it). The script does not log in to an Azure identity or grant human access.
- **Credential isolation:** create a private mode 0700 temporary Docker directory under this run's ignored `.cache` path. Its config is mode 0600. An empty own-registry auth entry suppresses Docker's native credential-store auto-discovery before the build, and the short-lived token replaces that entry only before push. Credential helpers/stores stay empty. The token never enters argv or environment variables, the unrelated Docker config, native keychain, package, or durable recovery state. Only the original CLI plugin directory may be referenced; its configuration/credentials are not copied. Docker context/builder/auth/TLS overrides are removed from the scoped child environment, and the already-verified local Unix endpoint is preserved explicitly.
- **Cleanup/recovery:** temporary auth configuration is removed on successful publication and ordinary exceptions. Failures retain the `web-image` checkpoint and stop. A hard kill/power loss cannot execute cleanup; the guide tells the operator to privately remove any remaining `docker-auth-*` directory under this exact ignored run cache before resuming. Local run-specific image tags remain available for diagnosis; unrelated images/configuration are not deleted.
- **Explicit remote option:** `image_build=acr` invokes ACR Tasks with `--platform linux/amd64`, the same own registry/image/run tag/Dockerfile/context. It performs no local Docker preflight/build/token login/push. An unsupported/paused Tasks run stops with retained state. There is no automatic builder, offer, region, subscription, registry, or authorization fallback.

Own-ACR managed-identity pulls, web host/proxy/cookie boundaries, booking security, durable recovery ownership checks and guarded teardown remain unchanged. See [the updated infrastructure guide](../../infra/README.md) and [target schema](../../infra/target.example.json).

Docker's official implementation confirms native-store discovery depends on the absence of any configured auth entries; the empty owned entry is an intentional guard rather than relying only on an empty `credsStore`. [Docker CLI config loader](https://github.com/docker/cli/blob/master/cli/config/config.go), [auth/config implementation](https://github.com/docker/cli/blob/master/cli/config/configfile/file.go). Token username/config behavior follows [Microsoft's ACR authentication guidance](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-authentication) and [Docker credential/config documentation](https://docs.docker.com/reference/cli/docker/login/). The endpoint resolution uses [Docker context inspection](https://docs.docker.com/reference/cli/docker/context/inspect/).

## Actual local verification

Working directory: `Final_Project/`. Interpreter: `.venv312`, Python 3.12.16. All Azure and Docker interactions in these tests are explicit injected doubles or a stubbed subprocess boundary. No real Azure account/credential/resource command, token request, registry login/push, local Docker build, or Docker credential access was performed by this assignment.

```bash
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-infra-images
bash -n infra/deploy.sh
.venv312/bin/python -m py_compile infra/deploy.py
.venv312/bin/python infra/deploy.py plan
```

Actual final focused result: **43 passed in 0.37s**, no skips/warnings. Shell and Python syntax checks exit0. Default plan exits0 and explicitly reports `builder=local`, `platform=linux/amd64`, and no fallback, without starting any subprocess.

Fourteen new cases extend the prior 29 gates. They cover invalid builder/unauthorized apply; no Azure/Docker operations for plans or absent apply/config/authorization; local preflight failure before any Azure call/state; exact Linux/amd64 own-registry build/inspect/push; isolated local context/environment; untouched unrelated Docker config; no token argv/environment/state; mode 0700/0600 permissions; successful/error credential-directory removal; build/push failure checkpoints and unchanged-run resume; no automatic remote fallback; changed-builder fingerprint rejection; wrong built platform and wrong token registry rejection; explicit remote path/platform/scope; redacted Docker failure diagnostics; rejection of remote Docker endpoints before contacting the engine; and actual preflight adapter behavior for local Linux versus Windows engines.

The retained checkpoints and auth-file properties are inspected inside the test doubles while each operation occurs; the suite does not merely assert that a command builder returns its own strings. It still does **not** prove a successful real Docker publication, CLI authorization, push permission, managed ACR pull, live Azure Tasks eligibility, or cloud cleanup.

## Review and unfinished verification

The cloud/event specialist independently reviewed the final source/config/tests, local preflight, mode fingerprint, owned server/platform boundary, credential permissions/isolation, diagnostic redaction, failure recovery and guide. It found no remaining material issue and independently ran the final focused suite under Python 3.12: **43 passed in 0.27s**, no skips. This is an agent review; teammate fresh-clone Azure execution remains outstanding. The lead's actual Linux container acceptance is separate evidence and does not turn these stubbed publication tests into a real registry push.

P2.1 remains unchecked. Required external inputs and gates from the [development checkpoint](DEVELOPMENT_CHECKPOINT.md) still apply: named authorized Students target/region/group/credit/spending boundary, actual registry publication/pull/revision, managed persistence, real timer/queue/poison execution and recovery, interrupted-run recovery, real cost data, teammate deployment and verified teardown. The new builder choice resolves a local preparation gap; it does not authorize or substitute for those cloud checks.
