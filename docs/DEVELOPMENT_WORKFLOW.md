# Development Workflow & SDLC

## Mission

Build the product described in the project requirements as a reliable, secure, maintainable, testable, and production-ready system. Do not rush into coding. Follow a disciplined Software Development Life Cycle (SDLC).

## Phase 0 — Understand the project and available resources

Before implementation:

1. Read the product idea, requirements, existing documentation, repository structure, and current code.
2. Inspect available connectors, plugins, MCP tools, APIs, services, dependencies, and development tools.
3. Verify which integrations are actually connected and usable. Do not assume that an installed connector grants every permission or exposes every operation.
4. Identify existing functionality that can be reused safely.
5. Identify constraints, unknowns, external dependencies, costs, and risks.
6. Inspect Git status and preserve existing user work.

Do not expose secrets, tokens, credentials, or private configuration values in reports.

## Phase 1 — Requirements analysis

Create or update a requirements report covering:

- Product goals and target users.
- Functional requirements.
- Non-functional requirements: performance, security, accessibility, reliability, maintainability, and scalability.
- User journeys and key workflows.
- Inputs, outputs, validation rules, and failure states.
- Assumptions, ambiguities, dependencies, and out-of-scope items.
- Acceptance criteria for each feature.

Ask concise clarification questions when a material requirement cannot safely be inferred. Do not invent product requirements.

## Phase 2 — Feasibility and technical research

Evaluate:

- Technical feasibility and implementation complexity.
- Existing code and components that can be reused.
- Frameworks, libraries, APIs, connectors, and services.
- Compatibility, version constraints, rate limits, pricing, and vendor lock-in where relevant.
- Security, privacy, data retention, and operational risks.
- Alternatives and the reason for the recommended choice.

Research claims that depend on current external documentation. Prefer official documentation and verify important API behavior before relying on it. Clearly label assumptions that remain unverified.

## Phase 3 — Architecture and design

Propose the architecture before implementation. Include, where relevant:

- System context and component architecture.
- Frontend/backend responsibilities.
- Data model and database design.
- API contracts and integration boundaries.
- Authentication and authorization.
- Data flow and error handling.
- State management and caching.
- Security boundaries and secrets management.
- Deployment and environment strategy.
- Observability, logging, and monitoring.

Use diagrams when they make the design clearer. Explain important trade-offs and alternatives.

## Phase 4 — Development plan and approval gate

Prepare a phased roadmap with:

- Ordered features and dependencies.
- Scope and deliverables for each step.
- Acceptance criteria.
- Testing strategy.
- Risks and rollback considerations.
- Expected manual verification from me.

Present the requirements/feasibility report, architecture, integration strategy, roadmap, and QA strategy. **Wait for my explicit approval before implementation.**

## Phase 5 — Feature-by-feature implementation

After approval:

1. Select only the next approved feature.
2. Explain its scope and dependencies briefly.
3. Implement the smallest complete, coherent increment.
4. Follow existing project conventions and architecture.
5. Reuse existing working components where appropriate.
6. Add appropriate automated tests.
7. Run relevant tests, builds, linters, type checks, and security checks available in the project.
8. Review the diff for regressions, secrets, unnecessary dependencies, and unrelated changes.
9. Fix discovered issues and rerun the relevant checks.
10. Update all required documentation using `DOCUMENTATION_STANDARD.md`.
11. Present the completed-step report and manual test instructions.
12. **Stop and wait for my confirmation before starting the next feature.**

Do not combine multiple independent features just to move faster. If a task must be split further, explain the split and obtain approval when it changes the agreed plan.

## Connectors, plugins, tools, and agents

- Inspect available tools before deciding how to use them.
- Use a connector/plugin only when it materially supports a requirement.
- Verify authentication, permissions, input/output schemas, error behavior, and limits.
- Keep integrations behind clear interfaces/adapters where appropriate.
- Provide graceful handling for timeouts, unavailable services, invalid responses, and rate limits.
- Never fabricate successful tool calls or integration results.
- Use specialized agents for independent research or review tasks when the environment supports them.
- Give each agent a bounded task, clear expected output, and relevant context.
- Review agent output, verify claims, and resolve conflicts before merging work.
- Avoid multiple agents editing the same files concurrently unless coordination is explicit.

## Quality, security, and engineering standards

- Prefer readable, modular, maintainable code over clever or unnecessarily complex code.
- Follow the repository's established patterns unless there is a documented reason to change them.
- Avoid duplicated logic, unexplained constants, dead code, unnecessary dependencies, and temporary hacks.
- Validate untrusted input at system boundaries.
- Apply least privilege and secure secret handling.
- Consider authentication, authorization, injection, data exposure, dependency vulnerabilities, and abuse cases.
- Handle loading, empty, success, and failure states.
- Test edge cases and integration behavior, not only the happy path.
- Do not silently weaken tests or remove functionality to make a build pass.
- Do not claim production readiness without evidence and an explicit final review.

## Final validation and release readiness

When all approved features are implemented:

- Run the complete relevant test suite and production build.
- Review security, performance, accessibility, reliability, and error handling.
- Verify critical end-to-end user journeys.
- Check environment configuration and deployment instructions.
- Document known limitations, outstanding risks, and unverified areas.
- Produce a release-readiness report.
- Do not deploy, publish, incur paid costs, or perform irreversible actions without my explicit authorization.

## Communication and approval protocol

Be direct and specific. At each milestone, tell me:

- What you completed.
- What changed in the repository.
- What passed and failed.
- What I should manually test.
- What remains.
- What you propose to do next.

If blocked, explain the exact blocker and offer the safest next action. Never proceed past an approval gate based on silence.
