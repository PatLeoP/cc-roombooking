# Course requirements and source notes

Prepared 30 November 2026 as a self-contained submission reference. This summary records the assignment and AI acknowledgement rules needed to review this project. It does not claim that the project has met them; [COURSE_ACCEPTANCE.md](COURSE_ACCEPTANCE.md) tracks actual evidence and remaining gates.

## Sources and precedence

The authoritative source is the instructor's public [Cloud Computing project README](https://github.com/fjsuarez/cloud-computing-labs/blob/main/project/README.md), verified on 30 November 2026. Its title, seven architecture minima, eleven report sections, presentation length and campus dates match the supplied course Markdown. The handout states that its README version takes precedence over conflicting Blackboard material. The `main` link can change; this is a dated summary rather than a claim that future versions are identical.

The user supplied a transcribed project handout and Session 1 lecture material in the course workspace. They were read as existing Markdown; no PDFs were parsed again. The full course collection, personal workspace memory and reference app are not dependencies of the submission. No public Session 1 download URL has been verified, so none is invented here.

## Required system

The assignment asks a group of 4–6 to build, deploy, explain and cost a small end-to-end cloud architecture. It recommends about 20 hours of group work. The seven mandatory features are:

1. At least three distinct Azure services, each doing actual work.
2. A containerized component built from the group's Dockerfile and pulled from the group's own Azure Container Registry.
3. An event-driven Azure Functions component beyond a person waiting for an HTTP response.
4. Application state in a managed datastore outside containers and Functions.
5. Infrastructure created from repository code, deployable by someone other than its author.
6. No repository secrets; appropriate settings, identity and least privilege.
7. One member's Azure for Students subscription, a policy-permitted region and available credit.

Code, scripts and offline tests alone do not prove the cloud requirements. Evidence must distinguish local behavior, actual managed storage/trigger execution, current pricing and real spend. A budget alert is not a hard spending cap. The public handout also asks the group to tag resources, control cost and clean up unused resources. See [the deployment guide](../infra/README.md) for this project's implementation and safety gates.

## Report and repository

The submission root should contain `README.md` as the report, `infra/`, `src/<component>/` and `docs/`, with state, environment files, local settings and keys excluded from version control. The eleven report subjects are:

1. Problem and users.
2. Architecture diagram, component purpose, Azure service, rationale and alternatives.
3. Azure/AWS counterparts for every component.
4. Exact fresh-clone deployment and full cleanup commands.
5. Monthly estimate with dated prices/assumptions, actual Cost Management spend and an explanation of differences.
6. Composite main-path reliability, datastore redundancy and failed-event handling.
7. Secrets, identities, roles and scopes.
8. First likely scaling bottleneck, a number with its basis and a response.
9. Known limitations and improvements possible in another month.
10. Actual individual human contributions.
11. AI acknowledgement in the course format, or a statement that no AI was used.

The group submits one repository link on Blackboard and gives the instructor access if private. The repository is assessed as it stands at the deadline. This document neither submits a repository nor asserts a human contribution, fresh-clone rehearsal or cloud pass.

## Presentation and campus dates

The presentation/live Azure demo lasts eight minutes, followed by three minutes of questions. It should cover the problem, architecture, monthly cost, one decision to defend and one to change. Every member must understand the whole system. A short recording of the deployed system is the backup; a local-only recording cannot establish deployment. [DEMO_RUNBOOK.md](DEMO_RUNBOOK.md) provides this project's rehearsal sequence.

The handout lists Segovia presentation **Monday 30 November** and repository/report **Monday 14 December, 23:59 CET**; Madrid presentation **Wednesday 2 December** and repository/report **Wednesday 16 December, 23:59 CET**. It does not explicitly state a year. The group identifies IE University Tower as its Madrid campus and reports that it already presented.

## AI policy and acknowledgement

Source: the supplied Session 1 lecture transcript, section **AI policy**, slide **12/38**. This is a narrow transcription/provenance note, not a copy of the lecture collection. It permits acknowledged GenAI use for group-project design and development and prohibits it in quizzes, exams and in-class activity. The public project handout independently reiterates acknowledgement and the prohibition during Session 14 questions. Human teammates must understand and defend the work themselves.

The Session 1 acknowledgement format supplied in the existing transcript is:

> I acknowledge the use of [AI system + link] to [how you used it]. The prompts used include [list]. The output was used to [how it entered your work].

If none was used, the supplied alternative is:

> No content generated by AI technologies has been used in this assignment.

This project did use AI. Its actual prompts, contributions, output use, checks and limits are recorded in [AI_USE.md](../AI_USE.md); a truthful final acknowledgement must reflect that record. Do not substitute the no-AI alternative. Review by another AI agent is not review by a human teammate, and generated code or an estimate is not deployment/spend evidence.
