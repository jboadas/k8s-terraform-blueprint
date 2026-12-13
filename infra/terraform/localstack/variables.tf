variable "aws_region" {
  description = "AWS region used by the provider and LocalStack."
  type        = string
  default     = "us-east-1"
}

variable "localstack_endpoint" {
  description = "Base URL of the LocalStack edge endpoint."
  type        = string
  default     = "http://localhost:4566"
}

variable "name_prefix" {
  description = "Prefix for bucket, table and queue names."
  type        = string
  default     = "blueprint"
}

variable "environment" {
  description = "Environment suffix for resource names."
  type        = string
  default     = "local"
}
