output "name" {
  description = "Nom du namespace provisionne"
  value       = kubernetes_namespace.this.metadata[0].name
}

output "uid" {
  description = "UID du namespace provisionne"
  value       = kubernetes_namespace.this.metadata[0].uid
}
