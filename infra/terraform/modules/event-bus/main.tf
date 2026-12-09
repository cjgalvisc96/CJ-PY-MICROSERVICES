# The EventBridge template: one custom bus and, per subscription, the whole delivery chain
#
#   bus --rule(source + detail-type)--> SQS queue --maxReceiveCount--> DLQ
#
# A consumer only ever sees its own queue; a publisher only ever sees the bus. Adding a
# consumer is one more entry in `subscriptions`, with no change to any publisher.

resource "aws_cloudwatch_event_bus" "this" {
  name = var.bus_name
}

resource "aws_sqs_queue" "dlq" {
  for_each = var.subscriptions

  name                      = "${var.bus_name}-${each.key}-dlq"
  message_retention_seconds = 1209600 # 14 days: time to notice, fix and redrive
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "this" {
  for_each = var.subscriptions

  name                       = "${var.bus_name}-${each.key}"
  visibility_timeout_seconds = each.value.visibility_timeout_seconds
  receive_wait_time_seconds  = 10
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq[each.key].arn
    maxReceiveCount     = each.value.max_receive_count
  })
}

resource "aws_cloudwatch_event_rule" "this" {
  for_each = var.subscriptions

  name           = "${var.bus_name}-${each.key}"
  description    = each.value.description
  event_bus_name = aws_cloudwatch_event_bus.this.name

  event_pattern = jsonencode({
    source      = each.value.sources
    detail-type = each.value.detail_types
  })
}

resource "aws_cloudwatch_event_target" "this" {
  for_each = var.subscriptions

  rule           = aws_cloudwatch_event_rule.this[each.key].name
  event_bus_name = aws_cloudwatch_event_bus.this.name
  arn            = aws_sqs_queue.this[each.key].arn

  # Events EventBridge itself cannot deliver (as opposed to ones the consumer fails on).
  dead_letter_config {
    arn = aws_sqs_queue.dlq[each.key].arn
  }

  retry_policy {
    maximum_event_age_in_seconds = 3600
    maximum_retry_attempts       = 10
  }
}

# Only this bus' rule may write to the queue (and its DLQ).
data "aws_iam_policy_document" "queue" {
  for_each = var.subscriptions

  statement {
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.this[each.key].arn, aws_sqs_queue.dlq[each.key].arn]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_cloudwatch_event_rule.this[each.key].arn]
    }
  }
}

resource "aws_sqs_queue_policy" "this" {
  for_each = var.subscriptions

  queue_url = aws_sqs_queue.this[each.key].id
  policy    = data.aws_iam_policy_document.queue[each.key].json
}

resource "aws_sqs_queue_policy" "dlq" {
  for_each = var.subscriptions

  queue_url = aws_sqs_queue.dlq[each.key].id
  policy    = data.aws_iam_policy_document.queue[each.key].json
}
