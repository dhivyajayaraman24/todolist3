# Architecture Requirements Document (ARD)

## Document Metadata

- **Product/Application:** Simple To-Do List
- **Version:** 1.0

---

## 1. Architecture Summary

Deploy React and FastAPI as one same-origin application on the company’s existing managed application platform. FastAPI uses company OpenID Connect (OIDC) for sign-in, checks a verified pilot-group claim, and manages server-side sessions. An isolated company-managed PostgreSQL database stores private tasks and their completion status across browsers and devices. The pilot delivers one feature (`FEAT-001`), one specification (`SPEC-001`), and exactly four implementation tasks.

## 2. Architecture Drivers

- PRD-FR-001 — Use company SSO, restrict access to the designated pilot group, and end the app session on sign-out.
- PRD-FR-002 — Save a title-only task as incomplete; retain the title for retry if saving fails.
- PRD-FR-003 — Show both completion states in one private list and load the same saved data on supported devices.
- PRD-FR-004 — Persist completion changes in either direction and preserve the last confirmed status when a save fails.
- PRD-NFR-001 — Enforce task ownership server-side and deny task operations without an authorized app session.
- CON-001 — Deliver one feature, one specification, and four implementation tasks.
- CON-002 — Reuse company SSO and restrict launch to the designated pilot identity group.
- CON-003 — No fixed deadline, spending cap, or additional policy requirement has been identified.

## 3. Architecture Principles

1. Make the backend authoritative for identity, access, ownership, and saved state.
2. Use one deployable application and managed services; keep pilot measurement outside the task application.
3. Reuse established repository and platform patterns where appropriate.
4. Keep presentation, orchestration, domain, integration, and persistence concerns separated.

## 4. System Context

### 4.1 Actors

- **Pilot team employee** — Signs in with a company account and manages a private list.
- **Employee outside the pilot group** — May authenticate at the identity provider but cannot establish an authorized app session.
- **Pilot application team** — Operates the pilot and receives platform monitoring alerts.
- **Synthetic monitor** — Runs authenticated task checks using dedicated synthetic data, not participant records.

### 4.2 External Systems

| ID | System | Purpose | Interface | Owner |
|---|---|---|---|---|
| EXT-001 | Company identity provider | Authenticate company accounts and supply the verified pilot-group claim | OIDC authorization code flow over HTTPS | Company identity service owner; named contact TBD in ARC-OQ-001 |
| EXT-002 | Company-managed PostgreSQL | Persist tasks and app sessions in isolated pilot storage | PostgreSQL protocol over TLS | Company database service owner; named contact TBD in ARC-OQ-002 |
| EXT-003 | Company managed application platform | Host the application and provide secret storage, monitoring, and alert delivery | HTTPS ingress and platform-managed configuration and telemetry interfaces | Company platform service owner; named contact TBD in ARC-OQ-002 |

## 5. Technology Stack

| Layer | Technology | Version/Constraint | Rationale |
|---|---|---|---|
| Frontend | React | Use the repository-supported React stack | Standard frontend technology stack for generated applications. |
| Backend | FastAPI | Use the repository-supported FastAPI stack | Standard backend API technology stack for generated applications. |
| Data | Company-managed PostgreSQL | Isolate pilot data from other applications; supported major version TBD in ARC-OQ-002 | Durable account-linked storage that is independent of any browser or app process. |
| Hosting | Existing company managed application platform | One same-origin React/FastAPI application; product and runtime details TBD in ARC-OQ-002 | Reuse company hosting, secret management, and monitoring. |

## 6. Logical Architecture

### 6.1 Components

#### COMP-001 — React To-Do UI

- **Responsibility:** Render sign-in and sign-out controls, a title input, and one list with distinct completion states. Keep a failed create’s title available for retry.
- **Inputs:** User actions and FastAPI responses.
- **Outputs:** Same-origin requests; loading, empty, saved, validation, and error states.
- **Dependencies:** COMP-002, COMP-003.
- **Repository Area:** `TBD` — ARC-OQ-003.

