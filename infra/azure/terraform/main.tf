locals {
  base_name = "${var.project_name}-${var.environment}"
  storage_account_name = substr(
    "${replace(var.project_name, "-", "")}${var.environment}${random_string.suffix.result}",
    0,
    24,
  )
  tags = merge(
    {
      environment = var.environment
      managed_by  = "terraform"
      project     = var.project_name
    },
    var.tags,
  )
}

resource "random_string" "suffix" {
  length  = 6
  lower   = true
  numeric = true
  special = false
  upper   = false
}

resource "azurerm_resource_group" "analytics" {
  name     = "rg-${local.base_name}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_storage_account" "lakehouse" {
  name                            = local.storage_account_name
  resource_group_name             = azurerm_resource_group.analytics.name
  location                        = azurerm_resource_group.analytics.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true
  min_tls_version                 = "TLS1_2"
  public_network_access           = "Enabled"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  tags                            = local.tags
}

resource "azurerm_storage_data_lake_gen2_filesystem" "lakehouse" {
  name               = "lakehouse"
  storage_account_id = azurerm_storage_account.lakehouse.id
}

resource "azurerm_databricks_access_connector" "lakehouse" {
  name                = "dbc-${local.base_name}"
  resource_group_name = azurerm_resource_group.analytics.name
  location            = azurerm_resource_group.analytics.location

  identity {
    type = "SystemAssigned"
  }

  tags = local.tags
}

resource "azurerm_role_assignment" "lakehouse_blob_data" {
  scope                = azurerm_storage_account.lakehouse.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.lakehouse.identity[0].principal_id
}

resource "azurerm_databricks_workspace" "analytics" {
  name                          = "dbw-${local.base_name}"
  resource_group_name           = azurerm_resource_group.analytics.name
  managed_resource_group_name   = "rg-${local.base_name}-managed"
  location                      = azurerm_resource_group.analytics.location
  sku                           = "premium"
  public_network_access_enabled = true
  tags                          = local.tags
}

resource "databricks_storage_credential" "lakehouse" {
  name = "${replace(local.base_name, "-", "_")}_storage"

  azure_managed_identity {
    access_connector_id = azurerm_databricks_access_connector.lakehouse.id
  }

  comment = "Managed identity for the JEPX market analytics lakehouse"
  depends_on = [
    azurerm_role_assignment.lakehouse_blob_data,
  ]
}

resource "databricks_external_location" "lakehouse" {
  name = "${replace(local.base_name, "-", "_")}_lakehouse"
  url = format(
    "abfss://%s@%s.dfs.core.windows.net/",
    azurerm_storage_data_lake_gen2_filesystem.lakehouse.name,
    azurerm_storage_account.lakehouse.name,
  )
  credential_name = databricks_storage_credential.lakehouse.name
  comment         = "ADLS Gen2 root for governed market data"
}

resource "databricks_catalog" "analytics" {
  name         = var.catalog_name
  storage_root = "${databricks_external_location.lakehouse.url}catalog"
  comment      = "JEPX market analytics medallion catalog"
}

resource "databricks_schema" "layer" {
  for_each = toset([
    "bronze",
    "silver",
    "reference",
    "gold",
    "operations",
  ])

  catalog_name = databricks_catalog.analytics.name
  name         = each.value
  comment      = "${title(each.value)} layer managed by Terraform"
}

resource "databricks_volume" "landing" {
  name         = "landing"
  catalog_name = databricks_catalog.analytics.name
  schema_name  = databricks_schema.layer["operations"].name
  volume_type  = "MANAGED"
  comment      = "Validated local warehouse releases awaiting Delta publication"
}
