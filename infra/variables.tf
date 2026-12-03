variable "kubeconfig_path" {
  description = "Chemin vers le fichier kubeconfig"
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "Contexte Kubernetes cible (cluster kind)"
  type        = string
  default     = "kind-devops"
}

variable "namespace" {
  description = "Nom du namespace Kubernetes du fil rouge"
  type        = string
  default     = "capstone"
}

variable "config_map_name" {
  description = "Nom du ConfigMap applicatif (Exercice 1)"
  type        = string
  default     = "api-config"
}

variable "log_level" {
  description = "Niveau de journalisation de l'API"
  type        = string
  default     = "info"
}

variable "app_env" {
  description = "Environnement d'execution de l'API"
  type        = string
  default     = "staging"
}
