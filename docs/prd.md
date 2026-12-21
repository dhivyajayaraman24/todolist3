# Product Requirements Document (PRD)

## Document Metadata

- **Product/Application:** Simple To-Do List
- **Version:** 1.0

---

## 1. Executive Summary

Give employees on one pilot team a private to-do list they can open with company single sign-on (SSO). Participants can add and view tasks and mark them complete or incomplete. The release contains one feature, one implementation specification, and four delivery tasks.

## 2. Problem Statement

Pilot team employees at a mid-market company track tasks across notes and messages, where they can be overlooked. Team members have reported examples, but there is no measured baseline. The pilot tests whether a single place to track tasks helps employees forget fewer of them.

## 3. Product Vision

Employees have one private list where they can quickly capture what they intend to do and see what is still incomplete, even when switching between supported browsers or devices.

## 4. Goals and Success Measures

### 4.1 Goals

- Give pilot participants one place to record tasks and track completion.
- Reduce overlooked tasks among pilot participants.

### 4.2 Success Measures

| ID | Measure | Baseline | Target | Measurement Method |
|---|---|---:|---:|---|
| KPI-001 | Total self-reported overlooked tasks among participants who report both weeks | Not yet measured; collect during one week before launch | Lower total during one comparable pilot week for the same participants | Ask participants to count tasks they intended to do that week but forgot to do. Exclude deliberately deferred work. Compare totals only for participants who report both weeks. |

## 5. Scope

### 5.1 In Scope

- Company SSO restricted to a designated pilot identity group, with in-app sign-out.
- A private, saved list per participant: add title-only tasks, view tasks, and mark tasks complete or incomplete.

### 5.2 Out of Scope

- Access for employees outside the pilot group or external users; self-registration; shared lists and task assignment.
- Title editing, task deletion, notes, due dates, reminders, and importing tasks from existing tools.

## 6. Personas and Users

### PERSONA-001 — Pilot Team Employee

- **Description:** Employee on the designated pilot team who signs in with a company account.
- **Primary Need:** Capture personal tasks and see what remains incomplete.
- **Key Pain Point:** Tasks scattered across notes and messages get forgotten.

## 7. Assumptions and Dependencies

### Assumptions

- ASM-001 — Both measurement weeks will include participants who submit a count for each week (assumption).

### Dependencies

- DEP-001 — The existing company identity provider and a designated identity group for pilot access.
- DEP-002 — Account-linked storage that makes saved tasks and completion status available across supported browsers and devices.

## 8. Functional Requirements

### PRD-FR-001 — Sign In and Sign Out

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall grant access through existing company SSO only to members of the designated pilot identity group and provide an in-app sign-out action that ends the app session.

**Business Rationale**

Participants use their existing company accounts, and access stays limited to the pilot team.

**Acceptance Criteria**

1. A company account in the pilot identity group reaches its own list after successful SSO; a company account outside the group is denied access.
2. If sign-in fails or is canceled, no task data is shown and the user can try again.
3. After sign-out, reopening a protected page does not show task data until the app establishes a new authorized session.

---

### PRD-FR-002 — Add a Task

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let a signed-in participant add a task using only a required title.

**Acceptance Criteria**

1. Submitting a nonblank title creates a task in the participant’s list, marked incomplete. Submitting an empty or whitespace-only title creates no task and displays a validation message.
2. If saving fails, the app displays an error, leaves the saved list unchanged, and lets the participant retry without retyping the title.

### PRD-FR-003 — View Saved Tasks

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall show the participant’s saved tasks in one list, with complete and incomplete states clearly distinguished.

**Acceptance Criteria**

1. An account with no saved tasks sees an empty list; an account with both complete and incomplete tasks sees both in the same list with distinguishable statuses.
2. Signing in with the same account from another supported browser or device shows the saved tasks and their last saved statuses.

### PRD-FR-004 — Change Task Completion

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let participants mark their own tasks complete or incomplete and save each change.

