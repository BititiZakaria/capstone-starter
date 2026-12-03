output "namespace" {
  description = "Nom du namespace provisionne par le module"
  value       = module.namespace.name
}

output "namespace_uid" {
  description = "UID du namespace cree"
  value       = module.namespace.uid
}

output "config_map_name" {
  description = "Nom du ConfigMap cree"
  value       = kubernetes_config_map.app.metadata[0].name
}

output "config_map_data" {
  description = "Donnees contenues dans le ConfigMap"
  value       = kubernetes_config_map.app.data
}
