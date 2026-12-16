# Azure budget semantic normalization

30November2026. The second approved attempt created only the nonbillable run-specific budget, then stopped at its ownership comparison before identity/storage/ACR/compute creation. The actual [redacted probe](AZURE_BUDGET_NORMALIZATION_PROBE.json) shows Azure lowercasedActual80→actual80 and serialized80→80.0/8→8.0. Recipient/operator/type/startdate/amount match the approved intent. ActualcurrentSpend.unitisEUR.

The signature now canonicalizes only this known owned label and whole-number floating thresholds, preserving the original stored intent hash. It rejects duplicate normalized labels; changed recipient/threshold/operator/enabled/type remain mismatches. No recovery-state intent was replaced with server data. A private readback comparison proved the original signature nowmatches, without printing the recipient.

Focusedcommand:`.venv312/bin/python -m pytest tests/test_azure_cli_errors.py tests/test_infra.py --basetemp=.cache/pytest-budget-normalization`. Actual:**85passed in1.07s**, [output](AZURE_BUDGET_NORMALIZATION_TESTS.txt). ActualcurrencyEURisnowobserved, notinferredfromcreditdisplay. No billable resource has been created at this point; further results belong to the live checkpoint.
