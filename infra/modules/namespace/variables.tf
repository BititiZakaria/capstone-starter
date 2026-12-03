variable "name" {
  description = "Nom du namespace Kubernetes a creer"
  type        = string
}

variable "labels" {
  description = "Labels appliques au namespace"
  type        = map(string)
  default     = {}
}
