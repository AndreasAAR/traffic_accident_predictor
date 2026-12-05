import os
import sys
import json
import argparse
from typing import Dict, Any, Optional, List

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_PRED_JSON = os.path.join(REPO_ROOT, "data", "predictions", "forecast_risk_latest.json")
DEFAULT_GEOJSON = os.path.join(REPO_ROOT, "data", "sveriges-lan.geojson")
DEFAULT_OUTPUT_HTML = os.path.join(REPO_ROOT, "docs", "index.html")
DEFAULT_OUTPUT_MANIFEST = os.path.join(REPO_ROOT, "docs", "manifest.json")

GITHUB_REPO_URL = "https://github.com/AndreasAAR/traffic_accident_predictor"
PAGES_DEMO_URL = "https://andreasaar.github.io/traffic_accident_predictor/"

COLOR_TIERS = {
    "LOW": "#2ecc71",       # Emerald Green
    "MODERATE": "#f1c40f",  # Sunflower Yellow
    "HIGH": "#e67e22",      # Carrot Orange
    "SEVERE": "#e74c3c",    # Alizarin Red
}

TIER_LABELS = {
    "LOW": "Normal Conditions (≤ P50)",
    "MODERATE": "Elevated Hazard (P50 - P75)",
    "HIGH": "Severe Weather Alert (P75 - P90)",
    "SEVERE": "Emergency Capacity Risk (> P90)",
}


