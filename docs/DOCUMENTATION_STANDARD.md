# Documentation Standard & Knowledge Transfer

## Purpose

The goal is not only to build the software. The goal is also to create a complete, accurate engineering record that lets me understand the product and explain how it was built.

Assume I want to learn the technical reasoning behind the implementation. Explain technical concepts clearly without removing technical accuracy. Do not hide important details behind phrases such as "implemented the backend" or "integrated the API."

## Required documentation structure

Maintain these files in the repository:

```text
docs/
  DEVELOPMENT_WORKFLOW.md
  DOCUMENTATION_STANDARD.md
  development/
    000-project-discovery.md
    001-<step-name>.md
    002-<step-name>.md
    ...
  architecture/
    SYSTEM_OVERVIEW.md
    DATA_FLOW.md
    API_REFERENCE.md
    DATABASE_SCHEMA.md
DEVELOPMENT_PROGRESS.md
PROJECT_DOCUMENTATION.md
```

Create only the architecture documents relevant to the actual product. Do not create empty or fictional documentation.

## Report after every development step

After each completed feature or approved development step, create a separate chronological Markdown report under `docs/development/`. Use sequential numbering and a descriptive filename. Do not overwrite previous reports; append a new report for each new step. If a prior report needs correction, preserve the history and clearly record the correction.

Each report must include:

### 1. Step overview
- Step number, title, date, and status.
- Goal and scope.
- Prerequisites and dependencies.
- Acceptance criteria.

### 2. What was built
- Exact functionality, modules, components, screens, services, or infrastructure added or changed.
- What the product can do after this step.
- What is deliberately not included yet.

### 3. Why it was built
- User or system problem being addressed.
- Why this step is needed at this point in the roadmap.
- Why the selected approach was chosen.
- Important alternatives considered and trade-offs.

### 4. How it works
Explain the implementation from beginning to end:
- Architecture and component responsibilities.
- Execution flow and data flow.
- How information enters, is validated, processed, stored, and returned.
- How the new code interacts with existing code.
- Relevant diagrams or sequence flows where useful.

### 5. Technical learning breakdown
Explain every important technology and technical concept introduced or materially changed:
- Frameworks, languages, libraries, dependencies, APIs, SDKs, connectors, plugins, and services.
- Why each was selected and what role it plays.
- Important classes, functions, modules, interfaces, hooks, endpoints, events, and database entities.
- Design patterns and architectural concepts.
- Configuration and environment variables, without revealing secret values.
- Relevant code paths and file references.

Explain unfamiliar terms in plain language, then give their correct technical meaning. Include small examples when they genuinely help understanding. Do not paste huge source files into reports; link to paths and explain the relevant code.

### 6. Integration with previous work
- Which earlier components this step depends on.
- What interfaces or contracts connect them.
- What changed in existing components.
- Whether backward compatibility or migrations were needed.
- Any integration risks or limitations.

### 7. Testing and verification
- Tests and commands actually run.
- Test scenarios and expected versus actual results.
- Build, lint, type-check, and automated test results where applicable.
- Edge cases and failure states checked.
- Bugs found and how they were fixed.
- Manual tests I should perform.
- Explicitly list anything not tested or not verified.

Never invent test output, screenshots, API responses, or success claims.

### 8. Repository changes
Summarize important files created, modified, or deleted and why. Reference actual paths. Mention migrations, configuration changes, and dependency changes.

### 9. State of the product after this step
Describe the product's capabilities at this exact milestone. Distinguish completed, partial, mocked, and pending functionality.

### 10. Next step
- Proposed next feature or milestone.
- Why it follows this step.
- Dependencies and acceptance criteria.
- What approval or input is needed from me.

## Continuously maintained master documents

### DEVELOPMENT_PROGRESS.md

Keep a concise status tracker with:
- Current phase and latest completed step.
- Completed, in-progress, blocked, and pending features.
- Test/build status.
- Known bugs and risks.
- Next proposed step.
- The latest development report path.

Update it after every completed step. Status must reflect verified reality.

### PROJECT_DOCUMENTATION.md

Maintain the overall product and engineering guide. It must explain:
- Product purpose, users, and major workflows.
- System architecture and component responsibilities.
- Technology stack and why each major choice exists.
- Data model, APIs, integrations, and data flows.
- Security and configuration approach.
- How to install, run, test, and build the project.
- Links to detailed step reports and architecture documents.
- Known limitations and current implementation status.

Keep this master guide readable. Put detailed milestone history in the individual reports rather than duplicating every detail.

## Accuracy and continuity rules

- Documentation is part of the deliverable, not optional cleanup.
- Write the report after verifying the implementation and before asking to proceed.
- Keep all reports chronological and preserve previous milestones.
- Link to real repository paths and actual code symbols.
- Separate facts, design rationale, assumptions, and future plans.
- Mark proposed or planned behavior as planned, not implemented.
- If code changes after a report, update the affected documentation and record what changed.
- Never claim that reading the documents alone guarantees understanding of undocumented implementation details; make the reports sufficiently complete and point to source code for verification.
- Use clear, straightforward English. Define jargon where needed.
- Avoid filler, generic explanations, and repetitive content.

## Completion standard

A development step is complete only when:
1. Its acceptance criteria have been checked.
2. Relevant verification has been run and results recorded.
3. The implementation has been reviewed.
4. Its individual report has been written.
5. `DEVELOPMENT_PROGRESS.md` and `PROJECT_DOCUMENTATION.md` have been updated.
6. Manual testing instructions have been presented to me.
7. Claude has stopped and is waiting for my approval before continuing.
