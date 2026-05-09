# Implémentation du Digital Twin dans ce Projet 5G

## Architecture Globale

Le digital twin est implémenté comme un **système de simulation temporel** qui crée une réplique virtuelle du réseau 5G pour l'analyse et l'optimisation.

## Composants Principaux

### 1. **Backend API - `digital_twin.py`**
- **Endpoint principal** : `/api/v1/digital-twin/simulate/{project_id}`
- **Fonctionnalités** :
  - Simulation temporelle avec plusieurs pas de temps (steps)
  - Gestion des profils de mobilité des UEs (random_waypoint, grid)
  - Intégration avec AI Engine pour la simulation RF
  - Calibration automatique des paramètres RF

### 2. **Orchestrateur - `orchestrator.py`**
- **Rôle** : Coordonne la simulation entre différents composants
- **Fonctions clés** :
  - `simulate_digital_twin()` : Point d'entrée principal
  - Interface avec Free5GC (réseau 5G réel ou simulé)
  - Interface avec UERANSIM (équipements radio)
  - Calcul des métriques d'erreur et ajustement des paramètres

### 3. **Modèle de Données - `DigitalTwinSeries`**
```python
class DigitalTwinSeries:
    project_id: UUID
    scenario_name: str
    heatmap_series: list      # Cartes de couverture RF par pas de temps
    ue_tracks: list          # Trajectoires des UEs mobiles
    kpi_series: list        # Indicateurs de performance temporels
    summary: dict           # Résumé statistique
    free5gc_mock_kpi: dict # KPI du réseau réel
```

## Flux de Simulation

### 1. **Initialisation**
- Récupération de la configuration des gNodeB depuis la base
- Calcul du bounding box du projet
- Chargement des profils de calibration précédents

### 2. **Simulation RF Temporelle**
```python
# Appel à l'AI Engine
response = await client.post(f"{ai_engine_url}/rf/simulate-temporal", {
    "gnodeb_plans": layout,
    "steps": 24,           # 24 pas de temps (ex: 24 heures)
    "ue_count": 10,         # 10 équipements utilisateurs
    "mobility_model": "random_waypoint"
})
```

### 3. **Orchestration Digital Twin**
- **État** : `DigitalTwinState` maintient l'état courant de la simulation
- **Validation** : Comparaison avec réseau réel via Free5GC
- **Calibration** : Ajustement automatique des paramètres RF

### 4. **Stockage des Résultats**
- Séries temporelles des heatmaps RF
- Trajectoires complètes des UEs avec positions et serveurs
- Séries temporelles des KPI (débit, latence, handovers)

## Modes de Fonctionnement

### **Mode "auto"**
- Détection automatique de l'environnement Free5GC
- Validation avec réseau réel si disponible
- Mock automatique si réseau non accessible

### **Mode "mock"**
- Simulation pure avec KPI synthétiques
- Idéal pour développement et tests

### **Mode "real"**
- Intégration complète avec infrastructure 5G
- Validation croisée avec métriques réseau

## Interfaces API

### **Simulation**
```http
POST /api/v1/digital-twin/simulate/{project_id}
?scenario_name=Scenario+A&steps=24&ue_count=10&mobility_model=random_waypoint
```

### **Récupération Heatmap**
```http
GET /api/v1/digital-twin/heatmap/{project_id}?t=0&scenario_name=Scenario+A
# Retourne {"heatmap": {...}, "ues": {"positions": [...], "best_server": [...]}}
```

### **Streaming Temps Réel**
```http
GET /api/v1/digital-twin/stream/{project_id}
# Server-Sent Events pour KPI en temps réel
```

## Calibration Intégrée

### **Processus Itératif**
1. **Simulation** → Génération des prédictions RF
2. **Validation** → Comparaison avec métriques réseau réel
3. **Calcul Erreur** → `compute_error_metrics()`
4. **Ajustement** → `adjust_rf_parameters()`
5. **Répétition** → Jusqu'à convergence

### **Métriques d'Erreur**
- RSRP error (dB)
- Throughput error (Mbps)
- Handover success rate
- Coverage percentage

## Intégration Frontend

### **Visualisation**
- Heatmaps RF animées dans Cesium
- Trajectoires des UEs en temps réel
- Tableaux de bord KPI dynamiques

### **Contrôle**
- Démarrage/arrêt simulation
- Contrôle de la lecture temporelle
- Configuration des scénarios

## Avantages de cette Implémentation

1. **Scalabilité** : Supporte jusqu'à 500 UEs et 200 pas de temps
2. **Flexibilité** : Multi-modèles de mobilité et scénarios
3. **Précision** : Calibration automatique basée sur données réelles
4. **Interopérabilité** : Intégration Free5GC/UERANSIM standard
5. **Performance** : Stockage optimisé avec JSONB PostgreSQL

Cette architecture permet de créer une **réplique virtuelle complète** du réseau 5G qui peut être utilisée pour l'optimisation, la prédiction et la planification sans impacter le réseau réel.
