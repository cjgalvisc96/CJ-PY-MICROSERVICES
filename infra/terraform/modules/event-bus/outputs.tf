output "bus_name" {
  value = aws_cloudwatch_event_bus.this.name
}

output "bus_arn" {
  value = aws_cloudwatch_event_bus.this.arn
}

output "queue_names" {
  description = "Subscription key => queue name."
  value       = { for key, queue in aws_sqs_queue.this : key => queue.name }
}

output "queue_arns" {
  description = "Subscription key => queue ARN."
  value       = { for key, queue in aws_sqs_queue.this : key => queue.arn }
}
