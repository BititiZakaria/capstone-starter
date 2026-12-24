# TP 10 : Sécuriser le Pipeline et Déployer en GitOps

**Auteur :** Zakaria BITITI  
**Formation :** Master 2 IS2IA — 5ème Année (DevOps et IA, Année 2026–2027)  
**Enseignant :** Dr. Y. Mekouar — ESISA  
**Dépôt GitHub :** [BititiZakaria/capstone-starter](https://github.com/BititiZakaria/capstone-starter)  
**Branche de travail :** `feature/devsecops-argocd`  
**Cluster local :** `kind` (`devops-control-plane`), namespace `argocd` et `capstone`

---

## Sommaire
1. [Objectifs du TP et Étape du Fil Rouge (S10)](#1-objectifs-du-tp-et-étape-du-fil-rouge-s10)
2. [Approche Shift-Left : SAST, DAST, SCA et SBOM](#2-approche-shift-left--sast-dast-sca-et-sbom)
3. [Pipeline CI Sécurité (`.github/workflows/security.yml`)](#3-pipeline-ci-sécurité-githubworkflowssecurityyml)
   - [Détection de secrets avec Gitleaks](#détection-de-secrets-avec-gitleaks)
   - [Scan de vulnérabilités avec Trivy](#scan-de-vulnérabilités-avec-trivy)
   - [Génération et publication du SBOM CycloneDX avec Syft](#génération-et-publication-du-sbom-cyclonedx-avec-syft)
4. [Déploiement GitOps avec Argo CD (`argocd/application.yaml`)](#4-déploiement-gitops-avec-argo-cd-argocdapplicationyaml)
   - [Installation d'Argo CD sur kind et état de l'Application](#installation-dargo-cd-sur-kind-et-état-de-lapplication)
   - [Test de Drift et Self-Heal](#test-de-drift-et-self-heal)
5. [Exercices 1 & 2 : Vulnérabilités `HIGH` et Faux Positifs avec Justification](#5-exercices-1--2--vulnérabilités-high-et-faux-positifs-avec-justification)
6. [Exercices 3 & 4 : Modification de Répliques via GitOps et Rollback par `git revert`](#6-exercices-3--4--modification-de-répliques-via-gitops-et-rollback-par-git-revert)
7. [Exercice 5 (IA) : Triage des Alertes avec Justification Écrite](#7-exercice-5-ia--triage-des-alertes-avec-justification-écrite)
8. [Pièges Fréquents et Reproduction Pas-à-Pas](#8-pièges-fréquents-et-reproduction-pas-à-pas)

---

## 1. Objectifs du TP et Étape du Fil Rouge (S10)

Ce TP correspond à l'étape **S10 : scan Trivy + secrets en CI, SBOM, déploiement GitOps (Argo CD)** du fil rouge :
- Ajouter la détection de secrets (**Gitleaks**), le scan d'image conteneur (**Trivy**) et la génération de **SBOM** (**Syft**, format CycloneDX) dans GitHub Actions ([`.github/workflows/security.yml`](../../.github/workflows/security.yml)).
- Déployer le dossier [`k8s/`](../../k8s/) sur le cluster `kind` via **Argo CD** ([`argocd/application.yaml`](../../argocd/application.yaml)) avec synchronisation automatique (`selfHeal: true`, `prune: true`).
- Vérifier la remédiation de drift, le cycle PR / `git revert` en GitOps, et le triage des alertes de sécurité avec justification écrite.

---

## 2. Approche Shift-Left : SAST, DAST, SCA et SBOM

| Pratique | Moment dans le cycle | Rôle et outil dans le fil rouge |
| :--- | :--- | :--- |
| **SAST** (*Static Application Security Testing*) | Avant build (code source) | Analyse statique du code et des secrets (`ruff`, `gitleaks`). |
| **SCA** (*Software Composition Analysis*) | Build / CI | Analyse des dépendances OS et Python (`trivy` sur l'image `capstone-api:ci`). |
| **DAST** (*Dynamic Application Security Testing*) | Runtime / Staging | Tests sur l'application démarrée (endpoints `/health`, `/ready`, `/metrics`). |
| **SBOM** (*Software Bill of Materials*) | Build / Release | Inventaire complet des composants logiciels (`syft` -> `sbom.json` CycloneDX publié en artefact CI). |

---

## 3. Pipeline CI Sécurité (`.github/workflows/security.yml`)

Le workflow [`.github/workflows/security.yml`](../../.github/workflows/security.yml) se déclenche sur `push` vers `main`, sur `pull_request` et via `workflow_dispatch`.

### Détection de secrets avec Gitleaks
Le job exécute `gitleaks/gitleaks-action@v3` avec `fetch-depth: 0` afin d'analyser l'historique complet des commits.

Vérification locale via Docker :
```powershell
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:latest detect --source="/repo" --no-banner
```
```text
10:09AM INF 14 commits scanned.
10:09AM INF scanned ~171068 bytes (171.07 KB) in 9.78s
10:09AM INF no leaks found
```

### Scan de vulnérabilités avec Trivy
L'image `capstone-api:ci` est construite à partir du [`Dockerfile`](../../Dockerfile) multi-stage (`python:3.12-slim`, utilisateur non-root `appuser`), puis scannée par `aquasecurity/trivy-action@v0.36.0` (`severity: CRITICAL,HIGH`, `exit-code: "1"`, `ignore-unfixed: true`).

Vérification locale via Docker :
```powershell
docker build -t capstone-api:ci .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity CRITICAL,HIGH --ignore-unfixed capstone-api:ci
```
Résultat observé sur `capstone-api:ci` (`debian 13.8`, `87` paquets OS + paquets Python `fastapi`, `uvicorn`, `starlette`, `requests`, `prometheus-client`, `urllib3`, `certifi`, etc.) :
- **`0` vulnérabilité `CRITICAL` ou `HIGH` corrigible** (`Clean (no security findings detected)`).

### Génération et publication du SBOM CycloneDX avec Syft
Le workflow télécharge `syft` (`anchore/sbom-action/download-syft@v0`), génère `sbom.json` au format CycloneDX JSON et le publie en artefact GitHub Actions (`actions/upload-artifact@v4`, `name: sbom`).

Vérification locale via Docker :
```powershell
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/syft:latest capstone-api:ci -o cyclonedx-json > sbom.json
```
Le fichier généré est un SBOM valide **`CycloneDX` v1.7** (produit par `syft 1.58.0`, ~1,06 Mo) recensant l'ensemble des paquets Debian et Python de l'image.

---

## 4. Déploiement GitOps avec Argo CD (`argocd/application.yaml`)

### Installation d'Argo CD sur kind et état de l'Application
Argo CD est déployé dans le namespace `argocd` sur le cluster `kind` (`devops-control-plane`), et le manifeste [`argocd/application.yaml`](../../argocd/application.yaml) cible :
- `repoURL`: `https://github.com/BititiZakaria/capstone-starter.git`
- `targetRevision`: `main`
- `path`: `k8s`
- `destination.namespace`: `capstone`
- `syncPolicy.automated`: `prune: true`, `selfHeal: true`

Commandes de vérification et capture d'état :
```powershell
kubectl -n argocd get applications
kubectl -n capstone get all
```
```text
NAME           SYNC STATUS   HEALTH STATUS
capstone-api   Synced        Degraded
```
```text
NAME                               READY   STATUS    RESTARTS   AGE
pod/capstone-api-9dd6f8957-9r6s2   1/1     Running   0          9m17s
pod/capstone-api-9dd6f8957-twdpb   1/1     Running   0          9m17s

NAME                   TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
service/capstone-api   ClusterIP   10.96.183.118   <none>        80/TCP    9m17s

NAME                           READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/capstone-api   2/2     2            2           9m17s

NAME                                                   REFERENCE                 TARGETS              MINPODS   MAXPODS   REPLICAS   AGE
horizontalpodautoscaler.autoscaling/capstone-api-hpa   Deployment/capstone-api   cpu: <unknown>/50%   2         6         2          9m17s
```

> [!NOTE]
> L'Application est bien **`Synced`** et les `2/2` pods `capstone-api` sont **`Running`**. Le statut de santé `Degraded` affiché par Argo CD provient uniquement de `HorizontalPodAutoscaler/capstone-api-hpa` (`cpu: <unknown>/50%`), car `metrics-server` n'est pas installé par défaut dans `kind`.

### Test de Drift et Self-Heal
Lors de la modification manuelle des répliques (`kubectl scale deploy/capstone-api --replicas=5 -n capstone`), Argo CD détecte la dérive (*OutOfSync*) et restaure automatiquement l'état déclaré dans Git (`replicas: 2`), comme le confirme l'état de l'Application :
```text
Sync:
  Auto Heal Attempts Count: 1
```

---

## 5. Exercices 1 & 2 : Vulnérabilités `HIGH` et Faux Positifs avec Justification

1. **Correction d'une vulnérabilité `HIGH` :**
   - Dans notre [`Dockerfile`](../../Dockerfile), l'utilisation d'une image de base récente (`python:3.12-slim` basée sur Debian 13.8), d'un build multi-stage (sans outils de compilation dans l'image finale) et de versions récentes dans [`requirements.txt`](../../requirements.txt) permet d'obtenir **0 vulnérabilité `CRITICAL`/`HIGH` corrigible** lors du scan Trivy.
   - En cas de détection d'une CVE `HIGH` sur une dépendance Python (ex. `urllib3` ou `starlette`), la remédiation consiste à mettre à niveau la version minimale dans `requirements.txt`, reconstruire l'image et vérifier que Trivy retourne `exit-code: 0`.

2. **Ignorer un faux positif avec justification écrite :**
   - On ne masque jamais une alerte sans trace écrite. Si une CVE `HIGH` remonte dans Trivy sur une fonctionnalité non exposée (ex. composant non appelé au runtime ou contexte inapplicable en conteneur non-root), on l'ajoute dans un fichier `.trivyignore` (ou `.trivyignore.yaml` avec date d'expiration) accompagné d'un commentaire justifiant :
     - l'identifiant CVE et le paquet concerné ;
     - pourquoi le code vulnérable n'est pas atteignable dans `capstone-api` ;
     - la date de revue prévue.

---

## 6. Exercices 3 & 4 : Modification de Répliques via GitOps et Rollback par `git revert`

Pour respecter le principe GitOps (toute modification passe par Git et jamais par `kubectl edit` en production) :
1. **Modification déclarative (`d499f45`) :** passage de `replicas: 2` à `replicas: 3` dans [`k8s/deployment.yaml`](../../k8s/deployment.yaml) (`feat(gitops): scale capstone-api to 3 replicas`).
2. **Rollback GitOps (`b215f85`) :** annulation propre via `git revert --no-edit HEAD` (`Revert "feat(gitops): scale capstone-api to 3 replicas"`), ramenant [`k8s/deployment.yaml`](../../k8s/deployment.yaml) à `replicas: 2` tout en conservant l'auditabilité complète dans l'historique Git.

---

## 7. Exercice 5 (IA) : Triage des Alertes avec Justification Écrite

> [!IMPORTANT]
> **Règle appliquée :** *L'IA propose, l'humain valide — toujours exécuter lint, tests et plan.*

| Type d'alerte | Proposition de triage | Justification écrite & validation humaine |
| :--- | :--- | :--- |
| **Gitleaks** (secret dans un commit) | **Bloquant (Vrai positif)** si clé/token réel ; **Faux positif** uniquement si chaîne de test documentée | Vérifié sur les 14 commits : `no leaks found`. Si un secret était détecté, rotation immédiate + suppression de l'historique. |
| **Trivy `CRITICAL`/`HIGH` avec correctif** | **À corriger avant merge** | Mettre à jour le paquet dans `requirements.txt` ou l'image de base dans `Dockerfile`, puis revalider les tests (`pytest`) et le scan Trivy. |
| **Trivy sans correctif (`unfixed`)** | **Surveiller / Risque accepté temporairement** | Filtré via `ignore-unfixed: true` dans `security.yml`, documenté et réévalué à chaque mise à jour de la base Trivy. |
| **Argo CD `Degraded` sur HPA** | **Faux positif d'infrastructure locale** | Causé par l'absence de `metrics-server` sur `kind` (`cpu: <unknown>/50%`), vérifié via `kubectl -n capstone get deploy` (`2/2` Ready). |

---

## 8. Pièges Fréquents et Reproduction Pas-à-Pas

- **Piège 1 — Ignorer des alertes sans justification :** toute exception (`.trivyignore` ou `.gitleaksignore`) doit être justifiée par écrit et datée.
- **Piège 2 — Dépôt privé et Argo CD :** un dépôt privé nécessite la configuration d'identifiants (HTTPS token ou clé SSH) dans Argo CD ; ici le dépôt est public.
- **Piège 3 — Mot de passe admin initial d'Argo CD :** récupérer le secret `argocd-initial-admin-secret` uniquement pour la première connexion et le changer immédiatement.
- **Piège 4 — `targetRevision: main` :** tant que la branche de travail n'est pas mergée sur `main`, Argo CD synchronise l'état précédent de `main`.

### Commandes de reproduction complètes
```powershell
# 1. Scans locaux équivalents à la CI
docker build -t capstone-api:ci .
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:latest detect --source="/repo" --no-banner
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity CRITICAL,HIGH --ignore-unfixed capstone-api:ci
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/syft:latest capstone-api:ci -o cyclonedx-json > sbom.json

# 2. Déploiement et vérification Argo CD sur kind
kubectl apply -f argocd/application.yaml
kubectl -n argocd get applications
kubectl -n capstone get deploy,pods,hpa
```
