# TP 8 : Cloud Local : S3, IAM et Coût (FinOps)

**Auteur :** Zakaria BITITI  
**Formation :** Master 2 IS2IA — 5ème Année (DevOps et IA, Année 2026–2027)  
**Enseignant :** Dr. Y. Mekouar — ESISA  
**Dépôt GitHub :** [BititiZakaria/capstone-starter](https://github.com/BititiZakaria/capstone-starter)  
**Branche de travail :** `feature/cloud-local-iam-finops`  
**Outils validés :** `LocalStack 4.4.0` (community), `Terraform v1.17.2` (`hashicorp/aws v5.100.0`), `AWS CLI v2.44.2`  

---

## Sommaire
1. [Objectifs du TP et Étape du Fil Rouge (S8)](#1-objectifs-du-tp-et-étape-du-fil-rouge-s8)
2. [Architecture Cloud Cible du Fil Rouge](#2-architecture-cloud-cible-du-fil-rouge)
3. [Émulateur LocalStack et Configuration `infra-aws/`](#3-émulateur-localstack-et-configuration-infra-aws)
   - [Lancement de LocalStack et Identifiants Factices](#lancement-de-localstack-et-identifiants-factices)
   - [Provider Local (`infra-aws/provider.tf`)](#provider-local-infra-awsprovidertf)
   - [Ressources S3, Blocage Public, Tags et Politique IAM Restreinte (`infra-aws/main.tf`)](#ressources-s3-blocage-public-tags-et-politique-iam-restreinte-infra-awsmaintf)
4. [Déploiement Terraform et Vérifications AWS CLI (Exercices 1, 2 et 3)](#4-déploiement-terraform-et-vérifications-aws-cli-exercices-1-2-et-3)
5. [Checklist IAM de Moindre Privilège (10 Lignes — Barème)](#5-checklist-iam-de-moindre-privilège-10-lignes--barème)
6. [Estimation FinOps et Comparatif de 2 Architectures (Exercice 4 — Barème)](#6-estimation-finops-et-comparatif-de-2-architectures-exercice-4--barème)
   - [Hypothèses de Dimensionnement](#hypothèses-de-dimensionnement)
   - [Architecture A : Conteneurs Managés (ECS Fargate + S3 + RDS)](#architecture-a--conteneurs-managés-ecs-fargate--s3--rds)
   - [Architecture B : Compute Serverless / Instance EC2 + S3](#architecture-b--instance-ec2-optimisée--s3--postgresql-conteneurisé)
   - [Synthèse Comparative et Leviers FinOps](#synthèse-comparative-et-leviers-finops)
7. [Comparatif Multi-Cloud : AWS vs GCP vs Azure et Exercice IA (Exercice 5)](#7-comparatif-multi-cloud--aws-vs-gcp-vs-azure-et-exercice-ia-exercice-5)
8. [Nettoyage Propre et Pièges Fréquents](#8-nettoyage-propre-et-pièges-fréquents)
9. [Reproduction Pas-à-Pas](#9-reproduction-pas-à-pas)

---

## 1. Objectifs du TP et Étape du Fil Rouge (S8)

Ce TP correspond à l'étape **S8 : exécuter le fil rouge sur un free tier ou un émulateur ; checklist IAM ; estimation de coût** du projet fil rouge.

Les objectifs réalisés :
- Déployer un bucket S3 (`capstone-models`) et une politique IAM de lecture seule (`read-models`) sur l'émulateur cloud local **LocalStack** via Terraform (`infra-aws/`).
- Appliquer le principe du **moindre privilège** en restreignant la politique IAM à un préfixe S3 spécifique (`models/*`) et en bloquant tout accès public.
- Imposer des **tags obligatoires** (`default_tags`) sur toutes les ressources pour la traçabilité des coûts FinOps.
- Rédiger une **checklist IAM en 10 lignes**, un **devis mensuel chiffré** comparant 2 architectures, et un **comparatif multi-cloud vérifié** (AWS / GCP / Azure).

---

## 2. Architecture Cloud Cible du Fil Rouge

```
+-----------------------------------------------------------------------------------+
|                            CLOUD AWS (Région us-east-1)                           |
|                                                                                   |
|   [ Utilisateurs / Clients ]                                                      |
|               | HTTPS (TLS 1.3)                                                   |
|               v                                                                   |
|   +---------------------------------------------------------------------------+   |
|   | Réseau (VPC : Sous-réseaux Publics & Privés + Load Balancer ALB)          |   |
|   +---------------------------------------------------------------------------+   |
|               |                                                                   |
|               v                                                                   |
|   +---------------------------------------------------------------------------+   |
|   | Calcul (ECS Fargate / EKS) : Conteneur FastAPI capstone-api (2 tâches)    |   |
|   |   - Rôle IAM : read-models (S3 GetObject uniquement sur models/*)         |   |
|   +---------------------------------------------------------------------------+   |
|               |                                      |                            |
|               | (IAM Role - Moindre privilège)       | (Réseau privé VPC)         |
|               v                                      v                            |
|   +---------------------------------+    +------------------------------------+   |
|   | Stockage Objet (Amazon S3)      |    | Base Relationnelle (Amazon RDS)    |   |
|   | Bucket : capstone-models        |    | PostgreSQL 16 (db.t4g.micro)       |   |
|   | Préfixe : /models/* (chiffré)   |    | Stockage gp3 20 Go                 |   |
|   +---------------------------------+    +------------------------------------+   |
+-----------------------------------------------------------------------------------+
```

---

## 3. Émulateur LocalStack et Configuration `infra-aws/`

### Lancement de LocalStack et Identifiants Factices

> [!NOTE]  
> Depuis mars 2026, l'image `localstack/localstack:latest` (2026.12+) requiert un `LOCALSTACK_AUTH_TOKEN`. Pour une exécution locale 100 % reproductible sans compte ni jeton, l'image communautaire stable **`localstack/localstack:4.4.0`** est utilisée.

```powershell
# Démarrage de l'émulateur LocalStack
docker run -d --name localstack -p 4566:4566 localstack/localstack:4.4.0

# Identifiants factices injectés uniquement en variables d'environnement (jamais dans le code)
$env:AWS_ACCESS_KEY_ID     = "test"
$env:AWS_SECRET_ACCESS_KEY = "test"
$env:AWS_DEFAULT_REGION    = "us-east-1"

# Vérification de l'API LocalStack
aws --endpoint-url=http://localhost:4566 s3 ls
```

---

### Provider Local (`infra-aws/provider.tf`)

Le fichier [`infra-aws/provider.tf`](../../infra-aws/provider.tf) redirige les services `s3`, `iam` et `sts` vers LocalStack tout en appliquant les tags obligatoires (**Exercice 3**) via `default_tags` :

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region                      = var.aws_region
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    s3  = var.localstack_endpoint
    iam = var.localstack_endpoint
    sts = var.localstack_endpoint
  }

  default_tags {
    tags = var.mandatory_tags
  }
}
```

---

### Ressources S3, Blocage Public, Tags et Politique IAM Restreinte (`infra-aws/main.tf`)

Le fichier [`infra-aws/main.tf`](../../infra-aws/main.tf) applique :
- La création du bucket S3 `capstone-models` et le blocage intégral des accès publics (`aws_s3_bucket_public_access_block`).
- **Exercice 2 :** La restriction stricte de la politique `read-models` au préfixe `models/*` (`AllowListModelsPrefix` avec condition `s3:prefix` + `AllowReadModelsObjects` limité à `s3:GetObject`).
- **Exercice 3 :** L'héritage des tags obligatoires (`Project`, `Environment`, `ManagedBy`, `Owner`, `Name`, `Purpose`).

```hcl
resource "aws_s3_bucket" "models" {
  bucket = var.bucket_name

  tags = {
    Name    = var.bucket_name
    Purpose = "ml-models-storage"
  }
}

resource "aws_s3_bucket_public_access_block" "models" {
  bucket = aws_s3_bucket.models.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_policy" "read_models" {
  name        = "read-models"
  description = "Lecture seule sur le prefixe ${var.allowed_prefix} du bucket ${aws_s3_bucket.models.bucket}"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AllowListModelsPrefix"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.models.arn
        Condition = {
          StringLike = {
            "s3:prefix" = ["${var.allowed_prefix}*"]
          }
        }
      },
      {
        Sid      = "AllowReadModelsObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.models.arn}/${var.allowed_prefix}*"
      }
    ]
  })
}
```

---

## 4. Déploiement Terraform et Vérifications AWS CLI (Exercices 1, 2 et 3)

Exécution réelle dans `infra-aws/` :
```powershell
terraform init -no-color
terraform fmt -check -recursive
terraform validate -no-color
terraform plan -no-color -out=tfplan
terraform apply -no-color tfplan
```
*Sortie réelle observée :*
```text
Success! The configuration is valid.
Plan: 3 to add, 0 to change, 0 to destroy.

aws_s3_bucket.models: Creation complete after 1s [id=capstone-models]
aws_s3_bucket_public_access_block.models: Creation complete after 0s [id=capstone-models]
aws_iam_policy.read_models: Creation complete after 1s [id=arn:aws:iam::000000000000:policy/read-models]

Apply complete! Resources: 3 added, 0 changed, 0 destroyed.

Outputs:

bucket_arn = "arn:aws:s3:::capstone-models"
bucket_id = "capstone-models"
iam_policy_arn = "arn:aws:iam::000000000000:policy/read-models"
```

### Vérifications par la CLI AWS :

1. **Lister les buckets (Exercice 1) et tester le dépôt d'un artefact :**
   ```powershell
   aws --endpoint-url=http://localhost:4566 s3 ls
   # 2026-12-17 15:16:06 capstone-models

   aws --endpoint-url=http://localhost:4566 s3 cp model.bin s3://capstone-models/models/model.bin
   aws --endpoint-url=http://localhost:4566 s3 ls s3://capstone-models/models/
   # 2026-12-17 15:16:20         24 model.bin
   ```

2. **Vérifier les tags obligatoires (Exercice 3) et le blocage d'accès public :**
   ```powershell
   aws --endpoint-url=http://localhost:4566 s3api get-bucket-tagging --bucket capstone-models
   # Tags vérifiés : Project=capstone-devops, Environment=localstack-dev, ManagedBy=terraform, Owner=esisa-is2ia, Name=capstone-models, Purpose=ml-models-storage

   aws --endpoint-url=http://localhost:4566 s3api get-public-access-block --bucket capstone-models
   # BlockPublicAcls=true, IgnorePublicAcls=true, BlockPublicPolicy=true, RestrictPublicBuckets=true
   ```

3. **Vérifier la politique IAM restreinte au préfixe (Exercice 2) :**
   ```powershell
   aws --endpoint-url=http://localhost:4566 iam get-policy-version --policy-arn arn:aws:iam::000000000000:policy/read-models --version-id v1
   ```
   ```json
   {
     "Statement": [
       {
         "Sid": "AllowListModelsPrefix",
         "Effect": "Allow",
         "Action": ["s3:ListBucket"],
         "Resource": "arn:aws:s3:::capstone-models",
         "Condition": { "StringLike": { "s3:prefix": ["models/*"] } }
       },
       {
         "Sid": "AllowReadModelsObjects",
         "Effect": "Allow",
         "Action": ["s3:GetObject"],
         "Resource": "arn:aws:s3:::capstone-models/models/*"
       }
     ],
     "Version": "2012-10-17"
   }
   ```

---

## 5. Checklist IAM de Moindre Privilège (10 Lignes — Barème)

1. **Interdire le compte Root :** Désactiver les clés d'accès du compte racine AWS et activer le MFA matériel ou TOTP obligatoire.
2. **Privilégier les rôles temporaires :** Utiliser des IAM Roles (STS / OIDC pour GitHub Actions et EKS IRSA) au lieu de clés statiques durables.
3. **Actions explicites uniquement :** Proscrire `Action: "*"` et lister explicitement les verbes minimaux requis (`s3:GetObject` sans `PutObject` ni `DeleteObject`).
4. **Ressources ciblées par ARN :** Interdire `Resource: "*"` et restreindre les permissions à un bucket et un préfixe exact (`arn:aws:s3:::capstone-models/models/*`).
5. **Conditions contextuelles :** Ajouter des clauses `Condition` (`s3:prefix`, `aws:SourceIp`, `aws:SecureTransport`) pour limiter le périmètre d'exécution.
6. **Aucun secret dans le code Git :** Ne jamais committer `AWS_ACCESS_KEY_ID` ou `AWS_SECRET_ACCESS_KEY` réels dans les fichiers HCL ou YAML.
7. **Blocage public S3 actif :** Activer systématiquement `s3_bucket_public_access_block` sur les 4 paramètres de blocage public.
8. **Séparation des environnements :** Isoler les comptes/rôles `dev`, `staging` et `prod` avec des limites de permissions (*Permissions Boundaries*).
9. **Rotation et audit continu :** Auditer les droits inutilisés via IAM Access Analyzer et faire expirer automatiquement les jetons temporaires.
10. **Traçabilité CloudTrail & Tags :** Journaliser chaque appel API IAM/S3 dans CloudTrail et imposer des tags `Owner` et `ManagedBy` sur chaque ressource.

---

## 6. Estimation FinOps et Comparatif de 2 Architectures (Exercice 4 — Barème)

### Hypothèses de Dimensionnement
- **Région retenue :** `us-east-1` (Virginie du Nord, tarifs officiels AWS On-Demand 2026).
- **Durée mensuelle :** 730 heures/mois (fonctionnement continu 24h/24, 7j/7).
- **Charge applicative :** API FastAPI (`capstone-api`) traitant 500 000 requêtes/mois, 2 réplicas en permanence pour la haute disponibilité.
- **Stockage modèles ML & artefacts :** 20 Go en S3 Standard (`$0,023 / Go-mois`), 100 000 requêtes `GET` (`$0,0004 / 1 000`) et 5 000 `PUT` (`$0,005 / 1 000`).
- **Base de données :** PostgreSQL 16 (20 Go de stockage SSD `gp3`).

---

### Architecture A : Conteneurs Managés (ECS Fargate + S3 + RDS)

| Service AWS | Spécification & Calcul | Coût Mensuel Estimé (USD) |
| :--- | :--- | ---: |
| **AWS Fargate (Compute)** | 2 tâches × (0,25 vCPU à `$0,04048/h` + 0,5 Go RAM à `$0,004445/Go-h`) × 730 h | **$18,02** |
| **Application Load Balancer** | 1 ALB fixe (`$0,0225/h` × 730 h) + ~2 LCU | **$20,00** |
| **Amazon RDS PostgreSQL** | `db.t4g.micro` Single-AZ (`$0,016/h` × 730 h) + 20 Go gp3 (`$2,30`) | **$13,98** |
| **Amazon S3 Standard** | 20 Go × `$0,023` + 100k GET (`$0,04`) + 5k PUT (`$0,025`) | **$0,53** |
| **CloudWatch Logs & Egress** | ~5 Go logs + 10 Go trafic sortant (après Free Tier) | **$2,50** |
| **TOTAL MENSUEL (Arch. A)** | *Hors Free Tier 12 mois* | **$55,03 / mois** |

---

### Architecture B : Instance EC2 Optimisée + S3 + PostgreSQL Conteneurisé

| Service AWS | Spécification & Calcul | Coût Mensuel Estimé (USD) |
| :--- | :--- | ---: |
| **Amazon EC2 (Compute)** | 1 instance `t4g.small` (2 vCPU ARM, 2 Go RAM) On-Demand (`$0,0168/h` × 730 h) | **$12,26** |
| **Amazon EBS (Stockage)** | 30 Go SSD `gp3` (`$0,08 / Go-mois`) | **$2,40** |
| **Amazon S3 Standard** | 20 Go × `$0,023` + requêtes | **$0,53** |
| **Logs & Trafic sortant** | 10 Go sortant (`$0,09/Go` après 100 Go gratuits) | **$0,90** |
| **TOTAL MENSUEL (Arch. B)** | *Adapté environnement Dev / Staging (mononœud)* | **$16,09 / mois** |

---

### Synthèse Comparative et Leviers FinOps

| Critère | Architecture A (Fargate + RDS) | Architecture B (EC2 + S3) |
| :--- | :--- | :--- |
| **Coût mensuel** | **~$55,03 / mois** | **~$16,09 / mois** (-70 %) |
| **Maintenance OS / Patches** | Zéro (Serverless / Managé) | Élevée (mises à jour Linux, TLS, Docker à gérer) |
| **Haute Disponibilité** | Native (2 tâches + RDS managé) | Limitée (SPOF sur une seule instance) |
| **Optimisation FinOps** | Passer sur Fargate ARM/Graviton (-20 % sur vCPU/RAM à `$0,03238/h`) et arrêter l'ALB hors prod. | Utiliser **AWS Free Tier** (`t2.micro`/`t3.micro` 750 h/mois la 1re année = **~$0,53/mois**) ou Savings Plans. |

> [!WARNING]  
> **Piège Free Tier :** Les conditions des offres gratuites (ex: 750 h/mois d'EC2 ou 5 Go S3 sur 12 mois chez AWS, crédits limités dans le temps sur Azure/GCP) évoluent régulièrement et comportent des frais hors-forfait (IP publiques IPv4 facturées depuis 2024, trafic sortant *egress*). Toujours configurer une **alerte AWS Budgets** à `$1`.

---

## 7. Comparatif Multi-Cloud : AWS vs GCP vs Azure et Exercice IA (Exercice 5)

Conformément à la règle : **« L'IA propose, l'humain valide — toujours exécuter lint, tests et plan. »**

Tableau comparatif généré puis **vérifié sur les documentations officielles** des trois fournisseurs (`docs.aws.amazon.com`, `cloud.google.com/docs/get-started/aws-azure-gcp-service-map`, `learn.microsoft.com/en-us/azure/architecture/aws-professional/services`) :

| Catégorie | AWS | Google Cloud (GCP) | Microsoft Azure |
| :--- | :--- | :--- | :--- |
| **Stockage Objet** | **Amazon S3** | **Cloud Storage** | **Azure Blob Storage** |
| **Identité & Accès (IAM)** | **AWS IAM** | **Cloud IAM** | **Microsoft Entra ID** (ex-Azure AD) + Azure RBAC |
| **Kubernetes Managé** | **Amazon EKS** | **Google Kubernetes Engine (GKE)** | **Azure Kubernetes Service (AKS)** |
| **Conteneurs Serverless** | **AWS App Runner / ECS Fargate** | **Cloud Run** | **Azure Container Apps** |
| **Registre d'Images** | **Amazon ECR** | **Artifact Registry** | **Azure Container Registry (ACR)** |
| **Réseau Privé** | **Amazon VPC** | **Virtual Private Cloud (VPC)** | **Azure Virtual Network (VNet)** |
| **Calculateur Officiel** | `calculator.aws` | `cloud.google.com/products/calculator` | `azure.microsoft.com/pricing/calculator` |

### Validation Humaine (Règle Exercice IA)
- Vérification des noms officiels actualisés (remplacement de l'ancien nom *Azure Active Directory* par **Microsoft Entra ID** et *Container Registry* par **Artifact Registry** sur GCP).
- Exécution et validation de `terraform fmt -check`, `terraform validate`, `terraform plan`, `ruff check .` et `pytest -q`.

---

## 8. Nettoyage Propre et Pièges Fréquents

En fin de séance, toutes les ressources provisionnées et le conteneur émulateur ont été détruits proprement :

```powershell
terraform destroy -auto-approve -no-color
# Destroy complete! Resources: 3 destroyed.

docker rm -f localstack
```

### Pièges Fréquents Évités
1. **Aucune vraie clé dans le code :** `provider.tf` ne contient aucun secret ; les clés factices `test` pour LocalStack sont passées uniquement via les variables d'environnement de session.
2. **Conditions de Free Tier :** Vérification des tarifs officiels en ligne avant de chiffrer l'architecture.
3. **Destruction systématique :** Exécution de `terraform destroy` et suppression du conteneur `localstack` pour éviter toute fuite de ressources locales.

---

## 9. Reproduction Pas-à-Pas

```powershell
# 1. Lancer LocalStack (version communautaire sans token)
docker run -d --name localstack -p 4566:4566 localstack/localstack:4.4.0

# 2. Définir les identifiants factices en session
$env:AWS_ACCESS_KEY_ID     = "test"
$env:AWS_SECRET_ACCESS_KEY = "test"
$env:AWS_DEFAULT_REGION    = "us-east-1"

# 3. Initialiser, valider et déployer avec Terraform
cd infra-aws
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
terraform apply tfplan

# 4. Vérifier avec AWS CLI
aws --endpoint-url=http://localhost:4566 s3 ls
aws --endpoint-url=http://localhost:4566 iam list-policies --scope Local

# 5. Détruire proprement en fin de TP
terraform destroy -auto-approve
docker rm -f localstack
```

---
*Livrable réalisé dans le cadre du module DevOps et IA — ESISA 2026–2027.*
