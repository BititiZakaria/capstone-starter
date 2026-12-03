terraform {
  required_version = ">= 1.5.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.30"
    }
  }
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}

module "namespace" {
  source = "./modules/namespace"

  name = var.namespace
  labels = {
    managed-by = "terraform"
    project    = "capstone"
  }
}

resource "kubernetes_config_map" "app" {
  metadata {
    name      = var.config_map_name
    namespace = module.namespace.name
    labels = {
      managed-by = "terraform"
      app        = "capstone-api"
    }
  }

  data = {
    LOG_LEVEL = var.log_level
    APP_ENV   = var.app_env
  }
}
