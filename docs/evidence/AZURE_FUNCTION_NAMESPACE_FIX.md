# Azure Function namespace correction

The first actual cloud run served the HTTPS booking app successfully:76 core checks passed,125 requests, no unexpected5xx, both-mode separate-process races and own-record cleanup passed. The worker observation timed out after180seconds with PENDING. [First-run result](AZURE_FIRST_RUN_APP_ACCEPTANCE.json)

The exact owned Function Insights error log identifies an import collision: `from worker import ...` resolved Azure's `/azure-functions-host/workers/python/3.12/LINUX/X64/worker.py`. The deployed CLI package health check had returned success, but the runtime indexed no functions. Deployment success is therefore not treated as trigger success. [Redacted diagnosis](AZURE_FUNCTION_INDEXING_FAILURE.json)

The specialist renamed our module to `booking_worker.py`, updated its entry import, package allowlists, tests and validator. Business-module bytes remained identical: SHA256 `70c72650e9d9c452e2b22bde0d87f154ab1c9e4976f284c5f2c9d17671dc11cf`.38 worker cases passed, including a fresh isolated process with an Azure-like platform path first and `worker` already loaded; all three actual SDK registrations and our module provenance are asserted. An independent reviewer read the change and independently passed that isolated regression on Python3.12.

The specialist also actually executed the corrected13-file ZIP in the existing Linux/amd64 Python3.12.16 validation image, networking disabled and script/ZIP mounts read-only. Platform-worker preload/provenance, native SDK imports, three registrations and a duplicate-safe local receipt passed. ZIP SHA256: `3501699cd1ad6e27c1e9185e9ed6514383cb03f9a801771bd584e289eed3385f`. This run's JSON was emitted in the specialist's tool output, not saved as a separate file; the older Linux JSON is not relabelled. This is offline artifact evidence, not an Azure trigger pass.

Root integrated suites: **350 passed on Python3.12.16 in42.97s** and **350 on Python3.14.7 in48.25s**, one inherited upstream warning each. [3.12 output](NAMESPACE_FIX_PYTHON312_TESTS.txt), [3.14 output](NAMESPACE_FIX_PYTHON314_TESTS.txt). A later two-case exact ContainerAppNotFound404 transport addition passes the110-case focused safety suite; [output](AZURE_CONTAINER_ABSENCE_TESTS.txt).

The original runtime source fingerprint was not rewritten. The first run is being cleaned up before a fresh corrected-source deployment under the same approved total demo allowance. Live Function revalidation remains pending at this checkpoint.
