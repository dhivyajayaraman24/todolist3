Feature: FEAT-001 Private To-Do List With Company Login
  Company sign-in protects each participant's private task list while preserving saved task changes across authorized sessions.

  @FEAT-001 @FAC-001
  Scenario: Pilot participant signs in and opens My tasks
    Given a pilot participant is on the welcome view
    When the participant starts company sign-in through the app
    And company sign-in confirms the participant is in the pilot
    Then My tasks opens for that participant
    And the saved tasks for that participant are shown

  @FEAT-001 @FAC-001
  Scenario: Employee outside the pilot is denied and can try again
    Given an employee outside the pilot is on the welcome view
    When the employee starts company sign-in through the app
    And company sign-in confirms the employee is not in the pilot
    Then the welcome view explains that access is limited to pilot participants
    And the employee can start company sign-in again

  @FEAT-001 @FAC-002
  Scenario: Canceled company sign-in returns to a retryable welcome view
    Given a person is on the welcome view
    When the person starts company sign-in through the app
    And the company sign-in is canceled before approval
    Then the welcome view explains that sign-in was canceled
    And the person can retry company sign-in

  @FEAT-001 @FAC-002
  Scenario: Provider failure returns to a retryable welcome view
    Given a person is on the welcome view
    When the person starts company sign-in through the app
    And the company sign-in provider cannot complete the request
    Then the welcome view explains that sign-in could not be completed
    And the person can retry company sign-in

  @FEAT-001 @FAC-003
  Scenario: Signing out protects the task list until another authorized sign-in
    Given a pilot participant is signed in and viewing My tasks
    When the participant signs out
    Then the welcome view is shown
    When the participant reopens My tasks without signing in again
    Then the task list is not shown
    When the participant signs in through company sign-in again
    Then My tasks opens for that participant

  @FEAT-001 @FAC-004
  Scenario: Valid title adds one incomplete task
    Given a pilot participant is signed in with a saved task list
    When the participant submits a new task title
    Then one new incomplete task is added to the saved tasks list

  @FEAT-001 @FAC-004
  Scenario: Empty and whitespace-only titles are rejected without adding tasks
    Given a pilot participant is signed in with a saved task list
    When the participant submits an empty task title
    Then the form shows "Enter a task title."
    And no task is added
    When the participant submits a title containing only spaces
    Then the form shows "Enter a task title."
    And no task is added

  @FEAT-001 @FAC-005
  Scenario: Failed task creation keeps the draft and retry saves one task
    Given a pilot participant is signed in with a saved task list
    And a new task title has been entered
    When saving the new task fails
    Then the form shows that the task could not be saved
    And the entered title remains in the form
    And the confirmed saved tasks list is unchanged
    When the participant retries saving the task
    Then one new incomplete task is added without retyping the title

  @FEAT-001 @FAC-006
  Scenario: Empty task list shows the no tasks message
    Given a pilot participant with no saved tasks is signed in
    When My tasks opens
    Then the saved tasks area says "No tasks yet"

  @FEAT-001 @FAC-006
  Scenario: Populated task list shows complete and incomplete labels together
    Given a pilot participant with complete and incomplete saved tasks is signed in
    When My tasks opens
    Then the Saved tasks list shows each saved task
    And complete tasks are labeled complete
    And incomplete tasks are labeled incomplete

  @FEAT-001 @FAC-007
  Scenario: Same account sees saved tasks in another supported browser session
    Given a pilot participant has saved tasks in a supported desktop browser session
    When the same participant signs in from another supported desktop browser session
    Then the same saved tasks are shown there
    And their last saved completion statuses are unchanged

  @FEAT-001 @FAC-008
  Scenario: Completion remains saved after a new sign-in
    Given a pilot participant is signed in with an incomplete saved task
    When the participant marks the task complete
    Then the task is shown as complete
    When the participant signs out and signs in again
    Then the task is still shown as complete

  @FEAT-001 @FAC-008
  Scenario: Reopening remains saved after a new sign-in
    Given a pilot participant is signed in with a complete saved task
    When the participant marks the task incomplete
    Then the task is shown as incomplete
    When the participant signs out and signs in again
    Then the task is still shown as incomplete

  @FEAT-001 @FAC-009
  Scenario: Failed completion save keeps last saved status and retry persists the change
    Given a pilot participant is signed in with an incomplete saved task
    When the participant marks the task complete and saving the change fails
    Then the task shows that the completion change could not be saved
    And the task remains shown with its last saved incomplete status
    When the participant retries marking the task complete
    Then the task is saved and shown as complete
