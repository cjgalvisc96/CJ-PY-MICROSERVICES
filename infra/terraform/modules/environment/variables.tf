variable "environment" {
  description = "Environment name (dev | prod)."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment must be dev or prod."
  }
}

variable "seed_stock" {
  description = "SKU => initial available units."
  type        = map(number)
  default     = {}
}
