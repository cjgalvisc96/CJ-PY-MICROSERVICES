# The whole lab's AWS footprint, applied against floci (`task tf:apply`).
# Nothing here is floci-specific except the provider block: point it at a real account and
# the same modules create real resources.

provider "aws" {
  region     = var.region
  access_key = "test"
  secret_key = "test"

  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  skip_region_validation      = true

  endpoints {
    dynamodb    = var.floci_endpoint
    ec2         = var.floci_endpoint
    ecr         = var.floci_endpoint
    eks         = var.floci_endpoint
    eventbridge = var.floci_endpoint
    iam         = var.floci_endpoint
    sqs         = var.floci_endpoint
    sts         = var.floci_endpoint
  }

  default_tags {
    tags = {
      project    = "shop"
      managed-by = "terraform"
      stack      = "local"
    }
  }
}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

module "eks" {
  source = "../modules/eks-cluster"

  name               = var.cluster_name
  subnet_ids         = slice(sort(data.aws_subnets.default.ids), 0, 2)
  node_instance_type = var.node_instance_type
}

# One repository per deployable; the cluster pulls them through floci's ECR mirror.
resource "aws_ecr_repository" "service" {
  for_each = toset(var.images)

  name                 = "shop/${each.value}"
  image_tag_mutability = "IMMUTABLE" # a tag is a release: never rebuilt in place
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

module "environment" {
  source   = "../modules/environment"
  for_each = toset(var.environments)

  environment = each.value
  seed_stock  = var.seed_stock
}
