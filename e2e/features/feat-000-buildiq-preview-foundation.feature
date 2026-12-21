Feature: FEAT-000 BuildIQ Preview Foundation
  Local preview sign-in protects provisioned access while keeping bootstrap credentials out of the page and test data.

  @FEAT-000 @FAC-001
  Scenario: Provisioned sign-in opens the signed-in app without advertised credentials
    Given a provisioned local preview is ready for sign-in
    And the sign-in form is unfilled
    And no credentials are advertised in the generated application
    When the user enters the provisioned credentials from runtime preview configuration
    Then the signed-in application opens

  @FEAT-000 @FAC-002
  Scenario: Failed password can be retried with provisioned credentials
    Given a provisioned local preview is ready for sign-in
    When the user enters an incorrect password attempt
    Then the user remains signed out with a retryable error
    When the user retries with the provisioned credentials from runtime preview configuration
    Then the signed-in application opens