#### COMP-002 — FastAPI Session and Identity Module

- **Responsibility:** Handle OIDC, verify group eligibility, establish and invalidate app sessions, and provide trusted account identity to task operations.
- **Inputs:** Sign-in and sign-out requests, OIDC responses, and session cookies.
- **Outputs:** Authorized account context, redirects or access errors, and security audit events.
- **Dependencies:** EXT-001, EXT-002, EXT-003.
- **Repository Area:** `TBD` — ARC-OQ-003.

#### COMP-003 — FastAPI Task Module

- **Responsibility:** Validate task inputs and enforce owner-scoped list, create, and completion operations. Manage PostgreSQL access for tasks.
- **Inputs:** Trusted account context, titles, task identifiers, and requested completion state.
- **Outputs:** Saved tasks, validation and authorization outcomes, and service metrics.
- **Dependencies:** COMP-002, EXT-002, EXT-003.
- **Repository Area:** `TBD` — ARC-OQ-003.

### 6.2 Data Flow

1. The browser opens the app over HTTPS. FastAPI starts company sign-in, then validates the OIDC response and pilot-group claim before creating a server-side session. The browser receives an opaque session cookie, not identity-provider tokens.
2. React sends task requests to FastAPI. FastAPI resolves the session and derives the owner from the verified issuer and subject; it does not accept an owner supplied by the browser.
3. The task module reads or writes only records for that owner in PostgreSQL and returns the saved state. React updates the list on confirmation; on failure, it shows a retryable error and keeps the last confirmed state.
4. Sign-out invalidates the app session and clears the cookie and displayed task data. On session expiry, the next protected operation requires a new authorized session and a fresh verified group claim.

## 7. Architecture Decisions

### ARD-DEC-001 — One Same-Origin Application

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-003, PRD-NFR-001

**Decision**

Serve the React build and FastAPI from one application origin on the existing company managed platform. Keep UI, identity, task logic, and persistence separate in code rather than deploying each as a service.

**Rationale**

A single origin keeps browser session handling simple and avoids a cross-origin API configuration for the pilot.

**Consequences**

- Frontend and backend are released and scaled together.

**Alternatives Considered**

- Separate deployments behind a gateway or on separate origins were not selected; the pilot does not need independent deployment or scaling.

### ARD-DEC-002 — Verified Group Access and Fixed Sessions

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-NFR-001

**Decision**

Use company OIDC with a verified pilot-group claim. Check membership when establishing a session, including after expiry. Set an absolute eight-hour app-session lifetime without extension from activity. In-app sign-out ends the app session, not necessarily the company SSO session.

**Rationale**

Reuse company identity and avoid a separate directory lookup on every task request.

**Consequences**

- Group removal does not immediately revoke an active session; it takes effect when the app next checks a fresh claim. Provider claim freshness is a dependency tracked in ARC-OQ-001.

**Alternatives Considered**

- Periodic or event-driven group rechecks were not selected; they would require additional identity integration.

### ARD-DEC-003 — Isolated Account-Linked PostgreSQL Storage

- **Status:** Accepted
- **Related Requirements:** PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-NFR-001

**Decision**

Use isolated company-managed PostgreSQL storage for pilot records. Associate tasks with the verified OIDC issuer and subject rather than an email address or device. Delete live task data at pilot close unless an extension is approved; keep protected backups only until they expire under company policy and prevent restoration from re-exposing deleted records.

**Rationale**

Server-side storage supports cross-device access, owner-scoped operations, and a defined pilot closeout.

**Consequences**

- Availability depends on the managed database. The restore procedure must enforce pilot closure before service is reopened.

**Alternatives Considered**

- A shared database schema or managed document database was not selected; isolated company-managed PostgreSQL was chosen for the pilot.

### ARD-DEC-004 — Retry-Safe Task Writes

- **Status:** Proposed
- **Related Requirements:** PRD-FR-002, PRD-FR-004

**Decision**

Use a stable client-generated task ID for create retries and send the desired boolean completion state rather than a toggle command. Refresh server state after an ambiguous write outcome before representing the state as confirmed.

