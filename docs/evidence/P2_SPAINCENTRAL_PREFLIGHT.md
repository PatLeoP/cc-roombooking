# Spain Central target preflight

30 November2026. Scope: user-supplied Students subscription and exact existing `rg-p2-student-dev`; no unrelated resources inspected or changed. Full subscription/recipient are in ignored mode0600 `infra/target.local.json`, not public evidence.

Actual read-only Azure CLI observations:

- `az account show --subscription <supplied-id> --query ...`: named Azure for Students subscription is Enabled; returned tenant matches supplied account context.
- `az group show -n rg-p2-student-dev`: Succeeded; metadata locationWestEurope; tagsnull. Resource deployment regionSpainCentral remains distinct and user-reported policy-permitted. Azure permits resources in a different region from their group's metadata.
- `az resource list --resource-group rg-p2-student-dev`: emptyarray. No resource adopted or provisioned.
- `az functionapp list-flexconsumption-locations`: includesSpainCentral. CLI emitted an upstreamPythonSyntaxWarning, command succeeded.
- `az provider show -n Microsoft.App`: NotRegistered; supports bothcontainerApps/managedEnvironments inSpainCentral. Regional listing is not a quota/capacity or policy deployment guarantee.
- Effective managementpermissions query returnswildcardactions/noexclusions; dataActions empty. This is scoped readiness evidence, not proof every operation or live data-role propagation succeeds.
- RG-effective policyassignmentlist returnedempty; this does not establish absence of university policies at every scope.
- Requiredproviderstatus: App, ContainerRegistry, ManagedIdentity, OperationalInsights, Storage andWeb NotRegistered; ConsumptionRegistered. Case-insensitive monitoring lookup returned `microsoft.insights`: NotRegistered, so7 requiredproviders need registration. No providers registered.
- Read-only CostManagement query against thisRG: PreTaxCost/Currency columns, **no rows**. It provides neither a usable currency value nor a credit balance, and is not labelled actual spend$0.

The user clarifiedUSD10 is the totaldemo deployment/teardown allowance, not ongoingmonthlyhostingauthorization. User subsequently reported remainingEURcredit sufficient for the proposed short demo (exactbalance retained in ignored local input) and approximately**one year**. Those are user-reportedportalobservations, not API-audited balance/expiry or a preciseexpirydate. No password or school credential was requested/read. Google Chrome computeruse was unavailable because the tool was not approved for that app, so no browserbalance was inspected.

Existinggroupmode preparation must preserve thisuser-createdgroup/tags and deleteonlymanifest-ownedchildren. Provider registration is a separateexplicitapply prerequisite in thissubscription. The proposed alertrecipient/currency setup and boundedshortdemoproposal will be made concrete beforebillableapply. Budgetalertsarenothardcaps.

Officialreferences: [resourcegrouplocations](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/overview#resource-groups), [Studentscreditportal](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/azurestudents-subscription-disabled), [Spainprices](P2_SPAINCENTRAL_COST_PREFLIGHT.md), [existing-groupsafety](P2_TARGET_SAFETY_REVIEW.md).

Further scoped reads: projectRGbudgetslist=[] andmanagementlockslist=[]; managedBy=null andtags=null. Monitoringprovideractualnamespace`microsoft.insights`isNotRegistered, making7requiredregistrations. No namespace registration has occurred.

The ECB reference retrieved withcertificateverificationis27November2026:1EUR=1.0957USD. Proposedinternaloperating/budgetlimit€8≈$8.7656, belowtheUSD10totaldemoallowance; an80%alertis€6.40≈$7.01. It would notifyearlierthanproposed$8. TheactualbudgetAPIcurrencyreadbackmustmatchEURbeforebillableresourcesarecreated;otherwiseexecutionstopswithonlytheownnonbillablebudget/recoverystate. [Reference](ECB_DEMO_BUDGET_REFERENCE.json). ReferenceFXisnotaninvoicerateorhardcap.
