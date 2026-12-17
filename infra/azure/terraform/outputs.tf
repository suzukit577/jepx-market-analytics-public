output "resource_group_name" {
  description = "Azure resource group created for this environment"
  value       = azurerm_resource_group.analytics.name
}

output "databricks_workspace_url" {
  description = "Azure Databricks workspace URL"
  value       = "https://${azurerm_databricks_workspace.analytics.workspace_url}"
}

output "unity_catalog_name" {
  description = "Unity Catalog catalog used by the bundle"
  value       = databricks_catalog.analytics.name
}

output "landing_volume_path" {
  description = "Unity Catalog Volume used to receive validated staging releases"
  value       = databricks_volume.landing.volume_path
}

output "storage_account_name" {
  description = "ADLS Gen2 storage account backing the catalog"
  value       = azurerm_storage_account.lakehouse.name
}
