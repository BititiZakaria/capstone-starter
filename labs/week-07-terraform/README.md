# TP 7 : Terraform sur le Cluster Local

**Auteur :** Zakaria BITITI  
**Formation :** Master 2 IS2IA — 5ème Année (DevOps et IA, Année 2026–2027)  
**Enseignant :** Dr. Y. Mekouar — ESISA  
**Dépôt GitHub :** [BititiZakaria/capstone-starter](https://github.com/BititiZakaria/capstone-starter)  
**Branche de travail :** `feature/terraform-local-cluster`  
**Cluster cible :** `kind-devops` (`Kubernetes v1.37.0`)  
**Outils validés :** `Terraform v1.17.2`, `hashicorp/kubernetes v2.38.0`  

---

## Sommaire
1. [Objectifs du TP et Étape du Fil Rouge (S7)](#1-objectifs-du-tp-et-étape-du-fil-rouge-s7)
2. [Concepts Clés : Déclaratif, Idempotence, Dérive (Drift) et État](#2-concepts-clés--déclaratif-idempotence-dérive-drift-et-état)
3. [Architecture du Projet `infra/` et Module Réutilisable](#3-architecture-du-projet-infra-et-module-réutilisable)
   - [Structure de `infra/`](#structure-de-infra)
   - [Module `namespace` (Exercice 2)](#module-namespace-exercice-2)
   - [Configuration Racine, Variables et Sorties (Exercice 1)](#configuration-racine-variables-et-sorties-exercice-1)
4. [Cycle Terraform Complet et Sortie Réelle de `terraform plan` (Barème)](#4-cycle-terraform-complet-et-sortie-réelle-de-terraform-plan-barème)
   - [Validation (`init`, `fmt`, `validate`)](#validation-init-fmt-validate)
   - [Sortie Complète de `terraform plan`](#sortie-complète-de-terraform-plan)
   - [Application (`apply`) et Vérification dans `kind-devops`](#application-apply-et-vérification-dans-kind-devops)
   - [Preuve d'Idempotence](#preuve-didempotence)
5. [Compte Rendu du Test de Drift (Exercice 3 — Barème)](#5-compte-rendu-du-test-de-drift-exercice-3--barème)
6. [Backend Distant S3 / GCS et Verrouillage d'État (Exercice 4)](#6-backend-distant-s3--gcs-et-verrouillage-détat-exercice-4)
7. [Complémentarité Terraform et Ansible (Démonstration S7)](#7-complémentarité-terraform-et-ansible-démonstration-s7)
8. [Exercice IA : Génération, Validation et Revue Sécurité (Exercice 5)](#8-exercice-ia--génération-validation-et-revue-sécurité-exercice-5)
9. [Destruction Propre (`terraform destroy`) et Pièges Fréquents](#9-destruction-propre-terraform-destroy-et-pièges-fréquents)
10. [Reproduction Pas-à-Pas](#10-reproduction-pas-à-pas)

---

## 1. Objectifs du TP et Étape du Fil Rouge (S7)

Ce TP correspond à l'étape **S7 : Terraform pour une ressource locale ; Ansible en courte démonstration** du fil rouge.

Les objectifs réalisés et vérifiés sur le cluster local `kind-devops` :
- Provisionner un **Namespace** (`capstone`) et un **ConfigMap** (`api-config`) de façon déclarative via le provider `hashicorp/kubernetes`.
- Structurer le code IaC (*Infrastructure as Code*) dans `infra/` avec séparation `main.tf`, `variables.tf`, `outputs.tf` et un **module réutilisable** `infra/modules/namespace/`.
- Maîtriser le cycle complet : `init` → `fmt` → `validate` → `plan` → `apply` → détection de `drift` → `destroy`.
- Analyser les risques d'un plan Terraform et sécuriser la gestion de l'état (`terraform.tfstate`, backend distant, verrouillage).

---

## 2. Concepts Clés : Déclaratif, Idempotence, Dérive (Drift) et État

| Concept | Définition | Illustration dans le TP |
| :--- | :--- | :--- |
| **Modèle Déclaratif** | On décrit l'**état cible souhaité** (*what*), et non la suite de commandes impératives pour y arriver (*how*). Terraform calcule le graphe de dépendances et les actions nécessaires. | `resource "kubernetes_config_map" "app"` dépend implicitement de `module.namespace.name`. |
| **Idempotence** | Exécuter plusieurs fois `terraform apply` sur une configuration inchangée ne produit **aucune modification supplémentaire** une fois l'état cible atteint. | Après le premier `apply`, `terraform plan` retourne : `No changes. Your infrastructure matches the configuration.` |
| **Dérive (*Drift*)** | Écart entre l'état réel de l'infrastructure (modifié manuellement hors Terraform) et l'état déclaré dans le code HCL / `terraform.tfstate`. | Un `kubectl patch` sur `api-config` est immédiatement détecté par `terraform plan` et corrigé par `terraform apply`. |
| **Fichier d'État (`tfstate`)** | Base JSON locale ou distante mappant les ressources HCL aux objets réels du cluster (UID, noms, métadonnées) pour permettre les mises à jour et suppressions précises. | Suivi de `capstone` (`uid: b8f9c20b-9eed-48ee-a7e7-56db923184f2`) et `capstone/api-config`. |

---

## 3. Architecture du Projet `infra/` et Module Réutilisable

### Structure de `infra/`

```text
infra/
├── main.tf                  # Provider kubernetes, appel du module namespace et ConfigMap
├── variables.tf             # Variables paramétrables (contexte, noms, données de config)
├── outputs.tf               # Sorties exposées (namespace, UID, nom et données ConfigMap)
├── backend.tf.example       # Modèles de backends distants S3 et GCS (Exercice 4)
└── modules/
    └── namespace/           # Module réutilisable de création de Namespace (Exercice 2)
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

### Module `namespace` (Exercice 2)

[`infra/modules/namespace/main.tf`](../../infra/modules/namespace/main.tf) :
```hcl
resource "kubernetes_namespace" "this" {
  metadata {
    name   = var.name
    labels = var.labels
  }
}
```

[`infra/modules/namespace/variables.tf`](../../infra/modules/namespace/variables.tf) & [`outputs.tf`](../../infra/modules/namespace/outputs.tf) :
```hcl
variable "name" {
  description = "Nom du namespace Kubernetes a creer"
  type        = string
}

variable "labels" {
  description = "Labels appliques au namespace"
  type        = map(string)
  default     = {}
}

output "name" {
  description = "Nom du namespace provisionne"
  value       = kubernetes_namespace.this.metadata[0].name
}

output "uid" {
  description = "UID du namespace provisionne"
  value       = kubernetes_namespace.this.metadata[0].uid
}
```

### Configuration Racine, Variables et Sorties (Exercice 1)

[`infra/variables.tf`](../../infra/variables.tf) permet de paramétrer le nom du namespace (`var.namespace`) et du ConfigMap (`var.config_map_name`) sans modifier le code :

[`infra/main.tf`](../../infra/main.tf) :
```hcl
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
```

---

## 4. Cycle Terraform Complet et Sortie Réelle de `terraform plan` (Barème)

### Validation (`init`, `fmt`, `validate`)

Exécution réelle dans `infra/` :
```powershell
cd infra
terraform init -no-color
terraform fmt -check -recursive
terraform validate -no-color
```
*Sortie observée :*
```text
Initializing the backend...
Initializing modules...
- namespace in modules\namespace
Initializing provider plugins...
- Finding hashicorp/kubernetes versions matching "~> 2.30"...
- Installing hashicorp/kubernetes v2.38.0...
- Installed hashicorp/kubernetes v2.38.0 (signed by HashiCorp)

Terraform has been successfully initialized!
Success! The configuration is valid.
```

### Sortie Complète de `terraform plan`

```powershell
terraform plan -no-color -out=tfplan
```
*Sortie réelle capturée :*
```text
Terraform used the selected providers to generate the following execution
plan. Resource actions are indicated with the following symbols:
  + create

Terraform will perform the following actions:

  # kubernetes_config_map.app will be created
  + resource "kubernetes_config_map" "app" {
      + data = {
          + "APP_ENV"   = "staging"
          + "LOG_LEVEL" = "info"
        }
      + id   = (known after apply)

      + metadata {
          + generation       = (known after apply)
          + labels           = {
              + "app"        = "capstone-api"
              + "managed-by" = "terraform"
            }
          + name             = "api-config"
          + namespace        = "capstone"
          + resource_version = (known after apply)
          + uid              = (known after apply)
        }
    }

  # module.namespace.kubernetes_namespace.this will be created
  + resource "kubernetes_namespace" "this" {
      + id                               = (known after apply)
      + wait_for_default_service_account = false

      + metadata {
          + generation       = (known after apply)
          + labels           = {
              + "managed-by" = "terraform"
              + "project"    = "capstone"
            }
          + name             = "capstone"
          + resource_version = (known after apply)
          + uid              = (known after apply)
        }
    }

Plan: 2 to add, 0 to change, 0 to destroy.

Changes to Outputs:
  + config_map_data = {
      + APP_ENV   = "staging"
      + LOG_LEVEL = "info"
    }
  + config_map_name = "api-config"
  + namespace       = "capstone"
  + namespace_uid   = (known after apply)
```

### Application (`apply`) et Vérification dans `kind-devops`

```powershell
terraform apply -no-color tfplan
```
```text
module.namespace.kubernetes_namespace.this: Creating...
module.namespace.kubernetes_namespace.this: Creation complete after 0s [id=capstone]
kubernetes_config_map.app: Creating...
kubernetes_config_map.app: Creation complete after 0s [id=capstone/api-config]

Apply complete! Resources: 2 added, 0 changed, 0 destroyed.

Outputs:

config_map_data = tomap({
  "APP_ENV" = "staging"
  "LOG_LEVEL" = "info"
})
config_map_name = "api-config"
namespace = "capstone"
namespace_uid = "b8f9c20b-9eed-48ee-a7e7-56db923184f2"
```

Vérification dans le cluster Kubernetes (`kubectl`) :
```powershell
kubectl get ns capstone
kubectl -n capstone get configmap
```
```text
NAME       STATUS   AGE
capstone   Active   1s

NAME               DATA   AGE
api-config         2      1s
kube-root-ca.crt   1      1s
```

### Preuve d'Idempotence

Une seconde exécution de `terraform plan` confirme l'idempotence parfaite :
```text
module.namespace.kubernetes_namespace.this: Refreshing state... [id=capstone]
kubernetes_config_map.app: Refreshing state... [id=capstone/api-config]

No changes. Your infrastructure matches the configuration.
```

---

## 5. Compte Rendu du Test de Drift (Exercice 3 — Barème)

1. **Injection manuelle d'une dérive (*Drift*) hors Terraform :**  
   Modification directe du ConfigMap dans le cluster avec `kubectl patch` (changement de `LOG_LEVEL` de `info` vers `debug` et ajout d'une clé non déclarée `MANUAL_DRIFT`) :
   ```powershell
   kubectl -n capstone patch configmap api-config --type merge -p '{"data":{"LOG_LEVEL":"debug","MANUAL_DRIFT":"true"}}'
   # configmap/api-config patched
   ```

2. **Détection par `terraform plan` :**  
   Terraform interroge l'API Kubernetes (`Refreshing state...`), compare les données réelles au code HCL et détecte exactement les deux dérives :
   ```text
   Terraform will perform the following actions:

     # kubernetes_config_map.app will be updated in-place
     ~ resource "kubernetes_config_map" "app" {
         ~ data        = {
             ~ "LOG_LEVEL"    = "debug" -> "info"
             - "MANUAL_DRIFT" = "true" -> null
               # (1 unchanged element hidden)
           }
           id          = "capstone/api-config"
       }

   Plan: 0 to add, 1 to change, 0 to destroy.
   ```

3. **Réconciliation (`terraform apply`) :**  
   L'exécution de `terraform apply -auto-approve` restaure `LOG_LEVEL = "info"` et supprime `MANUAL_DRIFT` (`Apply complete! Resources: 0 added, 1 changed, 0 destroyed.`), ramenant le cluster en conformité stricte avec le dépôt Git.

---

## 6. Backend Distant S3 / GCS et Verrouillage d'État (Exercice 4)

En travail d'équipe et en CI/CD, le fichier `terraform.tfstate` ne doit **jamais** rester uniquement sur un poste local ni être committé dans Git. On utilise un **backend distant** chiffré avec verrouillage (*State Locking*).

Des modèles prêts à l'emploi sont fournis dans [`infra/backend.tf.example`](../../infra/backend.tf.example) :

```hcl
# Backend AWS S3 avec chiffrement et verrouillage
terraform {
  backend "s3" {
    bucket       = "capstone-devops-tfstate-esisa"
    key          = "kind/infra/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}

# Alternative : Backend Google Cloud Storage (GCS)
terraform {
  backend "gcs" {
    bucket = "capstone-devops-tfstate-esisa"
    prefix = "kind/infra"
  }
}
```

### Fonctionnement et Gestion du Verrou (*Lock*)
- Lors d'un `plan` ou `apply`, le backend pose un verrou empêchant deux membres d'écrire simultanément dans le même `tfstate` (risque de corruption d'état).
- **Si l'état est verrouillé :** attendre la fin de l'opération concurrente en cours.
- **En dernier recours uniquement** (si un runner CI a planté sans libérer son verrou) : identifier le `Lock ID` dans le message d'erreur et exécuter `terraform force-unlock <LOCK_ID>`.

---

## 7. Complémentarité Terraform et Ansible (Démonstration S7)

Dans une chaîne DevOps complète, Terraform et Ansible ne sont pas concurrents mais complémentaires :

| Critère | Terraform (Provisioning) | Ansible (Configuration Management) |
| :--- | :--- | :--- |
| **Rôle principal** | Provisionner l'infrastructure (VMs, réseaux VPC, clusters K8s, namespaces, buckets S3). | Configurer le système et déployer des logiciels sur des machines existantes (paquets, services systemd, durcissement OS). |
| **Approche** | Déclarative avec fichier d'état (`tfstate`). | Procédurale / idempotente via SSH sans agent (*agentless*), sans fichier d'état centralisé. |
| **Exemple S7** | Création du cluster/namespace `capstone` et du ConfigMap. | Playbook court vérifiant l'installation de Docker / `kubelet` ou configurant un nœud hôte : |

*Exemple de mini-playbook Ansible de démonstration :*
```yaml
- name: Verification de l'hote Docker pour kind
  hosts: localhost
  connection: local
  tasks:
    - name: Verifier que Docker est actif
      ansible.builtin.command: docker info
      changed_when: false
```

---

## 8. Exercice IA : Génération, Validation et Revue Sécurité (Exercice 5)

Conformément à la règle d'or :  
> **« L'IA propose, l'humain valide — toujours exécuter lint, tests et plan. »**

1. **Proposition générée par l'IA :**  
   Découpage modulaire `infra/modules/namespace/` et exposition des variables `namespace`, `config_map_name`, `log_level`, `app_env` avec sorties explicites.
2. **Revue de sécurité humaine effectuée :**
   - **Exclusion Git vérifiée (`.gitignore`) :** `*.tfstate*`, `.terraform/`, `.terraform.lock.hcl`, `terraform.tfvars`, `*.tfplan` et `tfplan` sont exclus pour qu'aucun secret ou état ne fuite dans Git.
   - **Pas de secrets en clair dans les variables par défaut :** aucune clé privée ni mot de passe dans `variables.tf` ou `main.tf`.
   - **Lecture systématique du plan :** vérification que `Plan: 2 to add, 0 to change, 0 to destroy` ne contient aucune action `- destroy` ou `-/+ replace` inattendue avant d'exécuter `apply`.
   - **Validation technique exécutée :** `terraform fmt -check -recursive`, `terraform validate`, `terraform plan`, `ruff check .` et `pytest -q` tous passés avec succès.

---

## 9. Destruction Propre (`terraform destroy`) et Pièges Fréquents

Conformément à l'étape 5 du TP, les ressources provisionnées ont été détruites proprement en fin de manipulation :

```powershell
terraform destroy -auto-approve -no-color
```
*Sortie réelle observée :*
```text
Plan: 0 to add, 0 to change, 2 to destroy.
kubernetes_config_map.app: Destroying... [id=capstone/api-config]
kubernetes_config_map.app: Destruction complete after 0s
module.namespace.kubernetes_namespace.this: Destroying... [id=capstone]
module.namespace.kubernetes_namespace.this: Destruction complete after 7s

Destroy complete! Resources: 2 destroyed.
```

Vérification de la suppression dans Kubernetes :
```powershell
kubectl get ns capstone
# Error from server (NotFound): namespaces "capstone" not found
```

### Pièges Fréquents Évités
1. **Ne jamais committer `terraform.tfstate` ni `terraform.tfvars` :** les fichiers `.tfstate` contiennent souvent des secrets en clair (tokens, mots de passe de bases) ; protégés dans [`.gitignore`](../../.gitignore).
2. **Lire le plan avant d'appliquer :** un changement d'attribut immuable (ex: renommer un namespace) provoque un remplacement (`-/+ destroy and then create replacement`), détruisant toutes les ressources contenues dans ce namespace.
3. **État verrouillé :** ne jamais abuser de `terraform force-unlock` tant qu'un autre processus travaille réellement sur le state.

---

## 10. Reproduction Pas-à-Pas

```powershell
# 1. Se placer dans le dossier infra/ (avec le cluster kind-devops actif)
cd infra

# 2. Initialiser le backend, le module namespace et le provider kubernetes
terraform init

# 3. Vérifier le formatage et la validité syntaxique
terraform fmt -check -recursive
terraform validate

# 4. Générer et lire le plan d'exécution
terraform plan -out=tfplan

# 5. Appliquer et vérifier sur Kubernetes
terraform apply tfplan
kubectl get ns capstone
kubectl -n capstone get configmap

# 6. Nettoyer proprement à la fin du TP
terraform destroy -auto-approve
```

---
*Livrable réalisé dans le cadre du module DevOps et IA — ESISA 2026–2027.*
