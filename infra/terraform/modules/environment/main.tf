# Everything one environment (dev | prod) of the shop owns in AWS: its event bus with the
# service subscriptions, and one DynamoDB table set per service (database-per-service).

locals {
  prefix = "shop-${var.environment}"

  # table key => hash key. A service only ever touches the tables that carry its name.
  tables = {
    orders                 = "order_id"
    payments               = "order_id"
    inventory-stock        = "sku"
    inventory-reservations = "order_id"
  }
}

module "event_bus" {
  source   = "../event-bus"
  bus_name = local.prefix

  subscriptions = {
    payments-order-events = {
      description  = "payments charges every placed order"
      sources      = ["shop.orders"]
      detail_types = ["OrderPlaced"]
    }
    orders-payment-events = {
      description  = "orders settles on the payment outcome"
      sources      = ["shop.payments"]
      detail_types = ["PaymentAuthorized", "PaymentDeclined"]
    }
    inventory-order-events = {
      description  = "inventory releases the stock of rejected orders"
      sources      = ["shop.orders"]
      detail_types = ["OrderRejected"]
    }
  }
}

resource "aws_dynamodb_table" "this" {
  for_each = local.tables

  name         = "${local.prefix}-${each.key}"
  billing_mode = "PAY_PER_REQUEST" # no idle cost; right default for spiky, low-volume tables
  hash_key     = each.value

  attribute {
    name = each.value
    type = "S"
  }

  point_in_time_recovery {
    enabled = var.environment == "prod"
  }
}

# Catalogue seed so a fresh environment can take orders (and the CUJ prober can run).
resource "aws_dynamodb_table_item" "stock" {
  for_each = var.seed_stock

  table_name = aws_dynamodb_table.this["inventory-stock"].name
  hash_key   = "sku"

  item = jsonencode({
    sku       = { S = each.key }
    available = { N = tostring(each.value) }
    reserved  = { N = "0" }
    version   = { N = "0" }
  })

  lifecycle {
    ignore_changes = [item] # stock levels belong to the inventory service after creation
  }
}
