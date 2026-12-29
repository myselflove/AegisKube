mock_provider "aws" {}

run "offline" {
  command = plan
  assert {
    condition     = length(module.lab) == 0
    error_message = "The default plan must never enable the paid lab."
  }
}

run "opt_in" {
  command = plan
  variables {
    enable_billable_lab = true
    account_id          = "123456789012"
    operator_cidr       = "192.0.2.1/32"
    github_provider_arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
    github_subject      = "repo:myselflove@104718710/AegisKube@1501589724:environment:aws-release"
  }
  assert {
    condition     = length(module.lab) == 1 && length(module.lab[0].handoff.publisher_arns) == 1
    error_message = "The mock lab must contain a GitHub publisher by default."
  }
}
