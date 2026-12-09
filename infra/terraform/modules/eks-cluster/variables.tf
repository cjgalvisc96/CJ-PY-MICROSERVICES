variable "name" {
  description = "Cluster name."
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version; null takes the provider default."
  type        = string
  default     = null
}

variable "subnet_ids" {
  description = "Subnets for the control plane ENIs and the node group."
  type        = list(string)
}

variable "node_instance_type" {
  description = "Instance type of the managed node group."
  type        = string
}

variable "node_count" {
  description = "Fixed node count (the lab does not autoscale)."
  type        = number
  default     = 1
}
