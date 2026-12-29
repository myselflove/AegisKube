resource "aws_iam_role" "eks" {
  for_each = { control = "eks", node = "ec2" }
  name     = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "${each.value}.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "eks" {
  for_each = {
    AmazonEKSClusterPolicy             = "control"
    AmazonEKSWorkerNodePolicy          = "node"
    AmazonEKS_CNI_Policy               = "node"
    AmazonEC2ContainerRegistryPullOnly = "node"
  }
  role       = aws_iam_role.eks[each.value].name
  policy_arn = "arn:aws:iam::aws:policy/${each.key}"
}

resource "aws_eks_cluster" "lab" {
  name     = local.name
  role_arn = aws_iam_role.eks["control"].arn
  access_config {
    authentication_mode                         = "API"
    bootstrap_cluster_creator_admin_permissions = true
  }
  upgrade_policy {
    support_type = "STANDARD"
  }
  vpc_config {
    subnet_ids              = values(aws_subnet.lab)[*].id
    endpoint_private_access = true
    endpoint_public_access  = true
    public_access_cidrs     = [var.operator_cidr]
  }
  depends_on = [aws_iam_role_policy_attachment.eks, aws_route_table_association.lab]
}

resource "aws_eks_node_group" "pool" {
  for_each        = toset(["system", "monitoring"])
  cluster_name    = aws_eks_cluster.lab.name
  node_group_name = each.key
  node_role_arn   = aws_iam_role.eks["node"].arn
  subnet_ids      = values(aws_subnet.lab)[*].id
  instance_types  = ["t3.medium"]
  capacity_type   = "ON_DEMAND"
  labels          = { workload = each.key == "monitoring" ? "observability" : "application" }
  scaling_config {
    desired_size = 1
    min_size     = 1
    max_size     = 1
  }
  dynamic "taint" {
    for_each = each.key == "monitoring" ? [1] : []
    content {
      key    = "workload"
      value  = "observability"
      effect = "NO_SCHEDULE"
    }
  }
}

resource "aws_eks_addon" "identity" {
  cluster_name = aws_eks_cluster.lab.name
  addon_name   = "eks-pod-identity-agent"
  depends_on   = [aws_eks_node_group.pool]
}

resource "aws_eks_addon" "cni" {
  cluster_name                = aws_eks_cluster.lab.name
  addon_name                  = "vpc-cni"
  resolve_conflicts_on_create = "OVERWRITE"
  configuration_values        = jsonencode({ enableNetworkPolicy = "true" })
}

resource "aws_secretsmanager_secret" "demo" {
  name_prefix             = "${local.name}/demo-"
  recovery_window_in_days = 7
}

# Secret content is supplied separately and never enters Terraform state.
resource "aws_iam_role" "workload" {
  name = "${local.name}-workload"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "pods.eks.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession"]
      Condition = {
        StringEquals = {
          "aws:RequestTag/kubernetes-namespace"       = "dev"
          "aws:RequestTag/kubernetes-service-account" = "portfolio-app-sa"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "secret" {
  role = aws_iam_role.workload.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
      Resource = aws_secretsmanager_secret.demo.arn
    }]
  })
}

resource "aws_eks_pod_identity_association" "app" {
  cluster_name    = aws_eks_cluster.lab.name
  namespace       = "dev"
  service_account = "portfolio-app-sa"
  role_arn        = aws_iam_role.workload.arn
  depends_on      = [aws_eks_addon.identity]
}