**Rationale**

A lost response does not prove the write failed. A retried create should not duplicate a task, and a retried completion request should not accidentally reverse it.

**Consequences**

- The UI keeps the pending create ID across retries and serializes completion writes for a task within a view. Across devices, the last committed completion write determines the saved state.

**Alternatives Considered**

- Unkeyed creates and toggle commands were not selected because replay can duplicate or reverse changes.

## 8. API and Integration Architecture

The following paths define the proposed same-origin contracts. Prefix app task APIs with ` /api/v1` (without the leading space); version external identity integration through OIDC and the registered client configuration.

### ARD-API-001 — Company Sign-In and App Sign-Out

- **Type:** REST (HTTPS routes and OIDC browser redirects)
- **Operation/Topic:** `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout`
- **Provider:** COMP-002; EXT-001 supplies the OIDC authorization and token endpoints.
- **Consumers:** COMP-001 and the participant’s browser.
- **Authentication:** OIDC authorization code flow with PKCE for sign-in; app session and CSRF protection for sign-out.
- **Versioning:** Stable app routes registered per hosted environment; OIDC provider configuration is environment-specific.

**Request/Input Contract**

The callback consumes the OIDC code and state or provider error. FastAPI exchanges the code and verifies the identity response, including the designated group claim. Sign-out uses the current app session and anti-forgery token.

**Response/Output Contract**

Successful sign-in sets an opaque session cookie and redirects to the private list. Sign-out invalidates the session server-side, clears the cookie, and returns the user to the signed-out view.

**Error Handling**

Canceled or failed sign-in and missing pilot eligibility create no app session and expose no task data. Offer a new sign-in attempt. Repeating sign-out does not restore access.

### ARD-API-002 — List and Create Tasks

- **Type:** REST
- **Operation/Topic:** `GET /api/v1/tasks`, `POST /api/v1/tasks`
- **Provider:** COMP-003.
- **Consumers:** COMP-001 and authorized synthetic checks.
- **Authentication:** Authorized app session; CSRF protection on create.
- **Versioning:** Path version `v1`.

**Request/Input Contract**

List takes no owner input. Create accepts `{id, title}`, where `id` is a client-generated task identifier and `title` is a required nonblank string. Ownership and initial completion state are assigned by the server.

**Response/Output Contract**

List returns zero or more `{id, title, completed}` items. Create returns the saved task, initially with `completed: false`. Replaying the same create returns the existing task without resetting its current status.

**Error Handling**

Return `401` without an authorized session, `422` for invalid input, and `409` if the same account reuses a create ID for a different title. A retry of an unchanged draft reuses the ID. For a service or network failure, keep the draft and last confirmed list, and allow retry without retyping.

### ARD-API-003 — Set Task Completion

- **Type:** REST
- **Operation/Topic:** `PATCH /api/v1/tasks/{id}`
- **Provider:** COMP-003.
- **Consumers:** COMP-001 and authorized synthetic checks.
- **Authentication:** Authorized app session and CSRF protection.
- **Versioning:** Path version `v1`.

**Request/Input Contract**

Accept `{completed: boolean}`. The operation selects the target by task ID and session-derived owner and does not accept title or ownership updates.

**Response/Output Contract**

Return the saved `{id, title, completed}`. Repeating the request sets the same desired state rather than flipping it again.

**Error Handling**

Return `401` without an authorized session, `404` for a missing or inaccessible task without confirming its ownership, and `422` for an invalid body. On save failure, retain the last confirmed display state, show an error, and allow retry. Refresh the list to reconcile an uncertain outcome when connectivity returns.

## 9. Data Architecture

### DATA-001 — Task

- **Purpose:** Persist a task ID, required title, completion status, and owner key. The owner key and task ID uniquely identify a task for reads and retry-safe writes.
- **System of Record:** Isolated company-managed PostgreSQL (`EXT-002`).
- **Classification:** Confidential.
- **Retention:** Delete live task records at pilot close unless an extension is approved. Encrypted backups expire under company policy. A restore must remain inaccessible until closed-pilot data is purged or otherwise made unavailable and that outcome is verified.
- **Key Relationships:** Each task belongs to one verified company account; one account can own multiple tasks. The identity provider is authoritative for account identity and pilot group membership.

