output "bucket_name" {
  description = "Name of the assets bucket."
  value       = aws_s3_bucket.assets.bucket
}

output "table_name" {
  description = "Name of the DynamoDB items table."
  value       = aws_dynamodb_table.items.name
}

output "queue_url" {
  description = "URL of the jobs SQS queue."
  value       = aws_sqs_queue.jobs.url
}

output "localstack_endpoint" {
  description = "Endpoint used by the provider."
  value       = var.localstack_endpoint
}