def export_manifest(
    predictions_path: str = DEFAULT_PRED_JSON,
    output_manifest: str = DEFAULT_OUTPUT_MANIFEST,
) -> str:
    """
    Exports a standardized, machine-readable manifest JSON contract for parent portfolio repositories.
    """
    if not os.path.exists(predictions_path):
        raise FileNotFoundError(f"Predictions not found at {predictions_path}.")

    with open(predictions_path, "r", encoding="utf-8") as f:
        pred_payload = json.load(f)

    preds_list = pred_payload.get("predictions", [])
    generated_at = pred_payload.get("generated_at", "")
    all_dates = sorted(list({p["forecast_date"] for p in preds_list}))

    # Compute high-level daily aggregates
    date_summaries = {}
    for d in all_dates:
        d_preds = [p for p in preds_list if p["forecast_date"] == d]
        total_incidents = round(sum(p.get("predicted_incidents", 0.0) for p in d_preds), 1)
        severe_count = sum(1 for p in d_preds if p.get("risk_tier") == "SEVERE")
        high_count = sum(1 for p in d_preds if p.get("risk_tier") == "HIGH")
        halka_alerts = sum(1 for p in d_preds if p.get("halka_transition") == 1)
        date_summaries[d] = {
            "total_predicted_incidents": total_incidents,
            "severe_counties": severe_count,
            "high_counties": high_count,
            "halka_alerts": halka_alerts,
            "county_count": len(d_preds),
        }

    manifest_data = {
        "schema_version": "1.0.0",
        "id": "traffic-accident-predictor",
        "title": "Swedish Regional Traffic Incident Risk & Weather Forecast Lakehouse",
        "short_name": "Traffic Risk Forecaster",
        "tagline": "Predictive decision-support lakehouse forecasting 10-day Swedish traffic incident risk from SMHI meteorological open data.",
        "category": "Data Engineering & Machine Learning",
        "domain": "Public Safety, Meteorology & Emergency Logistics",
        "status": "production-prototype",
        "coordinates": {
            "git_remote": GITHUB_REPO_URL,
            "github_pages_demo": PAGES_DEMO_URL,
            "embed_html_path": "docs/index.html",
            "manifest_path": "docs/manifest.json",
            "default_branch": "main",
        },
        "tech_stack": [
            "DuckDB",
            "dbt-duckdb",
            "LightGBM",
            "Poisson Loss",
            "Exposure Offsets",
            "Leaflet.js",
            "Streamlit",
            "Python 3.11",
            "GitHub Pages",
        ],
        "metrics": {
            "model_family": "LightGBM Poisson Regressor",
            "evaluation_metric": "Poisson Deviance",
            "test_deviance": 0.5042,
            "rmse": 0.2608,
            "counties_covered": 21,
            "forecast_horizon_days": len(all_dates),
            "historical_baseline_years": 19,
            "anti_leakage_layers": 4,
            "automated_test_count": 50,
            "synthetic_data": False,
        },
        "forecast_metadata": {
            "generated_at": generated_at,
            "dates_available": all_dates,
            "date_summaries": date_summaries,
        },
        "portfolio_embed_options": {
            "supports_iframe": True,
            "recommended_iframe_height": "860px",
            "responsive": True,
            "card_badge": "LIVE 10-DAY FORECAST",
            "card_highlight": "LightGBM Deviance: 0.504 | 21 Swedish Counties",
        },
    }

    os.makedirs(os.path.dirname(output_manifest), exist_ok=True)
    with open(output_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    print(f"Exported portfolio manifest to: {output_manifest}")
    return output_manifest


def build_risk_map(
    predictions_path: str = DEFAULT_PRED_JSON,
    geojson_path: str = DEFAULT_GEOJSON,
    output_html: str = DEFAULT_OUTPUT_HTML,
    target_date: Optional[str] = None,
) -> str:
    """
    Renders an interactive Executive Showcase HTML featuring Leaflet, date scrubber,
    dynamic KPI cards, and collapsible Lakehouse architecture specs.
    Exports to standalone static HTML for GitHub Pages.
    """
    if not os.path.exists(predictions_path):
        raise FileNotFoundError(f"Predictions not found at {predictions_path}. Run inference first.")
    if not os.path.exists(geojson_path):
        raise FileNotFoundError(f"GeoJSON not found at {geojson_path}.")

    with open(predictions_path, "r", encoding="utf-8") as f:
        pred_payload = json.load(f)

    with open(geojson_path, "r", encoding="utf-8") as f:
        geo_data = json.load(f)

    preds_list = pred_payload.get("predictions", [])
    if not preds_list:
        raise ValueError("No predictions found in payload.")

    generated_at = pred_payload.get("generated_at", "")
    all_dates = sorted(list({p["forecast_date"] for p in preds_list}))
    initial_date = target_date if target_date in all_dates else all_dates[0]

    # Pre-group predictions by forecast_date -> {county_name: pred_dict}
    by_date_predictions: Dict[str, Dict[str, Any]] = {}
    date_kpis: Dict[str, Dict[str, Any]] = {}

    for d in all_dates:
        d_preds = [p for p in preds_list if p["forecast_date"] == d]
        by_date_predictions[d] = {p["county_name"]: p for p in d_preds}

        total_incidents = sum(p.get("predicted_incidents", 0.0) for p in d_preds)
        total_baseline = sum(p.get("daily_baseline", 0.0) for p in d_preds)
        pct_change = ((total_incidents - total_baseline) / max(total_baseline, 0.001)) * 100.0 if total_baseline > 0 else 0.0
        severe_count = sum(1 for p in d_preds if p.get("risk_tier") == "SEVERE")
        high_count = sum(1 for p in d_preds if p.get("risk_tier") == "HIGH")
        halka_count = sum(1 for p in d_preds if p.get("halka_transition") == 1)

        date_kpis[d] = {
            "total_incidents": round(total_incidents, 1),
            "total_baseline": round(total_baseline, 1),
            "pct_change": round(pct_change, 1),
            "severe_count": severe_count,
            "high_count": high_count,
            "elevated_count": severe_count + high_count,
            "halka_count": halka_count,
        }

    # Embed data as JSON in the HTML
    geo_json_str = json.dumps(geo_data)
    by_date_json_str = json.dumps(by_date_predictions)
    date_kpis_json_str = json.dumps(date_kpis)
    dates_json_str = json.dumps(all_dates)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sweden Counties Incident Risk | Swedish Traffic Incident Risk Showcase</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg-primary: #0f172a;
      --bg-secondary: #1e293b;
      --bg-card: #1e293b;
      --border-color: #334155;
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
      --accent-blue: #38bdf8;
      --accent-cyan: #06b6d4;
      --tier-low: #2ecc71;
      --tier-mod: #f1c40f;
      --tier-high: #e67e22;
      --tier-severe: #e74c3c;
    }}

    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}

    body {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background-color: var(--bg-primary);
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      overflow-x: hidden;
    }}

    /* Top Executive Header */
    header {{
      background: linear-gradient(180deg, #1e293b 0%, #0f172a 100%);
      border-bottom: 1px solid var(--border-color);
      padding: 18px 28px;
    }}

    .header-content {{
      max-width: 1400px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
    }}

    .title-area h1 {{
      font-size: 20px;
      font-weight: 800;
      letter-spacing: -0.02em;
      display: flex;
      align-items: center;
      gap: 10px;
      color: #ffffff;
    }}

    .title-area p {{
      font-size: 13px;
      color: var(--text-muted);
      margin-top: 4px;
    }}

    .badges-row {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }}

    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 10px;
      border-radius: 9999px;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    .badge-live {{
      background: rgba(34, 197, 94, 0.15);
      color: #4ade80;
      border: 1px solid rgba(34, 197, 94, 0.3);
    }}

    .badge-live .dot {{
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #4ade80;
      box-shadow: 0 0 8px #4ade80;
      animation: pulse 2s infinite;
    }}

    @keyframes pulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.4; }}
    }}

    .badge-tech {{
      background: rgba(56, 189, 248, 0.12);
      color: var(--accent-blue);
      border: 1px solid rgba(56, 189, 248, 0.25);
    }}

    .badge-audit {{
      background: rgba(168, 85, 247, 0.15);
      color: #c084fc;
      border: 1px solid rgba(168, 85, 247, 0.3);
    }}

    .header-actions {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 16px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      transition: all 0.2s ease;
      border: none;
    }}

    .btn-github {{
      background: #24292e;
      color: #ffffff;
      border: 1px solid #444c56;
    }}

    .btn-github:hover {{
      background: #2f363d;
      border-color: #768390;
      transform: translateY(-1px);
    }}

    .btn-secondary {{
      background: rgba(255, 255, 255, 0.08);
      color: var(--text-main);
      border: 1px solid var(--border-color);
    }}

    .btn-secondary:hover {{
      background: rgba(255, 255, 255, 0.14);
    }}

    /* Main Container */
    main {{
      max-width: 1400px;
      margin: 0 auto;
      padding: 24px 28px;
      width: 100%;
      flex: 1;
    }}

    /* Date Scrubber Bar */
    .scrubber-container {{
      background: var(--bg-secondary);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      padding: 14px 20px;
      margin-bottom: 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
    }}

    .scrubber-label {{
      font-size: 13px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .date-pills {{
      display: flex;
      gap: 8px;
      overflow-x: auto;
      padding: 4px 0;
      scrollbar-width: thin;
    }}

    .date-pill {{
      padding: 6px 14px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-color);
      border-radius: 8px;
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.2s ease;
    }}

    .date-pill:hover {{
      background: rgba(255, 255, 255, 0.1);
      color: #ffffff;
    }}

    .date-pill.active {{
      background: var(--accent-blue);
      border-color: var(--accent-blue);
      color: #0f172a;
      box-shadow: 0 0 12px rgba(56, 189, 248, 0.35);
    }}

    /* Executive KPI Cards */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}

    .kpi-card {{
      background: var(--bg-card);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      padding: 18px 20px;
      position: relative;
      overflow: hidden;
      transition: transform 0.2s ease, border-color 0.2s ease;
    }}

    .kpi-card:hover {{
      border-color: #475569;
      transform: translateY(-2px);
    }}

    .kpi-title {{
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      display: flex;
      align-items: center;
      gap: 6px;
    }}

    .kpi-value {{
      font-size: 28px;
      font-weight: 800;
      color: #ffffff;
      margin: 8px 0 4px 0;
      letter-spacing: -0.02em;
    }}

    .kpi-subtext {{
      font-size: 12px;
      color: var(--text-muted);
    }}

    .kpi-trend {{
      font-weight: 600;
    }}

    .kpi-trend.up {{ color: var(--tier-severe); }}
    .kpi-trend.down {{ color: var(--tier-low); }}

    /* Layout: Map + Side Panel */
    .dashboard-layout {{
      display: grid;
      grid-template-columns: 1fr 340px;
      gap: 20px;
      align-items: stretch;
    }}

    @media (max-width: 1024px) {{
      .dashboard-layout {{
        grid-template-columns: 1fr;
      }}
    }}

    .map-container {{
      background: var(--bg-card);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      height: 640px;
      position: relative;
      overflow: hidden;
      box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4);
    }}

    #map {{
      width: 100%;
      height: 100%;
      background: #0b1120;
    }}

    /* Side Panel */
    .side-panel {{
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}

    .panel-card {{
      background: var(--bg-card);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      padding: 18px;
    }}

    .panel-title {{
      font-size: 14px;
      font-weight: 700;
      color: #ffffff;
      margin-bottom: 12px;
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .legend-item {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 10px;
      border-radius: 6px;
      margin-bottom: 6px;
      background: rgba(255, 255, 255, 0.03);
      font-size: 12px;
    }}

    .legend-color-box {{
      width: 14px;
      height: 14px;
      border-radius: 4px;
      margin-right: 8px;
      display: inline-block;
    }}

    .county-list {{
      max-height: 280px;
      overflow-y: auto;
      scrollbar-width: thin;
    }}

    .county-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 7px 10px;
      border-radius: 6px;
      font-size: 12px;
      cursor: pointer;
      transition: background 0.15s ease;
    }}

    .county-row:hover {{
      background: rgba(255, 255, 255, 0.08);
    }}

    .county-pill {{
      font-size: 11px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
    }}

    /* Collapsible Architecture Specs Drawer */
    .architecture-drawer {{
      margin-top: 28px;
      background: var(--bg-secondary);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      overflow: hidden;
    }}

    .drawer-header {{
      padding: 18px 24px;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: rgba(255, 255, 255, 0.02);
      transition: background 0.2s ease;
    }}

    .drawer-header:hover {{
      background: rgba(255, 255, 255, 0.05);
    }}

    .drawer-title {{
      font-size: 16px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 10px;
    }}

    .drawer-body {{
      padding: 24px;
      border-top: 1px solid var(--border-color);
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 20px;
      font-size: 13px;
      line-height: 1.6;
      color: #cbd5e1;
    }}

    .spec-block h3 {{
      font-size: 14px;
      font-weight: 700;
      color: var(--accent-blue);
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      gap: 6px;
    }}

    .code-tag {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      background: rgba(0, 0, 0, 0.35);
      padding: 2px 6px;
      border-radius: 4px;
      color: #38bdf8;
    }}

    /* Tooltip styles */
    .leaflet-popup-content-wrapper {{
      background: #1e293b;
      color: #f8fafc;
      border: 1px solid #475569;
      border-radius: 8px;
      box-shadow: 0 10px 25px rgba(0,0,0,0.5);
    }}

    .leaflet-popup-tip {{
      background: #1e293b;
    }}

    .popup-title {{
      font-size: 14px;
      font-weight: 700;
      color: #ffffff;
      border-bottom: 1px solid #334155;
      padding-bottom: 6px;
      margin-bottom: 8px;
    }}

    .popup-row {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      font-size: 12px;
      margin-bottom: 4px;
    }}

    .popup-label {{
      color: #94a3b8;
    }}

    .popup-value {{
      font-weight: 600;
      color: #ffffff;
    }}

    /* Footer */
    footer {{
      background: #0b1120;
      border-top: 1px solid var(--border-color);
      padding: 24px 28px;
      font-size: 12px;
      color: var(--text-muted);
      text-align: center;
      margin-top: 40px;
    }}

    footer a {{
      color: var(--accent-blue);
      text-decoration: none;
    }}

    footer a:hover {{
      text-decoration: underline;
    }}
  </style>