### DATA-002 — App Session

- **Purpose:** Hold the server-side account binding, authorization result, and absolute expiry for an opaque session handle.
- **System of Record:** Company-managed PostgreSQL (`EXT-002`); PostgreSQL-backed sessions are a proposed implementation detail.
- **Classification:** Confidential (assumption; confirm in ARC-OQ-006).
- **Retention:** Sessions stop authorizing requests after sign-out or eight hours. Physical cleanup of expired session records and audit-log retention are TBD in ARC-OQ-006.
- **Key Relationships:** A session binds to one verified issuer/subject pair. Ending a session does not delete that account’s tasks.

### Data Migration

- **Required:** No.
- **Approach:** Initialize an empty pilot schema. Do not import tasks from notes, messages, or other tools.

## 10. Security Architecture

### ARD-SEC-001 — Pilot Access and Task Isolation

- **Related Requirements:** PRD-FR-001, PRD-NFR-001

The implementation must:

- Verify the OIDC signature, trusted issuer, audience, expiry, nonce, and callback state; require the configured pilot-group identifier in the verified claim. Reject a missing or unverifiable group claim by default.
- Use an opaque `Secure`, `HttpOnly`, `SameSite` app-session cookie. Invalidate the server-side session on sign-out, enforce absolute expiry, and protect state-changing requests against CSRF.
- Derive ownership from the validated session. Scope reads and updates by owner at the data-access boundary. Mark protected responses `Cache-Control: no-store` and clear client task state when the session ends.

The implementation must not:

- Trust client-supplied identity or ownership, expose task data to unauthorized callers, store identity tokens in browser storage, or emit credentials or task content to telemetry.

### ARD-SEC-002 — Confidential Data Protection and Closeout

- **Related Requirements:** PRD-NFR-001

The implementation must:

- Use separate environment secrets, managed encryption at rest, TLS, and database credentials scoped to the application’s isolated storage.
- When the pilot closes without an extension, disable pilot access, invalidate active sessions, delete live task data, and apply the restore safeguards in DATA-001 before serving restored data.

The implementation must not:

- Copy participant data into development or hosted test, or make deleted task data available through restored backups.

### Security Controls

- **Authentication:** Company OIDC and FastAPI-managed app sessions, as specified in ARD-SEC-001.
- **Authorization:** Verified pilot membership at session establishment and owner checks on every task operation.
- **Secrets Management:** Managed platform secret store with separate test and pilot credentials; no secrets in frontend assets or source.
- **Encryption:** Managed encryption at rest for PostgreSQL and backups; TLS for browser, identity-provider, and PostgreSQL connections.
- **Audit Logging:** Record sign-in outcomes, pilot-group denials, sign-outs, and task authorization denials. Omit task titles, contents, credentials, tokens, and session handles.
- **Dependency/CVE Scanning:** Enforced by BuildIQ's build checks
- **SBOM:** Not in scope for now

## 11. Reliability, Performance, and Scalability

### ARD-OPS-001 — Task API Latency

- **Target:** At least 95% of task list, create, and completion-update requests finish within 500 ms at 20 concurrent active users, excluding company sign-in.
- **Validation Method:** In hosted test, run a mixed authenticated workload against the application ingress with 20 concurrent active users. Measure request durations and report the overall result plus latency and error counts by operation. Confirm workload mix, task volumes, and test duration in ARC-OQ-007.

### ARD-OPS-002 — Pilot Task Service Availability

- **Target:** At least 99% of scheduled synthetic task checks succeed during agreed pilot support hours.
- **Validation Method:** Use platform monitoring to run an authorized list, create, update, and read-back sequence on synthetic data. Divide successful runs by scheduled runs in support hours; missing runs do not count as successes. Track identity-provider and task-operation failures separately for diagnosis. Confirm the support window, check cadence, and synthetic account and data plan in ARC-OQ-004.

