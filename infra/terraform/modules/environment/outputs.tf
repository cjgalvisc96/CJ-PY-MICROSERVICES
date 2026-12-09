output "bus_name" {
  value = module.event_bus.bus_name
}

output "queue_names" {
  value = module.event_bus.queue_names
}

output "table_names" {
  value = { for key, table in aws_dynamodb_table.this : key => table.name }
}