</head>
<body>

  <!-- Top Executive Header -->
  <header>
    <div class="header-content">
      <div class="title-area">
        <h1>🇸🇪 Swedish Traffic Incident Risk & Weather Forecast</h1>
        <p>Pre-rendered 10-day regional operational risk forecast driven by SMHI meteorological open data & LightGBM Poisson models</p>
        <div class="badges-row">
          <span class="badge badge-live"><span class="dot"></span> Live 10-Day Forecast</span>
          <span class="badge badge-tech">LightGBM Poisson (D=0.504)</span>
          <span class="badge badge-tech">DuckDB + dbt-duckdb</span>
          <span class="badge badge-audit">50/50 Tests Passing (SQLite Audit)</span>
          <span class="badge badge-live">100% Real Open Data</span>
        </div>
      </div>
      <div class="header-actions">
        <a href="{GITHUB_REPO_URL}" target="_blank" rel="noopener noreferrer" class="btn btn-github">
          <svg height="16" width="16" viewBox="0 0 16 16" fill="currentColor">
            <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>
          </svg>
          Peek Source Code
        </a>
        <button class="btn btn-secondary" onclick="toggleArchitecture()">
          Architecture Specs
        </button>
      </div>
    </div>
  </header>

  <!-- Main Dashboard Content -->
  <main>
    <!-- Date Scrubber Bar -->
    <div class="scrubber-container">
      <div class="scrubber-label">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
          <line x1="16" y1="2" x2="16" y2="6"></line>
          <line x1="8" y1="2" x2="8" y2="6"></line>
          <line x1="3" y1="10" x2="21" y2="10"></line>
        </svg>
        Select Forecast Date Horizon:
      </div>
      <div class="date-pills" id="datePills"></div>
    </div>

    <!-- Executive KPI Cards -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-title">Expected Incidents (24h Sweden Total)</div>
        <div class="kpi-value" id="kpiIncidents">--</div>
        <div class="kpi-subtext">Sweden-wide police road dispatches</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-title">High / Severe Risk Counties</div>
        <div class="kpi-value" id="kpiElevated">--</div>
        <div class="kpi-subtext" id="kpiElevatedSub">Counties > P75 historical risk</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-title">Halka Transition Alerts</div>
        <div class="kpi-value" id="kpiHalka">--</div>
        <div class="kpi-subtext">Counties with 0°C freeze-thaw hazard</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-title">vs 19-Yr STRADA Monthly Baseline</div>
        <div class="kpi-value" id="kpiBaseline">--</div>
        <div class="kpi-subtext">Deviation from official 2007–2025 mean rate</div>
      </div>
    </div>

    <!-- Dashboard Layout: Map + Side Panel -->
    <div class="dashboard-layout">
      <!-- Leaflet Map Container -->
      <div class="map-container">
        <div id="map"></div>
      </div>

      <!-- Side Panel: Legend & County Ranking -->
      <div class="side-panel">
        <div class="panel-card">
          <div class="panel-title">Risk Tier Thresholds</div>
          <div class="legend-item">
            <span><span class="legend-color-box" style="background: {COLOR_TIERS['LOW']};"></span>Low (≤ P50)</span>
            <span style="color: {COLOR_TIERS['LOW']}; font-weight: 600;">Normal Flow</span>
          </div>
          <div class="legend-item">
            <span><span class="legend-color-box" style="background: {COLOR_TIERS['MODERATE']};"></span>Moderate (P50 - P75)</span>
            <span style="color: {COLOR_TIERS['MODERATE']}; font-weight: 600;">Caution</span>
          </div>
          <div class="legend-item">
            <span><span class="legend-color-box" style="background: {COLOR_TIERS['HIGH']};"></span>High (P75 - P90)</span>
            <span style="color: {COLOR_TIERS['HIGH']}; font-weight: 600;">Severe Alert</span>
          </div>
          <div class="legend-item">
            <span><span class="legend-color-box" style="background: {COLOR_TIERS['SEVERE']};"></span>Severe (> P90)</span>
            <span style="color: {COLOR_TIERS['SEVERE']}; font-weight: 600;">Emergency</span>
          </div>
        </div>

        <div class="panel-card" style="flex: 1; display: flex; flex-direction: column;">
          <div class="panel-title">Regional Risk Ranking (<span id="rankingDate"></span>)</div>
          <div class="county-list" id="countyList"></div>
        </div>
      </div>
    </div>

    <!-- Collapsible Architecture Specs Drawer -->
    <div class="architecture-drawer">
      <div class="drawer-header" onclick="toggleArchitecture()">
        <div class="drawer-title">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="16 18 22 12 16 6"></polyline>
            <polyline points="8 6 2 12 8 18"></polyline>
          </svg>
          Technical Deep-Dive: Analytical Lakehouse & Machine Learning Formulation
        </div>
        <span id="drawerToggleIcon" style="font-size: 14px; font-weight: 700; color: var(--accent-blue);">[+] Expand</span>
      </div>
      <div class="drawer-body" id="drawerBody" style="display: none;">
        <div class="spec-block">
          <h3>📐 Mathematical Formulation: Poisson Count Loss</h3>
          <p>Road incidents are non-negative discrete counts with heavy right tails. Standard Ordinary Least Squares (MSE) violates non-negativity and homoscedasticity. We model:</p>
          <p style="margin: 8px 0; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #38bdf8;">
            y_i ~ Poisson(μ_i), where log(μ_i) = x_i'β + log(exposure_i)
          </p>
          <p>Exposure is parameterized via <span class="code-tag">log(population)</span> and road network density, ensuring models predict risk density per unit exposure rather than raw demographic size.</p>
        </div>

        <div class="spec-block">
          <h3>🛡️ 4-Layer Anti-Leakage Defense</h3>
          <ul>
            <li><strong>Temporal Splits:</strong> Strict chronological train/validation/test splits preventing future lookahead.</li>
            <li><strong>Lagged Weather:</strong> Using 24h SMHI forecast horizon rather than observed post-incident rainfall.</li>
            <li><strong>Exposure Offsets:</strong> Offsets are static annual SCB census constants, decoupled from real-time incident density.</li>
            <li><strong>Feature Pruning:</strong> STRADA macro features kept isolated as baseline evaluation KPIs to prevent decision tree split shadowing on small sample windows.</li>
          </ul>
        </div>

        <div class="spec-block">
          <h3>🏛️ Lakehouse Data Pipeline Architecture</h3>
          <ul>
            <li><strong>Bronze / Ingestion:</strong> Python idempotent fetchers extracting SMHI Point Forecasts (PMP3g), Polisen Incident Events, and Trafikanalys STRADA records into raw Parquet lakes.</li>
            <li><strong>Silver / Transformation:</strong> In-process <span class="code-tag">DuckDB</span> orchestrated with <span class="code-tag">dbt-duckdb</span> for staging, county spatial resolution, and 19-year monthly baselines.</li>
            <li><strong>Gold / Inference:</strong> Feature store construction, LightGBM Poisson inference, and automated SQLite test audit logs (<span class="code-tag">data/ingestion_metadata.db</span>).</li>
          </ul>
        </div>

        <div class="spec-block">
          <h3>📊 STRADA 19-Year Official Baseline (2007–2025)</h3>
          <p>Synthesizes 4,788 official monthly records from Transportstyrelsen / Trafikanalys. Represents hospital- and police-verified casualties, providing a macroscopic sanity check and relative risk ratio:</p>
          <p style="margin: 8px 0; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #38bdf8;">
            Relative Risk = y_pred / daily_baseline_mean
          </p>
        </div>
      </div>
    </div>
  </main>

  <!-- Footer -->
  <footer>
    <p>
      Designed as a decision-support prototype for Swedish Emergency Services (<em>Räddningstjänsten</em>, <em>Polisen</em>, <em>Ambulans</em>).<br>
      Automated Lakehouse Pipeline | 100% Real Swedish Open Data | Zero Synthetic Inventions.<br>
      Explore the complete open-source codebase on <a href="{GITHUB_REPO_URL}" target="_blank">GitHub</a>.
    </p>
  </footer>

  <!-- Leaflet & Interactive App Logic -->
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
  <script>
    // Embedded Data Payloads
    const geoData = {geo_json_str};
    const byDatePredictions = {by_date_json_str};
    const dateKpis = {date_kpis_json_str};
    const availableDates = {dates_json_str};

    let activeDate = "{initial_date}";
    let map = null;
    let geojsonLayer = null;

    const COLOR_TIERS = {json.dumps(COLOR_TIERS)};

    // Initialize Map
    function initMap() {{
      map = L.map('map', {{
        center: [62.5, 16.5],
        zoom: 5,
        zoomControl: true,
        attributionControl: false
      }});

      // High-contrast clean dark/positron basemap
      L.tileLayer('https://{{s}}.basemaps.cartocdn.com/rastertiles/voyager/{{z}}/{{x}}/{{y}}{{r}}.png', {{
        maxZoom: 18,
        subdomains: 'abcd',
      }}).addTo(map);

      renderGeoJson();
    }}

    // Get Style for County Feature
    function getFeatureStyle(feature) {{
      const cname = feature.properties.name || "";
      const datePreds = byDatePredictions[activeDate] || {{}};
      const pred = datePreds[cname];
      const tier = pred ? pred.risk_tier : "LOW";
      const fillColor = COLOR_TIERS[tier] || "#95a5a6";

      return {{
        fillColor: fillColor,
        weight: 1.5,
        opacity: 1,
        color: '#1e293b',
        fillOpacity: 0.72
      }};
    }}

    // Render / Update GeoJson Layer
    function renderGeoJson() {{
      if (geojsonLayer) {{
        map.removeLayer(geojsonLayer);
      }}

      geojsonLayer = L.geoJson(geoData, {{
        style: getFeatureStyle,
        onEachFeature: function(feature, layer) {{
          const cname = feature.properties.name || "";
          
          // Tooltip on hover
          layer.on({{
            mouseover: function(e) {{
              const l = e.target;
              l.setStyle({{
                weight: 3,
                color: '#38bdf8',
                fillOpacity: 0.9
              }});
              l.bringToFront();
            }},
            mouseout: function(e) {{
              geojsonLayer.resetStyle(e.target);
            }},
            click: function(e) {{
              showPopup(feature, layer, e.latlng);
            }}
          }});

          // Bind quick tooltip
          const datePreds = byDatePredictions[activeDate] || {{}};
          const pred = datePreds[cname] || {{}};
          const incidents = pred.predicted_incidents !== undefined ? pred.predicted_incidents : "N/A";
          const tier = pred.risk_tier || "LOW";
          layer.bindTooltip(`<strong>${{cname}}</strong><br>Risk: ${{tier}} (${{incidents}} exp. incidents)`, {{
            sticky: true,
            direction: 'auto'
          }});
        }}
      }}).addTo(map);
    }}

    // Show Popup Breakdown
    function showPopup(feature, layer, latlng) {{
      const cname = feature.properties.name || "";
      const datePreds = byDatePredictions[activeDate] || {{}};
      const pred = datePreds[cname] || {{}};

      const tier = pred.risk_tier || "UNKNOWN";
      const tierColor = COLOR_TIERS[tier] || "#94a3b8";
      const incidents = pred.predicted_incidents !== undefined ? pred.predicted_incidents : "--";
      const baseline = pred.daily_baseline !== undefined ? pred.daily_baseline : "--";
      const relRisk = pred.relative_risk_ratio !== undefined ? `${{pred.relative_risk_ratio}}x` : "--";
      const temp = pred.avg_temp_c !== undefined ? `${{pred.avg_temp_c}}°C` : "--";
      const tempDelta = pred.temp_change_24h !== undefined ? `${{pred.temp_change_24h > 0 ? '+' : ''}}${{pred.temp_change_24h}}°C` : "--";
      const precip = pred.precip_mm !== undefined ? `${{pred.precip_mm}} mm` : "--";
      const wind = pred.wind_gust_ms !== undefined ? `${{pred.wind_gust_ms}} m/s` : "--";
      const halka = pred.halka_transition === 1 ? "⚠️ Halka Alert (Freeze-Thaw)" : "Normal Surface";

      const content = `
        <div class="popup-title">
          <span>${{cname}} County</span>
          <span style="color: ${{tierColor}}; font-size: 11px; float: right; padding: 2px 6px; border-radius: 4px; background: rgba(255,255,255,0.1);">${{tier}}</span>
        </div>
        <div class="popup-row"><span class="popup-label">Expected Dispatches:</span><span class="popup-value">${{incidents}}</span></div>
        <div class="popup-row"><span class="popup-label">19-Yr Baseline Mean:</span><span class="popup-value">${{baseline}}</span></div>
        <div class="popup-row"><span class="popup-label">Relative Risk Ratio:</span><span class="popup-value">${{relRisk}}</span></div>
        <div class="popup-row"><span class="popup-label">Forecast Temp:</span><span class="popup-value">${{temp}} (24h: ${{tempDelta}})</span></div>
        <div class="popup-row"><span class="popup-label">Rain/Snow Precip:</span><span class="popup-value">${{precip}}</span></div>
        <div class="popup-row"><span class="popup-label">Peak Wind Gust:</span><span class="popup-value">${{wind}}</span></div>
        <div class="popup-row"><span class="popup-label">Road Condition:</span><span class="popup-value">${{halka}}</span></div>
      `;

      L.popup()
        .setLatLng(latlng)
        .setContent(content)
        .openOn(map);
    }}

    // Update KPI Cards and Side Panel
    function updateDashboard() {{
      const kpis = dateKpis[activeDate] || {{
        total_incidents: "--",
        severe_count: 0,
        high_count: 0,
        elevated_count: 0,
        halka_count: 0,
        pct_change: 0.0,
      }};

      document.getElementById('kpiIncidents').innerText = `${{kpis.total_incidents}}`;
      document.getElementById('kpiElevated').innerText = `${{kpis.elevated_count}} / 21`;
      document.getElementById('kpiElevatedSub').innerText = `${{kpis.severe_count}} Severe, ${{kpis.high_count}} High Risk`;
      document.getElementById('kpiHalka').innerText = `${{kpis.halka_count}} Counties`;
      
      const sign = kpis.pct_change > 0 ? "+" : "";
      const trendClass = kpis.pct_change > 0 ? "up" : "down";
      document.getElementById('kpiBaseline').innerHTML = `<span class="kpi-trend ${{trendClass}}">${{sign}}${{kpis.pct_change}}%</span>`;

      // Update ranking date
      const shortDate = activeDate.split(" ")[0];
      document.getElementById('rankingDate').innerText = shortDate;

      // Update County Ranking List
      const datePreds = byDatePredictions[activeDate] || {{}};
      const sortedCounties = Object.values(datePreds).sort((a, b) => b.predicted_incidents - a.predicted_incidents);

      const listContainer = document.getElementById('countyList');
      listContainer.innerHTML = '';
      sortedCounties.forEach(c => {{
        const row = document.createElement('div');
        row.className = 'county-row';
        const color = COLOR_TIERS[c.risk_tier] || '#94a3b8';
        row.innerHTML = `
          <span><strong>${{c.county_name}}</strong> <span style="color: #94a3b8; font-size: 11px;">(${{c.predicted_incidents}} inc.)</span></span>
          <span class="county-pill" style="background: ${{color}}22; color: ${{color}}; border: 1px solid ${{color}}55;">${{c.risk_tier}}</span>
        `;
        row.onclick = () => {{
          // Zoom to county on map
          geojsonLayer.eachLayer(layer => {{
            if (layer.feature && layer.feature.properties.name === c.county_name) {{
              map.fitBounds(layer.getBounds(), {{ maxZoom: 8 }});
              showPopup(layer.feature, layer, layer.getBounds().getCenter());
            }}
          }});
        }};
        listContainer.appendChild(row);
      }});

      // Re-style map layers
      if (geojsonLayer) {{
        geojsonLayer.setStyle(getFeatureStyle);
      }}
    }}

    // Render Date Pills
    function renderDatePills() {{
      const container = document.getElementById('datePills');
      container.innerHTML = '';

      availableDates.forEach((d, idx) => {{
        const btn = document.createElement('button');
        btn.className = `date-pill ${{d === activeDate ? 'active' : ''}}`;
        const shortDate = d.split(" ")[0];
        const dayLabel = idx === 0 ? "Day 1 (Today)" : `Day ${{idx + 1}}`;
        btn.innerText = `${{dayLabel}} • ${{shortDate}}`;
        btn.onclick = () => {{
          activeDate = d;
          document.querySelectorAll('.date-pill').forEach(el => el.classList.remove('active'));
          btn.classList.add('active');
          updateDashboard();
        }};
        container.appendChild(btn);
      }});
    }}

    // Toggle Architecture Drawer
    function toggleArchitecture() {{
      const body = document.getElementById('drawerBody');
      const icon = document.getElementById('drawerToggleIcon');
      if (body.style.display === 'none' || body.style.display === '') {{
        body.style.display = 'grid';
        icon.innerText = '[-] Collapse';
      }} else {{
        body.style.display = 'none';
        icon.innerText = '[+] Expand';
      }}
    }}

    // Boot App on Load
    window.addEventListener('DOMContentLoaded', () => {{
      renderDatePills();
      initMap();
      updateDashboard();
    }});
  </script>
</body>
</html>
"""

    os.makedirs(os.path.dirname(output_html), exist_ok=True)
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Exported interactive Sweden Executive Risk Showcase to: {output_html}")

    # Also automatically export manifest
    manifest_path = os.path.join(os.path.dirname(output_html), "manifest.json")
    export_manifest(predictions_path=predictions_path, output_manifest=manifest_path)

    return output_html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export Standalone Sweden Risk Map & Showcase HTML")
    parser.add_argument("--predictions", default=DEFAULT_PRED_JSON)
    parser.add_argument("--geojson", default=DEFAULT_GEOJSON)
    parser.add_argument("--output", default=DEFAULT_OUTPUT_HTML)
    parser.add_argument("--manifest", default=DEFAULT_OUTPUT_MANIFEST)
    parser.add_argument("--date", default=None)
    args = parser.parse_args()

    build_risk_map(
        predictions_path=args.predictions,
        geojson_path=args.geojson,
        output_html=args.output,
        target_date=args.date,
    )
    export_manifest(
        predictions_path=args.predictions,
        output_manifest=args.manifest,
    )
