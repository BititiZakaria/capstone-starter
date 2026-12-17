# TP 9 : Prometheus, Grafana et Incident Simulé

**Auteur :** Zakaria BITITI  
**Formation :** Master 2 IS2IA — 5ème Année (DevOps et IA, Année 2026–2027)  
**Enseignant :** Dr. Y. Mekouar — ESISA  
**Dépôt GitHub :** [BititiZakaria/capstone-starter](https://github.com/BititiZakaria/capstone-starter)  
**Branche de travail :** `feature/observability-prometheus-grafana`  
**Interfaces locales actives :** API (`http://localhost:8000`), Prometheus (`http://localhost:9090`), Grafana (`http://localhost:3000`)  

---

## Sommaire
1. [Objectifs du TP et Étape du Fil Rouge (S9)](#1-objectifs-du-tp-et-étape-du-fil-rouge-s9)
2. [Les Trois Piliers de l'Observabilité](#2-les-trois-piliers-de-lobservabilité)
3. [Déploiement de la Pile de Monitoring (`docker-compose.yml` & `monitoring/`)](#3-déploiement-de-la-pile-de-monitoring-docker-composeyml--monitoring)
   - [Vérification de la Collecte dans Prometheus (Exercice 1)](#vérification-de-la-collecte-dans-prometheus-exercice-1)
4. [SLI, SLO, Budget d'Erreur et 3 Requêtes PromQL (Exercices 2 et 3)](#4-sli-slo-budget-derreur-et-3-requêtes-promql-exercices-2-et-3)
5. [Tableau de Bord Grafana à 3 Panneaux (Barème)](#5-tableau-de-bord-grafana-à-3-panneaux-barème)
6. [Alerte `HighErrorRate` (`monitoring/alerts.yml`) et Simulation d'Incident (Exercice 4)](#6-alerte-higherrorrate-monitoringalertsyml-et-simulation-dincident-exercice-4)
7. [Postmortem d'Incident (1 Page — Barème)](#7-postmortem-dincident-1-page--barème)
8. [Exercice IA : Résumé de Logs Comparé à l'Analyse Humaine (Exercice 5)](#8-exercice-ia--résumé-de-logs-comparé-à-lanalyse-humaine-exercice-5)
9. [Pièges Fréquents et Reproduction Pas-à-Pas](#9-pièges-fréquents-et-reproduction-pas-à-pas)

---

## 1. Objectifs du TP et Étape du Fil Rouge (S9)

Ce TP correspond à l'étape **S9 : tableau de bord Prometheus/Grafana (3 SLI), une alerte, un incident simulé et un postmortem** du fil rouge.

Les objectifs réalisés et vérifiés en direct sur la pile Docker Compose :
- Superviser l'API FastAPI (`capstone-api`) avec **Prometheus** (scraping sur `/metrics`) et **Grafana** (provisionnement automatique de la source et du tableau de bord).
- Définir **3 SLI** (trafic, taux d'erreurs 5xx, latence p95), un **SLO** et son **budget d'erreur**.
- Configurer la règle d'alerte **`HighErrorRate`** dans [`monitoring/alerts.yml`](../../monitoring/alerts.yml) et recharger Prometheus à chaud.
- Provoquer un incident par injection de **200 requêtes en erreur (`/error`)**, constater le passage de l'alerte à l'état **`firing`**, analyser les métriques/logs et rédiger un **postmortem structuré**.

---

## 2. Les Trois Piliers de l'Observabilité

| Pilier | Rôle technique | Implémentation dans le fil rouge |
| :--- | :--- | :--- |
| **Métriques** (*Metrics*) | Séries temporelles numériques agrégées à faible coût (compteurs, jauges, histogrammes) pour alerter et suivre les SLI/SLO. | `http_requests_total` (Counter) et `http_request_duration_seconds` (Histogram) exposés sur `/metrics` et collectés par **Prometheus**. |
| **Logs** (*Logging*) | Événements textuels ou JSON horodatés décrivant chaque requête ou exception applicative pour comprendre le *pourquoi* d'une panne. | Flux stdout d'Uvicorn (`docker compose logs api`) retraçant les codes HTTP `200`, `307`, `500`. |
| **Traces** (*Tracing*) | Suivi distribué de bout en bout du cheminement d'une requête à travers plusieurs microservices (API → DB → Cache). | Contexte de latence inter-services (préparé via `opentelemetry-api` dans l'écosystème FastAPI). |

> [!WARNING]  
> **Piège fréquent évité (Cardinalité des métriques) :** Dans [`app/main.py`](../../app/main.py), les labels Prometheus sont strictement bornés : `["method", "path", "status"]`. On ne place **jamais** de labels à forte cardinalité (`user_id`, `request_id`, IP client) qui feraient exploser la RAM de Prometheus.

---

## 3. Déploiement de la Pile de Monitoring (`docker-compose.yml` & `monitoring/`)

La pile complète (`api`, `db`, `prometheus`, `grafana`) est orchestrée dans [`docker-compose.yml`](../../docker-compose.yml) :
- **`api`** : FastAPI sur le port `8000`, exposant `/metrics` et `/error`.
- **`db`** : PostgreSQL 16 Alpine avec healthcheck.
- **`prometheus`** : `prom/prometheus:latest` sur le port `9090` avec `--web.enable-lifecycle` (permettant le rechargement à chaud `/-/reload`) et montage de `prometheus.yml` + `alerts.yml`.
- **`grafana`** : `grafana/grafana:latest` sur le port `3000` avec provisionnement automatique de la datasource Prometheus (`http://prometheus:9090`) et du dashboard 3 SLI.

> [!IMPORTANT]  
> **Piège Compose :** Dans [`monitoring/prometheus.yml`](../../monitoring/prometheus.yml), la cible est `targets: ["api:8000"]` (nom du service Docker Compose sur le réseau interne) et **non** `localhost:8000` (qui pointerait sur le conteneur Prometheus lui-même).

### Vérification de la Collecte dans Prometheus (Exercice 1)

```powershell
docker compose up -d --build
docker compose ps
```
```text
NAME                            IMAGE                    SERVICE      STATUS
capstone-starter-api-1          capstone-starter-api     api          Up (healthy)
capstone-starter-db-1           postgres:16-alpine       db           Up (healthy)
capstone-starter-grafana-1      grafana/grafana:latest   grafana      Up
capstone-starter-prometheus-1   prom/prometheus:latest   prometheus   Up
```

Contrôle de la cible sur `http://localhost:9090/api/v1/targets` (équivalent de l'onglet *Status > Targets*) :
```text
scrapePool   health scrapeUrl               lastError
----------   ------ ---------               ---------
capstone-api up     http://api:8000/metrics
```
La cible `capstone-api` est bien **`up`** sans erreur.

---

## 4. SLI, SLO, Budget d'Erreur et 3 Requêtes PromQL (Exercices 2 et 3)

### Définition des SLI / SLO / Error Budget
- **SLO Disponibilité :** **99,9 %** des requêtes HTTP doivent réussir (statut non-`5xx`) sur une fenêtre glissante de 30 jours.
- **Budget d'erreur (*Error Budget*) :** `100 % - 99,9 % = 0,1 %` d'erreurs tolérées, soit environ **43 minutes** d'indisponibilité totale par mois. Tant que le budget n'est pas épuisé, l'équipe peut livrer de nouvelles fonctionnalités rapidement ; s'il est dépassé, priorité absolue à la fiabilité.
- **SLO Latence :** **95 %** des requêtes doivent répondre en moins de **200 ms** (`0,2 s`).

### Les 3 Requêtes PromQL Validées en Direct

| SLI | Requête PromQL | Valeur mesurée pendant l'incident |
| :--- | :--- | :--- |
| **SLI 1 — Trafic (RPS)** | `sum(rate(http_requests_total[5m]))` | **`0.442 req/s`** |
| **SLI 2 — Taux d'erreurs 5xx (%)** | `sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) * 100` | **`66.71 %`** (via Grafana proxy : `66.77 %`) |
| **SLI 3 — Latence p95 (s)** | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` | **`0.00882 s`** (**8,8 ms**) |

---

## 5. Tableau de Bord Grafana à 3 Panneaux (Barème)

Grafana (`v13.4.0`) est provisionné automatiquement via [`monitoring/grafana/provisioning/`](../../monitoring/grafana/provisioning/datasources/prometheus.yml) et [`monitoring/grafana/dashboards/capstone-api.json`](../../monitoring/grafana/dashboards/capstone-api.json) :

```text
+---------------------------------------------------------------------------------------------------+
|  GRAFANA : Capstone API - Observabilité & 3 SLI (UID: capstone-sli, Refresh: 5s)                  |
|  Datasource : Prometheus (uid: prometheus, url: http://prometheus:9090, Default: true)           |
+---------------------------------+---------------------------------+-------------------------------+
|  [Panneau 1 : Traffic RPS]      |  [Panneau 2 : Erreurs 5xx (%)]  |  [Panneau 3 : Latence p95]    |
|  Requête :                      |  Requête :                      |  Requête :                    |
|  sum(rate(http_requests_total   |  rate(...{status=~"5.."}) /     |  histogram_quantile(0.95,     |
|  [1m]))                         |  rate(...) * 100                |  rate(..._bucket[1m]))        |
|                                 |  Seuil alerte rouge : >= 5%     |  Unité : secondes (s)         |
|  Pic observé : 0.442 req/s      |  Pic observé : 66.77 % [ROUGE]  |  Mesure : 0.0088 s (8,8 ms)   |
+---------------------------------+---------------------------------+-------------------------------+
```

Vérification API directe de Grafana (`http://localhost:3000`) :
- Santé Grafana (`/api/health`) : `database: ok`, `version: 13.4.0`
- Dashboard chargé (`/api/dashboards/uid/capstone-sli`) : `Capstone API - Observabilité & 3 SLI` (`panels_count: 3`)
- Proxy Grafana → Prometheus (`/api/datasources/proxy/uid/prometheus/api/v1/query`) : retourne `66.7711 %` en temps réel.

---

## 6. Alerte `HighErrorRate` (`monitoring/alerts.yml`) et Simulation d'Incident (Exercice 4)

### Fichier [`monitoring/alerts.yml`](../../monitoring/alerts.yml)

```yaml
groups:
  - name: api
    rules:
      - alert: HighErrorRate
        expr: >
          sum(rate(http_requests_total{status=~"5.."}[5m]))
          / sum(rate(http_requests_total[5m])) > 0.05
        for: 15s
        labels:
          severity: critical
          service: capstone-api
        annotations:
          summary: "Taux d'erreurs HTTP 5xx élevé sur capstone-api"
          description: "Le ratio d'erreurs 5xx dépasse 5% sur les 5 dernières minutes (valeur actuelle : {{ $value | humanizePercentage }})."
      - alert: HighLatencyP95
        expr: >
          histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m]))) > 0.5
        for: 1m
        labels:
          severity: warning
          service: capstone-api
        annotations:
          summary: "Latence p95 supérieure à 500ms sur capstone-api"
          description: "La latence p95 est de {{ $value }}s sur les 5 dernières minutes."
```

*(Note : en production, `for: 5m` évite les faux positifs sur micro-pics ; `for: 15s` avec `evaluation_interval: 15s` permet de valider le déclenchement réel durant le TP).*

### Rechargement à Chaud et Injection d'Erreurs

```powershell
# Rechargement de Prometheus (Étape 4)
Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:9090/-/reload" -Method Post
# StatusCode : 200

# Simulation d'incident : 200 requêtes vers /error (Étape 5)
1..200 | ForEach-Object { try { Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:8000/error" | Out-Null } catch {} }
```

### Preuve de l'Alerte Déclenchée (`/api/v1/alerts`)

```json
{
  "labels": {
    "alertname": "HighErrorRate",
    "service": "capstone-api",
    "severity": "critical"
  },
  "annotations": {
    "summary": "Taux d'erreurs HTTP 5xx élevé sur capstone-api",
    "description": "Le ratio d'erreurs 5xx dépasse 5% sur les 5 dernières minutes (valeur actuelle : 66.77%)."
  },
  "state": "firing",
  "activeAt": "2026-12-17T15:29:45.794683028Z",
  "value": "0.6677456071288507"
}
```

---

## 7. Postmortem d'Incident (1 Page — Barème)

| Champ | Détail |
| :--- | :--- |
| **ID Incident** | `INC-2026-1217-01` |
| **Titre** | Pic critique d'erreurs HTTP 500 sur l'API `capstone-api` (`HighErrorRate`) |
| **Date & Durée** | 17 décembre 2026, 15h29 UTC — Durée de détection : ~15s (alerte active à `15:29:45Z`) |
| **Sévérité** | SEV-1 (Critique — dépassement du seuil 5% avec **66,77 %** d'erreurs 5xx) |
| **Auteur / Responsable** | Zakaria BITITI (Équipe SRE / DevOps) |
| **Statut** | Résolu (Incident simulé analysé et documenté) |

### Résumé Exécutif
Le 17 décembre 2026 à 15h29 UTC, une rafale de 200 requêtes vers la route `/error` a provoqué une dégradation sévère de la disponibilité de l'API `capstone-api`. Le taux d'erreurs HTTP 5xx a atteint **66,77 %**, déclenchant l'alerte Prometheus `HighErrorRate` en 15 secondes. La latence p95 est restée nominale à **8,8 ms**, démontrant l'absence de saturation CPU/mémoire.

### Impact & Budget d'Erreur
- **Utilisateurs / Requêtes impactées :** 200 requêtes HTTP ont retourné `500 Internal Server Error`.
- **Consommation du SLO :** Le taux d'erreur de 66,77 % sur la fenêtre dépasse largement la tolérance mensuelle de 0,1 % ; en production, un tel incident déclencherait un gel des déploiements (*feature freeze*) jusqu'à stabilisation.

### Chronologie (Timeline UTC)
- `15:29:10` — Trafic nominal sur `/predict` et `/health` (200 OK).
- `15:29:15` — Début de la rafale de 200 requêtes HTTP sur `GET /error`.
- `15:29:30` — Prometheus scrape `/metrics/` (`http_requests_total{status="500"}` s'incrémente) ; `HighErrorRate` passe en état `pending`.
- `15:29:45` — Expiration du délai `for: 15s` : l'alerte `HighErrorRate` passe en état **`firing`** (ratio = `66.77 %`).
- `15:30:00` — Vérification croisée des logs `api` et des panneaux Grafana confirmant l'origine isolée sur `/error`.
- `15:30:15` — Fin du trafic d'erreur, retour progressif à la normale.

### Cause Racine (*Root Cause*)
L'endpoint `/error` dans `app/main.py` lève systématiquement une exception `HTTPException(status_code=500, detail="erreur simulee (TP 9)")`. L'absence de garde-fou (rate-limiting ou suppression de la route de test en production) permet à un client unique de saturer le ratio d'erreurs global.

### Plan d'Actions Correctives et Préventives
1. **[P0 — Immédiat]** Désactiver ou protéger la route de test `/error` lorsque `APP_ENV=production`.
2. **[P1 — Court terme]** Configurer Alertmanager pour router les alertes `severity: critical` vers Slack/Teams et PagerDuty.
3. **[P2 — Moyen terme]** Mettre en place un *rate limiting* (ex: SlowAPI / Ingress NGINX) et conserver `for: 5m` en production pour filtrer les micro-coupures.

---

## 8. Exercice IA : Résumé de Logs Comparé à l'Analyse Humaine (Exercice 5)

Conformément à la règle d'or : **« L'IA propose, l'humain valide — toujours exécuter lint, tests et plan. »**

### Logs Bruts Capturés (`docker compose logs api --tail 15`)
```text
api-1  | INFO:     172.19.0.1:34166 - "GET /error HTTP/1.1" 500 Internal Server Error
api-1  | INFO:     172.19.0.4:33030 - "GET /metrics HTTP/1.1" 307 Temporary Redirect
api-1  | INFO:     172.19.0.4:33030 - "GET /metrics/ HTTP/1.1" 200 OK
api-1  | INFO:     127.0.0.1:51044 - "GET /health HTTP/1.1" 200 OK
```

### Comparaison : Résumé IA vs Analyse Humaine
1. **Résumé proposé par l'IA :**  
   *"Présence massive d'erreurs 500 sur `/error` depuis l'IP passerelle Docker `172.19.0.1`. Le scraping `/metrics` subit une redirection 307 vers `/metrics/` avant de réussir en 200 OK. Le healthcheck local `127.0.0.1` sur `/health` est sain (200 OK)."*
2. **Validation et complément humain :**  
   - **Exactitude confirmée :** L'IA identifie correctement la séparation entre trafic client (`172.19.0.1`), scraping Prometheus (`172.19.0.4`), et sonde `HEALTHCHECK` interne (`127.0.0.1`).
   - **Explication technique ajoutée par l'humain :** Le `307 Temporary Redirect` sur `/metrics` provient du montage ASGI Starlette (`app.mount("/metrics", make_asgi_app())`) qui attend un slash final `/metrics/` — sans impact sur Prometheus qui suit automatiquement les redirections, mais optimisable en configurant `metrics_path: /metrics/` pour diviser par deux le nombre de requêtes de scraping.
   - **Vérification locale :** `ruff check .` et `pytest -q` exécutés et validés après modifications.

---

## 9. Pièges Fréquents et Reproduction Pas-à-Pas

### Pièges Fréquents Vérifiés
1. **Nom de service Compose :** Toujours cibler `api:8000` dans `prometheus.yml`, jamais `localhost:8000`.
2. **Mot de passe Grafana :** Le couple `admin/admin` est configuré via `${GRAFANA_ADMIN_PASSWORD:-admin}` pour le TP uniquement — à modifier impérativement via variable d'environnement sécurisée hors TP.
3. **Faible cardinalité :** Ne jamais ajouter de labels non bornés (`user_id`, `email`, `uuid`) aux métriques Prometheus.

### Reproduction Pas-à-Pas

```powershell
# 1. Démarrer la pile complète (API + DB + Prometheus + Grafana)
docker compose up -d --build

# 2. Vérifier que la cible capstone-api est UP dans Prometheus
# http://localhost:9090/targets

# 3. Ouvrir Grafana (admin / admin) et consulter le dashboard pré-provisionné
# http://localhost:3000/d/capstone-sli

# 4. Simuler l'incident (200 erreurs) et observer HighErrorRate passer en FIRING
1..200 | ForEach-Object { try { Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:8000/error" | Out-Null } catch {} }

# 5. Arrêter proprement la pile en fin de démonstration
docker compose down
```

---
*Livrable réalisé dans le cadre du module DevOps et IA — ESISA 2026–2027.*
