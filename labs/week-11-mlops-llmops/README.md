# TP 11 : Suivi MLflow et API LLM sur Kubernetes

**Auteur :** Zakaria BITITI  
**Formation :** Master 2 IS2IA — 5ème Année (DevOps et IA, Année 2026–2027)  
**Enseignant :** Dr. Y. Mekouar — ESISA  
**Dépôt GitHub :** [BititiZakaria/capstone-starter](https://github.com/BititiZakaria/capstone-starter)  
**Branche de travail :** `feature/mlops-llmops`  
**Cluster local :** `kind` (`devops-control-plane`), namespace `capstone`

---

## Sommaire
1. [Objectifs du TP et Étape du Fil Rouge (S11)](#1-objectifs-du-tp-et-étape-du-fil-rouge-s11)
2. [Cycle MLOps vs DevOps Classique](#2-cycle-mlops-vs-devops-classique)
3. [Suivi d'Expériences avec MLflow et Comparaison de 2 Runs (Exercice 1)](#3-suivi-dexpériences-avec-mlflow-et-comparaison-de-2-runs-exercice-1)
4. [Seuil de Qualité en CI (`ml-quality-gate`) (Exercice 2)](#4-seuil-de-qualité-en-ci-ml-quality-gate-exercice-2)
5. [Versioning des Données avec DVC (`data/train.csv`)](#5-versioning-des-données-avec-dvc-datatraincsv)
6. [Déploiement d'Ollama sur Kubernetes (`k8s/ollama.yaml`) et Limite Mémoire (Exercice 3)](#6-déploiement-dollama-sur-kubernetes-k8sollamayaml-et-limite-mémoire-exercice-3)
7. [Endpoint `/ask` (`app/main.py`) et Mesures sur 20 Requêtes (Exercice 4)](#7-endpoint-ask-appmainpy-et-mesures-sur-20-requêtes-exercice-4)
8. [Exercice 5 (IA) : Optimisation Proposée et Benchmark Avant/Après](#8-exercice-5-ia--optimisation-proposée-et-benchmark-avantaprès)
9. [Pièges Fréquents et Reproduction Pas-à-Pas](#9-pièges-fréquents-et-reproduction-pas-à-pas)

---

## 1. Objectifs du TP et Étape du Fil Rouge (S11)

Ce TP correspond à l'étape **S11 : endpoint modèle/LLM avec suivi MLflow ; mesure de latence et de coût (tokens)** du fil rouge :
- Tracer des expériences ML avec **MLflow** ([`ml/train.py`](../../ml/train.py)) et comparer deux modèles (`logreg` vs `random_forest`).
- Versionner le jeu de données [`data/train.csv`](../../data/train.csv) avec **DVC** (`data/train.csv.dvc`).
- Déployer **Ollama** sur `kind` via [`k8s/ollama.yaml`](../../k8s/ollama.yaml) avec limites mémoire (`2Gi`) et prévoir le **Plan B** local si la RAM machine est insuffisante.
- Exposer l'endpoint **`POST /ask`** dans [`app/main.py`](../../app/main.py), redéployer `capstone-api:0.2` sur `kind` et mesurer la latence (médiane, **p95**) et les tokens sur **20 requêtes**.

---

## 2. Cycle MLOps vs DevOps Classique

| Dimension | DevOps Classique | MLOps / LLMOps |
| :--- | :--- | :--- |
| **Artefacts versionnés** | Code source + image Docker | Code + **Données** (DVC) + **Modèles / Hyperparamètres** (MLflow) |
| **Tests en CI** | Lint (`ruff`) + tests unitaires (`pytest`) | Lint + tests + **seuil de qualité modèle** (`accuracy >= 0.85`) |
| **Déploiement & Coût** | CPU/RAM, latence HTTP | CPU/RAM + **latence d'inférence (p95)** + **coût en tokens** (`tokens_in`, `tokens_out`) |
| **Dérive (*Drift*)** | Dérive de configuration (Argo CD) | Dérive des données (*data drift*) et de performance modèle |

---

## 3. Suivi d'Expériences avec MLflow et Comparaison de 2 Runs (Exercice 1)

Le script [`ml/train.py`](../../ml/train.py) lance deux runs dans l'expérience MLflow **`capstone`** (`http://localhost:5000`) sur le jeu de données Iris :

| Run (`runName`) | Modèle (`params.model`) | `accuracy` | `f1_macro` | Statut MLflow |
| :--- | :--- | :---: | :---: | :---: |
| **`logreg`** | `LogisticRegression(max_iter=200, C=1.0)` | **`1.0000`** | **`1.0000`** | `FINISHED` |
| **`random_forest`** | `RandomForestClassifier(n_estimators=50, max_depth=4)` | `0.9667` | `0.9574` | `FINISHED` |

Commandes exécutées :
```powershell
mlflow server --host 0.0.0.0 --port 5000 --backend-store-uri sqlite:///mlflow.db
python ml/train.py
```

---

## 4. Seuil de Qualité en CI (`ml-quality-gate`) (Exercice 2)

Dans [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), le job **`ml-quality-gate`** exécute `python ml/train.py` avec `MLFLOW_TRACKING_URI=file:./mlruns` et `MIN_ACCURACY=0.85`.  
Si le meilleur modèle n'atteint pas `0.85`, le script retourne le code de sortie `1` et bloque le pipeline CI.

Résultat observé :
```text
QUALITY GATE PASSED: best_acc=1.0000 >= 0.8500
```

---

## 5. Versioning des Données avec DVC (`data/train.csv`)

Le jeu de données [`data/train.csv`](../../data/train.csv) est initialisé et suivi avec DVC :
```powershell
dvc init
dvc add data/train.csv
```
Fichiers générés et versionnés dans Git :
- [`.dvc/config`](../../.dvc/config) et [`.dvc/.gitignore`](../../.dvc/.gitignore)
- [`data/train.csv.dvc`](../../data/train.csv.dvc) (empreinte MD5 du dataset) et [`data/.gitignore`](../../data/.gitignore)

---

## 6. Déploiement d'Ollama sur Kubernetes (`k8s/ollama.yaml`) et Limite Mémoire (Exercice 3)

Le manifeste [`k8s/ollama.yaml`](../../k8s/ollama.yaml) déploie le `Deployment/ollama` et le `Service/ollama` (`ClusterIP`, port `11434`) avec des limites de ressources explicites :
- `requests`: `cpu: 250m`, `memory: 512Mi`
- `limits`: `cpu: 1000m`, `memory: 2Gi`

> [!NOTE]
> **Observation sur l'environnement local (Plan B activé) :**  
> La machine hôte disposant de **7,67 Go de RAM totale** (**0,84 Go libre** au moment du TP, et **3,66 Go** alloués à Docker Desktop), le téléchargement complet de l'image `ollama/ollama:latest` dans `kind` a dépassé le délai de 5 minutes (`ContainerCreating` timeout).  
> Conformément au **Plan B** du TP, [`app/main.py`](../../app/main.py) bascule automatiquement sur le mode local **`plan-b`** (`sklearn-plan-b`) tout en conservant la même interface `/ask`, le suivi de latence et le comptage de tokens.

---

## 7. Endpoint `/ask` (`app/main.py`) et Mesures sur 20 Requêtes (Exercice 4)

L'endpoint `POST /ask?prompt=...` a été ajouté dans [`app/main.py`](../../app/main.py), testé via `pytest` (`5 passed`) et `ruff check` (`All checks passed!`), puis empaqueté dans `capstone-api:0.2` et chargé dans `kind` :

```powershell
docker build -t capstone-api:0.2 .
kind load docker-image capstone-api:0.2 --name devops
kubectl -n capstone set image deploy/capstone-api api=capstone-api:0.2
kubectl -n capstone port-forward deploy/capstone-api 8080:8000
```

Mesures sur **20 requêtes** `POST http://localhost:8080/ask?prompt=bonjour` :

| Indicateur | Valeur mesurée (état initial) |
| :--- | :---: |
| Nombre de requêtes | `20` |
| Mode / Modèle | `plan-b` (`sklearn-plan-b`) |
| Latence minimale | `0.0026 s` |
| **Latence médiane** | **`1.0182 s`** |
| **Latence p95** | **`1.0332 s`** |
| Latence maximale | `1.0334 s` |
| Tokens moyens / requête | **`6`** (`tokens_in` + `tokens_out`) |

---

## 8. Exercice 5 (IA) : Optimisation Proposée et Benchmark Avant/Après

> [!IMPORTANT]
> **Règle appliquée :** *L'IA propose, l'humain valide — toujours exécuter lint, tests et plan.*

- **Diagnostic :** La latence médiane de `1.0182 s` provenait de la tentative de connexion synchrone à `http://ollama:11434/api/generate` avant de basculer sur le Plan B lorsque le pod Ollama n'est pas prêt.
- **Optimisation proposée :** Activer `USE_LOCAL_FALLBACK=1` sur le déploiement lorsqu'aucun nœud Ollama n'est disponible (court-circuitant l'attente réseau) tout en conservant `requests.post` actif dès qu'Ollama est prêt.
- **Validation humaine :** `ruff check` (`0` erreur), `pytest` (`5 passed`), puis nouveau benchmark de **20 requêtes** après redéploiement :

| Métrique (20 requêtes `/ask`) | Avant optimisation | Après optimisation (`USE_LOCAL_FALLBACK=1`) | Gain |
| :--- | :---: | :---: | :---: |
| **Médiane** | `1.0182 s` | **`0.0000 s`** (`< 0.1 ms`) | **-100 %** |
| **p95** | `1.0332 s` | **`0.0001 s`** | **-99,99 %** |
| **Max** | `1.0334 s` | **`0.0001 s`** | **-99,99 %** |
| **Tokens moyens** | `6` | `6` | Identique |

---

## 9. Pièges Fréquents et Reproduction Pas-à-Pas

- **Piège 1 — Téléchargement modèle / image LLM :** pré-télécharger `llama3.2:1b` avant la séance et dimensionner la RAM Docker (`>= 4 Go` libres pour Ollama + `llama3.2:1b`).
- **Piège 2 — Argo CD `selfHeal: true` :** lors d'un test impératif `kubectl set image ... capstone-api:0.2` avant merge sur `main`, Argo CD restaure automatiquement l'image `0.1` depuis `main` ; mettre à jour [`k8s/deployment.yaml`](../../k8s/deployment.yaml) dans Git et merger la PR.
- **Piège 3 — Confidentialité :** ne jamais envoyer de données sensibles ou secrets dans les prompts vers un LLM externe.