### ARD-OPS-003 — Persistence Across App Restarts

- **Target:** Every confirmed task and completion state in the restart test remains available to its owner after an app restart and sign-in.
- **Validation Method:** Save tasks in hosted test, restart the app without resetting PostgreSQL, then compare the reloaded list to the saved state across supported desktop and mobile browsers.

## 12. Observability

- **Logging:** Send structured application and security audit events to platform logging. Include request correlation, operation, outcome, and sanitized error category.
- **Metrics:** Capture task request count, duration and error rate by operation, plus scheduled and successful synthetic runs. Do not use user or task identifiers as metric dimensions.
- **Tracing:** Correlate a request from the application ingress through FastAPI and its database or identity-provider calls using request IDs. Platform tracing capability is TBD in ARC-OQ-002.
- **Alerting:** Send failed synthetic-check and task API latency alerts through managed platform monitoring to the pilot application team. Confirm the support window and alert evaluation settings in ARC-OQ-004.
- **Sensitive Data Restrictions:** Exclude titles, request and response bodies containing task data, credentials, tokens, session handles, and OIDC callback query strings from telemetry. Collect the PRD’s paired pilot counts separately; task API metrics do not measure overlooked tasks.

## 13. Deployment Architecture

- **Environments:** Local development, separate hosted test, and hosted pilot. Keep hosted test and pilot data, credentials, and OIDC registrations isolated; use synthetic data outside the pilot.
- **Deployment Model:** One same-origin React and FastAPI application per hosted environment, connected over TLS to the appropriate isolated PostgreSQL datastore.
- **Configuration Management:** Configure the origin, OIDC issuer and client, designated group, session settings, database connection, and telemetry per environment. Keep secret values in the managed platform secret store.
- **Rollback:** Not in scope for now
- **Infrastructure as Code:** Not in scope for now

## 14. Testing Architecture

Required test levels:

- **Unit tests:** Exercise title validation, group-claim decisions, session expiry, and completion-state handling.
- **Integration tests:** Verify OIDC sign-in and denials, server-side sign-out, owner-scoped PostgreSQL queries, failed and ambiguous writes, replay behavior, and persistence after restart.
- **Contract tests:** Verify request and response schemas, validation errors, and unauthenticated or inaccessible-task responses for the documented routes.
- **End-to-end tests:** On company-supported desktop and mobile browsers, sign in, view the empty list, create tasks, display both states in one list, reverse completion, retry failed writes, sign out, and verify the saved list using the same account on another device.
- **Security tests:** Verify nonmembers and unauthenticated users cannot access task operations, a second authorized account cannot read or change the first account’s data, expired or signed-out sessions cannot be reused, telemetry omits confidential content, and restore handling does not re-expose deleted pilot tasks.
- **Performance tests, where applicable:** Validate ARD-OPS-001 under concurrent load and verify synthetic monitoring and alert delivery for ARD-OPS-002 before pilot use.

Minimum quality expectations:

- **Coverage Threshold:** Enforced by BuildIQ's build checks
- **Blocking Security Severity:** Enforced by BuildIQ's build checks
- **Required Build/Lint Checks:** Enforced by BuildIQ's build checks

## 15. Architecture Constraints

- ARC-CON-001 — The implementation must follow the mandated technology stack in Section 5: React for the frontend and FastAPI for the backend.
- ARC-CON-002 — Use existing company OIDC and restrict access to the designated pilot identity group. Expire app sessions after eight hours without extension for activity.
- ARC-CON-003 — Deliver only FEAT-001 and SPEC-001 with TASK-001 through TASK-004. No self-registration, sharing, task assignment, title editing, deletion by participants, task notes, due dates, reminders, or import.
- ARC-CON-004 — Use the company managed application platform and isolated company-managed PostgreSQL. Keep hosted test and pilot credentials and data separate.
- ARC-CON-005 — Treat task data as Confidential. Use the platform secret store, managed encryption at rest for database and backups, and TLS in transit. Delete live task data at pilot close without an approved extension and prevent backup restores from re-exposing it.
- ARC-CON-006 — No fixed deadline, spending cap, or additional policy requirement has been identified.

