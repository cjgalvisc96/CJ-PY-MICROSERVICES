variable "bus_name" {
  description = "Custom event bus name; also the prefix of every queue and rule."
  type        = string
}

variable "subscriptions" {
  description = <<-EOT
    Consumer subscriptions, keyed by "<consumer>-<topic>". Each one gets a rule, a queue named
    "<bus_name>-<key>" and a DLQ.
  EOT
  type = map(object({
    description                = string
    sources                    = list(string)
    detail_types               = list(string)
    max_receive_count          = optional(number, 3)
    visibility_timeout_seconds = optional(number, 30)
  }))
}
