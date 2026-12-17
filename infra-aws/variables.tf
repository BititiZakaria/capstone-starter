variable "aws_region" {
  description = "Region AWS cible (emulee sur LocalStack)"
  type        = string
  default     = "us-east-1"
}

variable "localstack_endpoint" {
  description = "URL de l'emulateur LocalStack"
  type        = string
  default     = "http://localhost:4566"
}

variable "bucket_name" {
  description = "Nom du bucket S3 pour les artefacts et modeles ML"
  type        = string
  default     = "capstone-models"
}

variable "allowed_prefix" {
  description = "Prefixe S3 autorise en lecture seule par la politique IAM (Exercice 2)"
  type        = string
  default     = "models/"
}

variable "mandatory_tags" {
  description = "Tags obligatoires appliques par defaut a toutes les ressources (Exercice 3)"
  type        = map(string)
  default = {
    Project     = "capstone-devops"
    Environment = "localstack-dev"
    ManagedBy   = "terraform"
    Owner       = "esisa-is2ia"
  }
}
