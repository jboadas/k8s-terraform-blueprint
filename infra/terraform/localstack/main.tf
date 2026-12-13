resource "aws_s3_bucket" "assets" {
  bucket        = "${var.name_prefix}-${var.environment}-assets"
  force_destroy = true

  tags = {
    Project     = "k8s-terraform-blueprint"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_dynamodb_table" "items" {
  name         = "${var.name_prefix}-${var.environment}-items"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  tags = {
    Project     = "k8s-terraform-blueprint"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_sqs_queue" "jobs" {
  name                       = "${var.name_prefix}-${var.environment}-jobs"
  visibility_timeout_seconds = 30
  message_retention_seconds  = 3600

  tags = {
    Project     = "k8s-terraform-blueprint"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
