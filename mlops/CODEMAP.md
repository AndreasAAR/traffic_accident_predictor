# MLOps Subsystem Code Map (`mlops/`)

## 1. Directory Structure & Key Files

```
mlops/
├── mlflow.db                # SQLite database storing MLflow runs, metrics, and parameters
├── artifacts/               # Serialized LightGBM models, SHAP plots, and feature tables
├── schemas/                 # Pydantic data contract definitions
│   ├── smhi_schema.py       # Weather boundary validator (temp, pcat, wind)
│   └── polisen_schema.py    # Police incident schema & coordinate validator
└── monitor.py               # Evidently AI drift detector & rolling deviance auditor
```

---

## 2. Component & Artifact Catalog

| Artifact | Type | Description |
| :--- | :--- | :--- |
| `mlops/mlflow.db` | SQLite DB | Stores experiment runs, parameters, and evaluation metrics |
| `mlops/artifacts/` | Directory | Model binaries (`model.pkl`), SHAP plots (`shap_summary.png`) |
| `schemas/smhi_schema.py` | Python / Pydantic | Asserts physical weather ranges ($[-50, +50]^\circ\text{C}$, $\text{pcat} \in [0,6]$) |
| `schemas/polisen_schema.py` | Python / Pydantic | Asserts ISO timestamps and valid Swedish bounding box coordinates |
| `monitor.py` | Python Script | Evaluates Population Stability Index (PSI) and 7-day Poisson deviance drift |

---

## 3. Essential MLOps Commands

```bash
# Launch MLflow UI backed by local SQLite
mlflow server --backend-store-uri sqlite:///mlops/mlflow.db --default-artifact-root ./mlops/artifacts --port 5000

# Run drift audit and write metrics to SQLite
python mlops/monitor.py
```
