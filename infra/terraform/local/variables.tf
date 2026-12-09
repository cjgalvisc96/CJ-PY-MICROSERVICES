variable "floci_endpoint" {
  description = "floci (local AWS emulator) endpoint as seen from the host running Terraform."
  type        = string
  default     = "http://localhost:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "cluster_name" {
  description = "EKS cluster name; floci names the node container floci-aws-eks-<name>."
  type        = string
  default     = "shop"
}

variable "node_instance_type" {
  description = "Node group instance type (floci sizes the k3s node from FLOCI_SERVICES_EKS_NODE_INSTANCE_TYPE)."
  type        = string
  default     = "m7i.2xlarge"
}

variable "environments" {
  description = "Environments hosted on the cluster, one namespace (shop-<env>) each."
  type        = list(string)
  default     = ["dev", "prod"]
}

variable "images" {
  description = "Deployables that get an ECR repository."
  type        = list(string)
  default     = ["orders", "inventory", "payments", "cuj", "docs"]
}

variable "seed_stock" {
  description = "SKU => initial stock, per environment."
  type        = map(number)
  default = {
    "SKU-COFFEE" = 1000000000
    "SKU-TEA"    = 500
    "SKU-RARE"   = 0
  }
}
