terraform {
  required_version = ">= 1.10.0, < 2.0.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "enable_billable_lab" {
  type        = bool
  default     = false
  description = "Explicitly enable billable AWS infrastructure. Leave false for the portfolio demo."
}

variable "account_id" {
  type    = string
  default = ""
}

variable "operator_cidr" {
  type        = string
  default     = ""
  description = "Operator public IPv4 address with /32 suffix, for the Kubernetes API only."
}

variable "github_subject" {
  type        = string
  default     = ""
  description = "Verified GitHub OIDC subject for this repository's protected aws-release environment."
}

variable "github_provider_arn" {
  type        = string
  default     = ""
  description = "Existing GitHub Actions OIDC provider in this AWS account."
}

variable "gitlab_provider_arn" {
  type    = string
  default = ""
}

variable "gitlab_project" {
  type        = string
  default     = ""
  description = "Optional GitLab path for a protected main branch, for example group/project."
}

provider "aws" {
  region                      = "ap-south-1"
  allowed_account_ids         = var.enable_billable_lab ? [var.account_id] : null
  skip_credentials_validation = !var.enable_billable_lab
  skip_requesting_account_id  = !var.enable_billable_lab
  skip_metadata_api_check     = !var.enable_billable_lab
  skip_region_validation      = !var.enable_billable_lab
  access_key                  = var.enable_billable_lab ? null : "local-validation"
  secret_key                  = var.enable_billable_lab ? null : "local-validation"
  default_tags {
    tags = { Project = "AegisKube", Environment = "interview-lab" }
  }
}

module "lab" {
  source              = "./modules/lab"
  count               = var.enable_billable_lab ? 1 : 0
  account_id          = var.account_id
  operator_cidr       = var.operator_cidr
  github_subject      = var.github_subject
  github_provider_arn = var.github_provider_arn
  gitlab_provider_arn = var.gitlab_provider_arn
  gitlab_project      = var.gitlab_project
}

output "lab" {
  value = one(module.lab[*].handoff)
}
