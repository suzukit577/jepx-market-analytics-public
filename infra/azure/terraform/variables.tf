variable "subscription_id" {
  description = "Azure subscription ID used for the personal development environment"
  type        = string
  sensitive   = true
}

variable "location" {
  description = "Azure region that supports the required Databricks features"
  type        = string
  default     = "japaneast"
}

variable "environment" {
  description = "Short environment name used in resource names and tags"
  type        = string
  default     = "dev"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,10}$", var.environment))
    error_message = "environment must be a short lowercase Azure name component."
  }
}

variable "project_name" {
  description = "Resource-name prefix"
  type        = string
  default     = "jepx-market-analytics"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.project_name))
    error_message = "project_name must use lowercase letters, digits, and hyphens."
  }
}

variable "catalog_name" {
  description = "Unity Catalog catalog for the medallion layers"
  type        = string
  default     = "jepx_market_analytics_dev"

  validation {
    condition     = can(regex("^[A-Za-z_][A-Za-z0-9_]{0,127}$", var.catalog_name))
    error_message = "catalog_name must be a simple Unity Catalog identifier."
  }
}

variable "tags" {
  description = "Additional Azure resource tags"
  type        = map(string)
  default     = {}
}

variable "monthly_budget_amount" {
  description = "Optional monthly Azure budget amount in the subscription billing currency"
  type        = number
  default     = null

  validation {
    condition     = var.monthly_budget_amount == null || var.monthly_budget_amount > 0
    error_message = "monthly_budget_amount must be positive when supplied."
  }
}

variable "budget_start_date" {
  description = "Budget start in RFC3339 form and at the start of a month"
  type        = string
  default     = null
}

variable "budget_contact_emails" {
  description = "Email recipients for the optional Azure budget alert"
  type        = list(string)
  default     = []
}