## 16. Risks and Trade-offs

| ID | Risk/Trade-off | Impact | Mitigation |
|---|---|---|---|
| ARC-RISK-001 | A group removal can occur while a valid app session is active. | Removed members may retain access until the session ends; stale provider claims could delay enforcement further. | Enforce the fixed expiry, require a fresh verified claim on new sign-in, and verify the provider’s claim freshness. |
| ARC-RISK-002 | A write commits but its response is lost. | The UI may temporarily show an older state, and a naive retry could duplicate or reverse a write. | Use stable create IDs, explicit completion values, and read-back reconciliation. |
| ARC-RISK-003 | A pre-close backup contains deleted pilot tasks. | A restore could re-expose confidential data. | Keep restored data inaccessible until closure safeguards have been applied and verified; let backups expire under company policy. |
| ARC-RISK-004 | Company SSO, hosting, or PostgreSQL becomes unavailable. | Participants may be blocked from sign-in or task operations. | Monitor sign-in and task failures separately, alert the pilot application team, and retain pending input or last confirmed state on write failures. |

## 17. Open Architecture Questions

Role-based follow-up assignments below are proposed (assumption); named owners and dates have not been confirmed.

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| ARC-OQ-001 | Confirm the identity provider contact, issuer, client registration, callback origins, group claim and stable group identifier, and claim freshness after group removal. | Company identity service owner | Open | TBD |
| ARC-OQ-002 | Confirm the managed platform and database contacts, supported PostgreSQL version, deployment configuration, tracing capabilities, backup expiry policy, and restore safeguards. | Company platform and database service owners | Open | TBD |
| ARC-OQ-003 | Confirm repository paths for the React UI, FastAPI identity module, and FastAPI task module. | Pilot application team | Open | TBD |
| ARC-OQ-004 | Confirm support hours, synthetic check cadence, approved synthetic identity and data cleanup, and alert thresholds and destination within platform monitoring. | Pilot application team | Open | TBD |
| ARC-OQ-005 | Confirm the specific company-supported desktop and mobile browser/device combinations for end-to-end verification. | Pilot application team | Open | TBD |
| ARC-OQ-006 | Confirm the retention and access policy for audit logs, the classification and cleanup policy for session records, and who approves and verifies data closeout or a pilot extension. | Company data owner and pilot application team | Open | TBD |
| ARC-OQ-007 | Confirm the representative workload mix, task volumes, and run duration for the agreed 20-user latency test. | Pilot application team | Open | TBD |

## 18. Feature Mapping

| Feature | Relevant Components | Decision IDs | Interface IDs | Security IDs |
|---|---|---|---|---|
| FEAT-001 | COMP-001, COMP-002, COMP-003 | ARD-DEC-001, ARD-DEC-002, ARD-DEC-003, ARD-DEC-004 | ARD-API-001, ARD-API-002, ARD-API-003 | ARD-SEC-001, ARD-SEC-002 |

**SPEC-001 — Four implementation tasks**

| Task | Architecture Scope | Requirements |
|---|---|---|
| TASK-001 — Set up pilot access | Integrate OIDC, enforce group eligibility, and implement session expiry and sign-out through ARD-API-001. | PRD-FR-001, PRD-NFR-001 |
| TASK-002 — Add and save tasks | Implement validated, owner-bound creates and retry without title re-entry through the create operation in ARD-API-002. | PRD-FR-002, PRD-NFR-001 |
| TASK-003 — Display the private list | Implement owner-scoped listing through ARD-API-002; verify the empty state, both completion states in one list, and cross-device reads. | PRD-FR-003, PRD-NFR-001 |
| TASK-004 — Save completion changes | Implement both status transitions, retry and read-back reconciliation, and owner isolation through ARD-API-003. | PRD-FR-004, PRD-NFR-001 |