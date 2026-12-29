variable "github_provider_arn" {
  type = string
}

variable "github_subject" {
  type = string
  validation {
    condition = contains([
      "repo:myselflove/AegisKube:environment:aws-release",
      "repo:myselflove@104718710/AegisKube@1501589724:environment:aws-release"
    ], var.github_subject)
    error_message = "Use the verified subject for the protected aws-release environment in myselflove/AegisKube."
  }
}

variable "gitlab_provider_arn" {
  type = string
}

variable "gitlab_project" {
  type = string
}

resource "aws_ecr_repository" "app" {
  name                 = "aegiskube"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration {
    scan_on_push = true
  }
}

locals {
  issuers = merge({
    "token.actions.githubusercontent.com" = {
      arn     = var.github_provider_arn
      subject = var.github_subject
    }
    }, var.gitlab_project == "" ? {} : {
    "gitlab.com" = {
      arn     = var.gitlab_provider_arn
      subject = "project_path:${var.gitlab_project}:ref_type:branch:ref:main"
    }
  })
}

resource "aws_iam_role" "publisher" {
  for_each = local.issuers
  name     = "${local.name}-${split(".", each.key)[0]}-publisher"
  lifecycle {
    precondition {
      condition     = each.value.arn == "arn:aws:iam::${var.account_id}:oidc-provider/${each.key}"
      error_message = "Use the existing OIDC provider ARN from the target account."
    }
  }
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = each.value.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "${each.key}:aud" = "sts.amazonaws.com"
          "${each.key}:sub" = each.value.subject
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "publish" {
  for_each = aws_iam_role.publisher
  role     = each.value.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
      {
        Effect   = "Allow"
        Resource = aws_ecr_repository.app.arn
        Action = [
          "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload",
          "ecr:PutImage", "ecr:DescribeImages", "ecr:ListImages"
        ]
      }
    ]
  })
}

output "handoff" {
  value = {
    cluster        = aws_eks_cluster.lab.name
    repository     = aws_ecr_repository.app.repository_url
    publisher_arns = { for key, role in aws_iam_role.publisher : key => role.arn }
    demo_secret    = aws_secretsmanager_secret.demo.name
  }
}