**Acceptance Criteria**

1. A participant can mark an incomplete task complete and a complete task incomplete; each successfully saved change is still visible after signing out and back in.
2. If saving a status change fails, the app displays an error, shows the last saved status, and lets the participant retry.

## 9. Non-Functional Requirements

### PRD-NFR-001 — Private Task Access

- **Category:** Security
- **Priority:** Must

**Requirement**

The system shall enforce task ownership on every task read and completion update. Users without an authorized app session shall not be able to read or modify task data.

**Acceptance Criteria**

1. With two authorized pilot accounts, the second account cannot read or change a task owned by the first, including through a direct request for that task. The first account’s saved task remains unchanged.
2. Requests made without an authorized app session cannot list, read, create, or update tasks.

## 10. User Journeys

### JOURNEY-001 — Capture and Complete a Task

1. A pilot employee signs in with company SSO and opens their private list.
2. They enter a title and save it. The task appears as incomplete.
3. They mark it complete. It remains in the same list and can be marked incomplete again.
4. They sign out and later sign in on another supported device with the same account. The task and its last saved status are visible.

**Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-NFR-001

## 11. Feature Breakdown

### FEAT-001 — Private To-Do List With Company Login

- **Summary:** Give pilot employees company sign-in and one private, persistent list for title-only tasks.
- **Priority:** Must
- **Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-NFR-001
- **Single Specification — SPEC-001:** An authorized participant can sign in, add a task, see its saved status, change it in either direction, and sign out. Implement and verify this flow in exactly four tasks:
  1. **TASK-001 — Set up pilot access:** Integrate company SSO, enforce identity-group access, and add in-app sign-out. Covers PRD-FR-001 and the session checks in PRD-NFR-001.
  2. **TASK-002 — Add and save tasks:** Validate the title, save a new incomplete task to its owner’s account, and retain the entered title if saving fails. Covers PRD-FR-002.
  3. **TASK-003 — Display the private list:** Show the empty state or saved tasks with clear completion statuses across supported devices, and verify that other accounts cannot read those tasks. Covers PRD-FR-003 and the read checks in PRD-NFR-001.
  4. **TASK-004 — Save completion changes:** Support both status transitions, preserve the last saved status on failure, allow retries, and verify that other accounts cannot change those tasks. Covers PRD-FR-004 and the update checks in PRD-NFR-001.

## 12. Constraints

- CON-001 — Deliver one feature with one specification and four implementation tasks.
- CON-002 — Use existing company SSO and limit launch access to the designated pilot identity group.
- CON-003 — No fixed deadline, spending cap, or additional policy requirement has been identified.

## 13. Risks

| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| RISK-001 | Unpaired or inconsistent self-reports make it hard to tell whether overlooked tasks decreased. | High: pilot outcome may be inconclusive | Medium (assumption) | Use the same definition in both comparable weeks and compare only paired reports. If there are no paired reports, report the result as inconclusive. |

## 14. Open Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| OQ-001 | Which browsers and devices will be supported and verified for the pilot? | Unassigned | Open | TBD |
| OQ-002 | Who will collect the pilot counts, which weeks will be compared, and who will handle participant questions? | Unassigned | Open | TBD |

## 15. Release and Rollout Considerations

- **Target Release:** Initial pilot; no fixed launch date identified.
- **Rollout Approach:** Collect the pre-launch baseline, enable access for the designated pilot identity group, and collect a second count during a comparable pilot week.
- **Migration Considerations:** No import or migration of existing tasks is in scope.
- **Training/Support Considerations:** Pilot instructions need to cover sign-in and what counts as an overlooked task; support ownership is open in OQ-002.

## 16. Definition of Product Success

The product is successful when:

- Participants who report both weeks record fewer overlooked tasks in total during the pilot week than during the pre-launch week.
- All Must-priority requirements are accepted.
- Required quality, security, and compliance outcomes are evidenced, including verified pilot-only access and private task ownership.