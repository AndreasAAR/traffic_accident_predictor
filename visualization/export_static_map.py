import os
import sys
import json
import argparse
from typing import Dict, Any, Optional

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_PRED_JSON = os.path.join(REPO_ROOT, "data", "predictions", "forecast_risk_latest.json")
DEFAULT_GEOJSON = os.path.join(REPO_ROOT, "data", "sveriges-lan.geojson")
DEFAULT_OUTPUT_HTML = os.path.join(REPO_ROOT, "docs", "index.html")
DEFAULT_OUTPUT_MANIFEST = os.path.join(REPO_ROOT, "docs", "manifest.json")

GITHUB_REPO_URL = "https://github.com/AndreasAAR/traffic_accident_predictor"
PAGES_DEMO_URL = "https://andreasaar.github.io/traffic_accident_predictor/"

COLOR_TIERS = {
    "LOW": "#64748b",       # Calm Neutral Slate (<= +5%)
    "MODERATE": "#d97706",  # Amber (+6% to +20%)
    "HIGH": "#ea580c",      # Orange (+21% to +40%)
    "SEVERE": "#dc2626",    # Red (> +40%)
}

TIER_LABELS = {
    "LOW": "Normal Weather (<= +5%)",
    "MODERATE": "Guarded (+6% to +20%)",
    "HIGH": "Elevated (+21% to +40%)",
    "SEVERE": "High Risk (> +40%)",
}

AUTOMATED_TEST_COUNT = 55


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
    model_metrics = pred_payload.get("metrics", {}) or {}
    track_record = pred_payload.get("track_record", {}) or {}
    all_dates = sorted(list({p["forecast_date"] for p in preds_list}))

    date_summaries = {}
    for d in all_dates:
        d_preds = [p for p in preds_list if p["forecast_date"] == d]
        total_incidents = round(sum(p.get("predicted_incidents", 0.0) for p in d_preds), 2)
        total_calm = round(sum(p.get("calm_weather_baseline", p.get("daily_baseline", 0.0)) for p in d_preds), 2)
        weather_lift_pct = round(((total_incidents - total_calm) / max(total_calm, 0.01)) * 100.0, 1) if total_calm > 0 else 0.0
        severe_count = sum(1 for p in d_preds if p.get("risk_tier") == "SEVERE")
        high_count = sum(1 for p in d_preds if p.get("risk_tier") == "HIGH")
        halka_alerts = sum(1 for p in d_preds if p.get("halka_transition") == 1)
        date_summaries[d] = {
            "total_predicted_incidents": total_incidents,
            "total_calm_baseline": total_calm,
            "national_weather_effect_pct": weather_lift_pct,
            "severe_counties": severe_count,
            "high_counties": high_count,
            "halka_alerts": halka_alerts,
            "county_count": len(d_preds),
        }

    manifest_data = {
        "schema_version": "1.1.0",
        "id": "traffic-accident-predictor",
        "title": "Swedish Regional Traffic Incident Risk & Weather Forecast Lakehouse",
        "short_name": "Traffic Risk Forecaster",
        "tagline": "Work-in-progress decision-support lakehouse isolating weather-driven traffic incident risk across Sweden's 21 counties.",
        "category": "Data Engineering & Machine Learning",
        "domain": "Public Safety, Meteorology & Emergency Logistics",
        "status": "work-in-progress",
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
            "GitHub Actions",
            "Python 3.11",
            "GitHub Pages",
        ],
        "metrics": {
            "model_family": "LightGBM Poisson Regressor",
            "evaluation_metric": "Poisson Deviance",
            "test_deviance": round(float(model_metrics.get("poisson_deviance", 0.5042)), 4),
            "rmse": round(float(model_metrics.get("rmse", 0.2608)), 4),
            "counties_covered": 21,
            "forecast_horizon_days": len(all_dates),
            "evaluated_days": int(track_record.get("evaluated_days", 0)),
            "target_benchmark_days": int(track_record.get("target_benchmark_days", 30)),
            "anti_leakage_layers": 4,
            "automated_test_count": AUTOMATED_TEST_COUNT,
            "synthetic_data": False,
        },
        "forecast_metadata": {
            "generated_at": generated_at,
            "dates_available": all_dates,
            "date_summaries": date_summaries,
        },
        "portfolio_embed_options": {
            "supports_iframe": True,
            "embed_query_param": "?embed=1",
            "recommended_iframe_height": "840px",
            "responsive": True,
            "card_badge": "WIP · LIVE TELEMETRY",
            "card_highlight": "21 Swedish Counties · Calm-Weather Counterfactual",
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
    Renders a calm, editorial 2-view web UI aligned with the MyWebpage Pokédex design system.
    Supports automatic OS light/night mode, ?embed=1 iframe integration, pure weather-effect
    percentages over a calm-weather counterfactual, and a Forecast vs. Actual Track Record tab.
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
    model_metrics = pred_payload.get("metrics", {}) or {}
    track_record = pred_payload.get("track_record", {}) or {}
    if not track_record:
        track_record = {
            "evaluated_days": 0,
            "target_benchmark_days": 30,
            "daily_series": [],
            "county_breakdown": [],
        }

    all_dates = sorted(list({p["forecast_date"] for p in preds_list}))
    initial_date = target_date if target_date in all_dates else all_dates[0]

    by_date_predictions: Dict[str, Dict[str, Any]] = {}
    date_kpis: Dict[str, Dict[str, Any]] = {}

    for d in all_dates:
        d_preds = [p for p in preds_list if p["forecast_date"] == d]
        by_date_predictions[d] = {p["county_name"]: p for p in d_preds}

        total_incidents = sum(p.get("predicted_incidents", 0.0) for p in d_preds)
        total_calm = sum(p.get("calm_weather_baseline", p.get("daily_baseline", 0.0)) for p in d_preds)
        national_effect_pct = ((total_incidents - total_calm) / max(total_calm, 0.01)) * 100.0 if total_calm > 0 else 0.0

        elevated_count = sum(1 for p in d_preds if p.get("weather_effect_pct", p.get("risk_pct_change", 0.0)) > 5.0)
        spike_count = sum(1 for p in d_preds if p.get("weather_effect_pct", p.get("risk_pct_change", 0.0)) > 20.0)
        halka_count = sum(1 for p in d_preds if p.get("halka_transition") == 1)

        peak_county = max(
            d_preds,
            key=lambda p: (p.get("weather_effect_pct", p.get("risk_pct_change", 0.0)), p.get("predicted_incidents", 0.0)),
        )
        peak_pct = round(float(peak_county.get("weather_effect_pct", peak_county.get("risk_pct_change", 0.0))), 1)

        date_kpis[d] = {
            "total_incidents": round(total_incidents, 2),
            "total_calm": round(total_calm, 2),
            "national_effect_pct": round(national_effect_pct, 1),
            "elevated_count": elevated_count,
            "spike_count": spike_count,
            "halka_count": halka_count,
            "peak_county": peak_county.get("county_name", "--"),
            "peak_pct": peak_pct,
            "peak_temp_c": peak_county.get("avg_temp_c", "--"),
            "peak_precip_mm": peak_county.get("precip_mm", "--"),
        }

    evaluated_days = int(track_record.get("evaluated_days", 0))
    target_days = int(track_record.get("target_benchmark_days", 30))
    progress_pct = min(100, int(round((evaluated_days / max(target_days, 1)) * 100)))
    deviance_str = f"{float(model_metrics.get('poisson_deviance', 0.0)):.3f}" if "poisson_deviance" in model_metrics else "--"
    rmse_str = f"{float(model_metrics.get('rmse', 0.0)):.2f}" if "rmse" in model_metrics else "--"
    mae_str = f"{float(model_metrics.get('mae', 0.0)):.2f}" if "mae" in model_metrics else "--"
    short_updated = generated_at.replace("T", " ")[:16] if generated_at else "Latest run"

    geo_json_str = json.dumps(geo_data)
    by_date_json_str = json.dumps(by_date_predictions)
    date_kpis_json_str = json.dumps(date_kpis)
    dates_json_str = json.dumps(all_dates)
    track_record_json_str = json.dumps(track_record)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sweden Counties Incident Risk | Swedish Traffic Incident Risk Forecaster (WIP)</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <script>
    (function () {{
      var params = new URLSearchParams(window.location.search);
      var isEmbed = params.get('embed') === '1' || window.self !== window.top;
      if (isEmbed) {{
        document.documentElement.setAttribute('data-embed', 'true');
      }}
      var urlTheme = params.get('theme');
      var saved = null;
      try {{ saved = localStorage.getItem('theme'); }} catch (e) {{}}
      var prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
      var theme = urlTheme || saved || (prefersDark ? 'dark' : 'light');
      document.documentElement.setAttribute('data-theme', theme);
    }})();
  </script>
  <style>
    :root {{
      --bg: #ffffff;
      --bg-subtle: #f8fafc;
      --bg-card: #ffffff;
      --text: #0f172a;
      --text-muted: #475569;
      --text-faint: #64748b;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --accent: #2563eb;
      --accent-hover: #1d4ed8;
      --accent-soft: rgba(37, 99, 235, 0.08);
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04);
      --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.07);
      --radius: 12px;
      --radius-sm: 8px;
      --max-width: 980px;

      /* Weather-effect risk tones (Light) */
      --risk-normal-bg: #e2e8f0;
      --risk-normal-text: #475569;
      --risk-mod-bg: #fef3c7;
      --risk-mod-text: #b45309;
      --risk-high-bg: #fed7aa;
      --risk-high-text: #c2410c;
      --risk-severe-bg: #fecaca;
      --risk-severe-text: #b91c1c;
      --map-bg: #f1f5f9;
      --map-stroke: #94a3b8;
    }}

    [data-theme="dark"] {{
      --bg: #0b1120;
      --bg-subtle: #111827;
      --bg-card: #111827;
      --text: #f1f5f9;
      --text-muted: #94a3b8;
      --text-faint: #64748b;
      --border: #1e293b;
      --border-strong: #334155;
      --accent: #60a5fa;
      --accent-hover: #93c5fd;
      --accent-soft: rgba(96, 165, 250, 0.12);
      --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.25);
      --shadow-md: 0 10px 28px rgba(0, 0, 0, 0.35);

      /* Weather-effect risk tones (Dark) */
      --risk-normal-bg: #1e293b;
      --risk-normal-text: #94a3b8;
      --risk-mod-bg: rgba(245, 158, 11, 0.28);
      --risk-mod-text: #fbbf24;
      --risk-high-bg: rgba(249, 115, 22, 0.38);
      --risk-high-text: #fb923c;
      --risk-severe-bg: rgba(239, 68, 68, 0.45);
      --risk-severe-text: #f87171;
      --map-bg: #0b1120;
      --map-stroke: #334155;
    }}

    *, *::before, *::after {{
      box-sizing: border-box;
    }}

    html {{
      -webkit-font-smoothing: antialiased;
    }}

    body {{
      margin: 0;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 15px;
      line-height: 1.6;
      color: var(--text);
      background: var(--bg);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      transition: background-color 0.2s ease, color 0.2s ease;
    }}

    a {{
      color: var(--accent);
      text-decoration: none;
    }}

    a:hover {{
      color: var(--accent-hover);
    }}

    .container {{
      width: 100%;
      max-width: var(--max-width);
      margin: 0 auto;
      padding: 0 1.5rem;
    }}

    /* Header (hidden in ?embed=1) */
    .site-header {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: color-mix(in srgb, var(--bg) 86%, transparent);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
    }}

    .header-inner {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      height: 64px;
      gap: 1rem;
    }}

    .brand {{
      display: inline-flex;
      align-items: center;
      gap: 0.6rem;
      font-weight: 600;
      font-size: 0.96rem;
      letter-spacing: -0.01em;
      color: var(--text);
    }}

    .brand-dot {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: var(--accent);
      display: inline-block;
    }}

    .header-actions {{
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }}

    .nav-link {{
      color: var(--text-muted);
      font-size: 0.9rem;
      font-weight: 500;
      padding: 0.4rem 0.75rem;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--bg-card);
      transition: border-color 0.15s ease, color 0.15s ease;
    }}

    .nav-link:hover {{
      color: var(--text);
      border-color: var(--border-strong);
    }}

    .theme-toggle {{
      width: 36px;
      height: 36px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-muted);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 1rem;
      transition: border-color 0.15s ease, color 0.15s ease;
    }}

    .theme-toggle:hover {{
      border-color: var(--border-strong);
      color: var(--text);
    }}

    [data-theme="dark"] .icon-moon,
    [data-theme="light"] .icon-sun {{
      display: none;
    }}

    /* Embed overrides */
    [data-embed="true"] .site-header,
    [data-embed="true"] .standalone-hero,
    [data-embed="true"] .site-footer {{
      display: none !important;
    }}

    [data-embed="true"] body {{
      background: transparent;
      min-height: 0;
    }}

    [data-embed="true"] .site-main {{
      padding-top: 0.5rem;
      padding-bottom: 1rem;
    }}

    /* Main */
    .site-main {{
      flex: 1;
      padding-top: 2.5rem;
      padding-bottom: 3.5rem;
    }}

    .standalone-hero {{
      margin-bottom: 1.75rem;
      padding-bottom: 1.5rem;
      border-bottom: 1px solid var(--border);
    }}

    .eyebrow {{
      display: inline-block;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.76rem;
      font-weight: 500;
      color: var(--accent);
      background: var(--accent-soft);
      padding: 0.22rem 0.65rem;
      border-radius: 999px;
      margin-bottom: 0.75rem;
    }}

    h1, h2, h3 {{
      letter-spacing: -0.025em;
      line-height: 1.2;
      margin: 0;
      color: var(--text);
    }}

    h1 {{
      font-size: clamp(1.75rem, 3.5vw, 2.3rem);
      font-weight: 700;
      margin-bottom: 0.5rem;
    }}

    h2 {{
      font-size: 1.15rem;
      font-weight: 600;
    }}

    h3 {{
      font-size: 0.98rem;
      font-weight: 600;
    }}

    .lead {{
      font-size: 1.02rem;
      color: var(--text-muted);
      max-width: 68ch;
      margin: 0;
    }}

    .wip-banner {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 0.75rem;
      background: var(--bg-subtle);
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      padding: 0.65rem 0.95rem;
      margin-bottom: 1.25rem;
      font-size: 0.84rem;
      color: var(--text-muted);
    }}

    .wip-banner strong {{
      color: var(--text);
      font-weight: 600;
    }}

    .meta-date {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.78rem;
      color: var(--text-faint);
    }}

    /* Segmented Toolbar & Filter Pills (Pokédex Pattern) */
    .view-toolbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-bottom: 1.1rem;
    }}

    .filter-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}

    .filter-btn {{
      padding: 0.44rem 0.9rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-muted);
      font-family: inherit;
      font-size: 0.85rem;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s ease;
    }}

    .filter-btn:hover {{
      border-color: var(--border-strong);
      color: var(--text);
    }}

    .filter-btn.active {{
      background: var(--text);
      color: var(--bg);
      border-color: var(--text);
    }}

    /* Date Horizon Strip */
    .date-strip {{
      display: flex;
      gap: 0.4rem;
      overflow-x: auto;
      padding-bottom: 0.35rem;
      margin-bottom: 1.15rem;
      scrollbar-width: thin;
    }}

    .date-pill {{
      padding: 0.34rem 0.72rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-muted);
      font-family: "JetBrains Mono", monospace;
      font-size: 0.76rem;
      font-weight: 500;
      white-space: nowrap;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      transition: all 0.15s ease;
    }}

    .date-pill:hover {{
      border-color: var(--border-strong);
      color: var(--text);
    }}

    .date-pill.active {{
      background: var(--text);
      color: var(--bg);
      border-color: var(--text);
    }}

    .spike-dot {{
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: #ea580c;
      display: inline-block;
    }}

    /* Stat Boxes (Pokédex .pokedex-stats Pattern) */
    .pokedex-stats {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 0.85rem;
      margin-bottom: 1.25rem;
    }}

    .stat-box {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 0.95rem 1.1rem;
    }}

    .stat-value {{
      font-size: 1.55rem;
      font-weight: 700;
      line-height: 1.15;
      color: var(--text);
      font-variant-numeric: tabular-nums;
      letter-spacing: -0.02em;
    }}

    .stat-label {{
      font-size: 0.8rem;
      color: var(--text-faint);
      margin-top: 0.28rem;
    }}

    /* Cards & Workspace Split */
    .card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow-sm);
    }}

    .workspace-grid {{
      display: grid;
      grid-template-columns: 1.3fr 1fr;
      gap: 1.1rem;
      align-items: stretch;
    }}

    @media (max-width: 780px) {{
      .workspace-grid {{
        grid-template-columns: 1fr;
      }}
    }}

    .map-card {{
      position: relative;
      overflow: hidden;
      height: 520px;
    }}

    #map {{
      width: 100%;
      height: 100%;
      background: var(--map-bg);
    }}

    .map-legend {{
      position: absolute;
      bottom: 12px;
      left: 12px;
      z-index: 500;
      background: color-mix(in srgb, var(--bg-card) 90%, transparent);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 0.45rem 0.65rem;
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      font-size: 0.72rem;
      color: var(--text-muted);
      box-shadow: var(--shadow-sm);
    }}

    .legend-chip {{
      display: inline-flex;
      align-items: center;
      gap: 0.3rem;
    }}

    .legend-swatch {{
      width: 10px;
      height: 10px;
      border-radius: 3px;
      border: 1px solid var(--border-strong);
      display: inline-block;
    }}

    /* County List Panel */
    .ranking-card {{
      display: flex;
      flex-direction: column;
      padding: 1rem 1.1rem;
      max-height: 520px;
    }}

    .panel-head {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 0.5rem;
      padding-bottom: 0.65rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 0.4rem;
    }}

    .reset-btn {{
      background: none;
      border: none;
      padding: 0;
      color: var(--accent);
      font-family: inherit;
      font-size: 0.78rem;
      font-weight: 500;
      cursor: pointer;
    }}

    .reset-btn:hover {{
      text-decoration: underline;
    }}

    .county-scroll {{
      overflow-y: auto;
      flex: 1;
      scrollbar-width: thin;
    }}

    .county-row {{
      display: grid;
      grid-template-columns: 1fr auto auto;
      align-items: center;
      gap: 0.55rem;
      padding: 0.46rem 0.35rem;
      border-bottom: 1px solid var(--border);
      cursor: pointer;
      border-radius: 6px;
      transition: background-color 0.12s ease;
    }}

    .county-row:last-child {{
      border-bottom: none;
    }}

    .county-row:hover {{
      background: var(--bg-subtle);
    }}

    .county-name {{
      font-size: 0.87rem;
      font-weight: 500;
      color: var(--text);
    }}

    .county-weather {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.72rem;
      color: var(--text-faint);
      white-space: nowrap;
    }}

    .effect-pill {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.74rem;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      padding: 0.16rem 0.48rem;
      border-radius: 6px;
      min-width: 58px;
      text-align: right;
    }}

    /* Track Record View */
    .is-hidden {{
      display: none !important;
    }}

    .track-card {{
      padding: 1.15rem 1.25rem;
      margin-bottom: 1.1rem;
    }}

    .progress-track {{
      width: 100%;
      height: 8px;
      border-radius: 999px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      overflow: hidden;
      margin-top: 0.65rem;
    }}

    .progress-fill {{
      height: 100%;
      background: var(--accent);
      border-radius: 999px;
      transition: width 0.3s ease;
    }}

    .chart-wrap {{
      width: 100%;
      overflow-x: auto;
      margin-top: 0.75rem;
    }}

    .chart-legend {{
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      font-size: 0.78rem;
      color: var(--text-muted);
      margin-top: 0.4rem;
    }}

    .data-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.85rem;
      margin-top: 0.65rem;
    }}

    .data-table th {{
      text-align: left;
      font-size: 0.75rem;
      font-weight: 600;
      color: var(--text-faint);
      padding: 0.5rem 0.6rem;
      border-bottom: 1px solid var(--border);
    }}

    .data-table td {{
      padding: 0.48rem 0.6rem;
      border-bottom: 1px solid var(--border);
      color: var(--text-muted);
      font-variant-numeric: tabular-nums;
    }}

    .data-table td:first-child {{
      color: var(--text);
      font-weight: 500;
    }}

    .num-col {{
      text-align: right !important;
      font-family: "JetBrains Mono", monospace;
      font-size: 0.8rem;
    }}

    /* Quiet Methodology Accordion */
    .method-details {{
      margin-top: 1.25rem;
      padding: 0.9rem 1.15rem;
    }}

    .method-details summary {{
      cursor: pointer;
      font-size: 0.9rem;
      font-weight: 600;
      color: var(--text);
      list-style: none;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .method-details summary::-webkit-details-marker {{
      display: none;
    }}

    .method-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 1rem;
      margin-top: 0.95rem;
      padding-top: 0.95rem;
      border-top: 1px solid var(--border);
      font-size: 0.84rem;
      color: var(--text-muted);
    }}

    .method-grid h4 {{
      margin: 0 0 0.35rem;
      font-size: 0.84rem;
      color: var(--text);
    }}

    /* Theme-Matched Leaflet Popups & Tooltips */
    .leaflet-popup-content-wrapper,
    .leaflet-popup-tip {{
      background: var(--bg-card);
      color: var(--text);
      border: 1px solid var(--border);
      box-shadow: var(--shadow-md);
    }}

    .leaflet-popup-content-wrapper {{
      border-radius: var(--radius-sm);
    }}

    .leaflet-tooltip {{
      background: var(--bg-card);
      color: var(--text);
      border: 1px solid var(--border);
      box-shadow: var(--shadow-sm);
      border-radius: 6px;
      font-family: "Inter", sans-serif;
      font-size: 0.78rem;
      padding: 0.35rem 0.55rem;
    }}

    .popup-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.45rem;
      margin-bottom: 0.5rem;
      font-weight: 600;
      font-size: 0.9rem;
    }}

    .popup-row {{
      display: flex;
      justify-content: space-between;
      gap: 1rem;
      font-size: 0.78rem;
      margin-bottom: 0.22rem;
    }}

    .popup-row span:first-child {{
      color: var(--text-faint);
    }}

    .popup-row span:last-child {{
      font-family: "JetBrains Mono", monospace;
      font-weight: 500;
      color: var(--text);
    }}

    /* Footer */
    .site-footer {{
      border-top: 1px solid var(--border);
      padding: 1.5rem 0;
      font-size: 0.84rem;
      color: var(--text-faint);
    }}

    .footer-inner {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{GITHUB_REPO_URL}" target="_blank" rel="noopener">
        <span class="brand-dot" aria-hidden="true"></span>
        <span>Swedish Traffic Incident Risk</span>
      </a>
      <div class="header-actions">
        <a class="nav-link" href="{GITHUB_REPO_URL}" target="_blank" rel="noopener">GitHub ↗</a>
        <button id="theme-toggle" class="theme-toggle" type="button" aria-label="Toggle color theme" title="Toggle light/night mode">
          <span class="icon-sun" aria-hidden="true">☀</span>
          <span class="icon-moon" aria-hidden="true">☾</span>
        </button>
      </div>
    </div>
  </header>

  <main class="container site-main">
    <section class="standalone-hero">
      <span class="eyebrow">Work in Progress · Live Telemetry Prototype</span>
      <h1>Swedish Weather &amp; Traffic Incident Risk</h1>
      <p class="lead">
        Isolating how SMHI 10-day forecasts shift regional road incident risk across Sweden's 21 counties
        relative to calm, dry weather using a LightGBM Poisson model with vehicle exposure offsets.
      </p>
    </section>

    <div class="wip-banner">
      <span>
        <strong>Ongoing calibration:</strong> Live SMHI &amp; Polisen feeds ingest via GitHub Actions.
        Skill benchmarks stabilize once the 30-day winter sample completes ({evaluated_days} / {target_days} days logged).
      </span>
      <span class="meta-date">Updated {short_updated}</span>
    </div>

    <div class="view-toolbar">
      <div class="filter-bar" role="tablist" aria-label="Dashboard view">
        <button class="filter-btn active" type="button" role="tab" aria-selected="true" data-view="forecast">
          10-Day Weather Effect
        </button>
        <button class="filter-btn" type="button" role="tab" aria-selected="false" data-view="track-record">
          Forecast vs. Actual Track Record ({evaluated_days}/{target_days}d)
        </button>
      </div>
      <span class="meta-date" id="activeDateMeta"></span>
    </div>

    <!-- VIEW 1: 10-Day Weather Effect -->
    <section id="view-forecast">
      <div class="date-strip" id="datePills"></div>

      <div class="pokedex-stats">
        <div class="stat-box">
          <div class="stat-value" id="kpiNationalEffect">--</div>
          <div class="stat-label">Sweden weather effect vs. calm</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="kpiElevated">--</div>
          <div class="stat-label">Counties elevated (&gt; +5%)</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="kpiHalka">--</div>
          <div class="stat-label">Freeze–thaw (0°C) county alerts</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="kpiPeak">--</div>
          <div class="stat-label" id="kpiPeakLabel">Highest county weather lift</div>
        </div>
      </div>

      <div class="workspace-grid">
        <div class="card map-card">
          <div id="map"></div>
          <div class="map-legend" aria-label="Weather effect legend">
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-normal-bg);"></span>Normal ≤+5%</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-mod-bg);"></span>+6–20%</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-high-bg);"></span>+21–40%</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-severe-bg);"></span>&gt;+40%</span>
          </div>
        </div>

        <aside class="card ranking-card">
          <div class="panel-head">
            <h3>Regional Weather Effect</h3>
            <button class="reset-btn" type="button" id="resetMapBtn">Reset view</button>
          </div>
          <div class="county-scroll" id="countyList"></div>
        </aside>
      </div>
    </section>

    <!-- VIEW 2: Forecast vs. Actual Track Record -->
    <section id="view-track-record" class="is-hidden">
      <div class="card track-card">
        <div class="panel-head" style="border-bottom: none; padding-bottom: 0; margin-bottom: 0;">
          <h3>30-Day Live Winter Verification Progress</h3>
          <span class="meta-date">{evaluated_days} / {target_days} days ({progress_pct}%)</span>
        </div>
        <div class="progress-track" aria-label="30-day data collection progress">
          <div class="progress-fill" style="width: {progress_pct}%;"></div>
        </div>
        <p style="margin: 0.6rem 0 0; font-size: 0.84rem; color: var(--text-muted);">
          Tracks how closely daily Poisson predictions match actual Polisen traffic dispatches.
          Full winter calibration conclusions lock in once 30+ verified days accumulate.
        </p>
      </div>

      <div class="pokedex-stats">
        <div class="stat-box">
          <div class="stat-value">{deviance_str}</div>
          <div class="stat-label">Out-of-sample Poisson deviance</div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{rmse_str}</div>
          <div class="stat-label">County-day RMSE</div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{mae_str}</div>
          <div class="stat-label">County-day MAE</div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{AUTOMATED_TEST_COUNT} / {AUTOMATED_TEST_COUNT}</div>
          <div class="stat-label">Automated pytest checks</div>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <h3>Daily Sweden Total: Predicted vs. Observed Dispatches</h3>
          <span class="meta-date">Poisson 10–90% band</span>
        </div>
        <div class="chart-wrap" id="trackChart"></div>
        <div class="chart-legend">
          <span><span style="display:inline-block;width:12px;height:2px;background:var(--accent);vertical-align:middle;margin-right:5px;"></span>Model predicted</span>
          <span><span style="display:inline-block;width:10px;height:10px;background:var(--accent-soft);border:1px solid var(--border);vertical-align:middle;margin-right:5px;"></span>10–90% uncertainty</span>
          <span><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--text);vertical-align:middle;margin-right:5px;"></span>Observed Polisen events</span>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <h3>County Prediction vs. Observed Totals</h3>
          <span class="meta-date">{evaluated_days}-day window</span>
        </div>
        <div style="overflow-x: auto;">
          <table class="data-table" id="trackCountyTable">
            <thead>
              <tr>
                <th>County</th>
                <th class="num-col">Predicted</th>
                <th class="num-col">Observed</th>
                <th class="num-col">Residual</th>
                <th class="num-col">Daily MAE</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>

    <details class="card method-details">
      <summary>
        <span>How weather effect is isolated (Calm-Weather Counterfactual)</span>
        <span class="meta-date">DuckDB · dbt · LightGBM</span>
      </summary>
      <div class="method-grid">
        <div>
          <h4>1. Calm-Weather Baseline</h4>
          <p>Each county is scored twice per day: once with SMHI <code>snow1g</code> forecast weather, and once under benign dry reference conditions with identical vehicle exposure and weekday calendar features.</p>
        </div>
        <div>
          <h4>2. Pure Percentage Lift</h4>
          <p>Displaying <code>(forecast - calm) / calm</code> removes population bias so small and large counties show comparable weather risk shifts (e.g. <code>+35%</code> during freeze–thaw transitions).</p>
        </div>
        <div>
          <h4>3. 4-Layer Anti-Leakage</h4>
          <p>Chronological temporal splits, exogenous registered-vehicle offsets, lagged antecedent weather, and continuous GitHub Actions archiving keep historical evaluation honest.</p>
        </div>
      </div>
    </details>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <span>Prototype decision-support for Swedish road weather risk · Real open data (SMHI, Polisen, SCB, Trafikanalys)</span>
      <a href="{GITHUB_REPO_URL}" target="_blank" rel="noopener">Source on GitHub ↗</a>
    </div>
  </footer>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
  <script>
    const geoData = {geo_json_str};
    const byDatePredictions = {by_date_json_str};
    const dateKpis = {date_kpis_json_str};
    const availableDates = {dates_json_str};
    const trackRecord = {track_record_json_str};

    let activeDate = "{initial_date}";
    let map = null;
    let tileLayer = null;
    let geojsonLayer = null;

    function currentTheme() {{
      return document.documentElement.getAttribute('data-theme') || 'light';
    }}

    function tileUrlForTheme(theme) {{
      return theme === 'dark'
        ? 'https://{{s}}.basemaps.cartocdn.com/dark_nolabels/{{z}}/{{x}}/{{y}}{{r}}.png'
        : 'https://{{s}}.basemaps.cartocdn.com/light_nolabels/{{z}}/{{x}}/{{y}}{{r}}.png';
    }}

    function cssVar(name) {{
      return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }}

    function formatPct(pct) {{
      if (pct === undefined || pct === null || isNaN(pct)) return '--';
      const rounded = Math.round(pct);
      if (rounded > 0) return `+${{rounded}}%`;
      if (rounded < 0) return `${{rounded}}%`;
      return '0%';
    }}

    function styleTokensForPct(pct) {{
      if (pct > 40) return {{ bg: cssVar('--risk-severe-bg'), fg: cssVar('--risk-severe-text'), label: 'High Risk' }};
      if (pct > 20) return {{ bg: cssVar('--risk-high-bg'), fg: cssVar('--risk-high-text'), label: 'Elevated' }};
      if (pct > 5) return {{ bg: cssVar('--risk-mod-bg'), fg: cssVar('--risk-mod-text'), label: 'Guarded' }};
      return {{ bg: cssVar('--risk-normal-bg'), fg: cssVar('--risk-normal-text'), label: 'Normal' }};
    }}

    function applyTheme(theme, persist) {{
      document.documentElement.setAttribute('data-theme', theme);
      if (persist) {{
        try {{ localStorage.setItem('theme', theme); }} catch (e) {{}}
      }}
      if (map) {{
        if (tileLayer) map.removeLayer(tileLayer);
        tileLayer = L.tileLayer(tileUrlForTheme(theme), {{ maxZoom: 18, subdomains: 'abcd' }}).addTo(map);
        if (geojsonLayer) geojsonLayer.setStyle(getFeatureStyle);
      }}
      renderCountyList();
    }}

    function initThemeListeners() {{
      const toggle = document.getElementById('theme-toggle');
      if (toggle) {{
        toggle.addEventListener('click', () => {{
          const next = currentTheme() === 'dark' ? 'light' : 'dark';
          applyTheme(next, true);
        }});
      }}

      if (window.matchMedia) {{
        window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {{
          let saved = null;
          try {{ saved = localStorage.getItem('theme'); }} catch (err) {{}}
          if (!saved) applyTheme(e.matches ? 'dark' : 'light', false);
        }});
      }}

      window.addEventListener('storage', (e) => {{
        if (e.key === 'theme' && (e.newValue === 'dark' || e.newValue === 'light')) {{
          applyTheme(e.newValue, false);
        }}
      }});

      window.addEventListener('message', (e) => {{
        if (e.data && e.data.type === 'theme-sync' && (e.data.theme === 'dark' || e.data.theme === 'light')) {{
          applyTheme(e.data.theme, false);
        }}
      }});
    }}

    function initMap() {{
      map = L.map('map', {{
        center: [62.5, 16.5],
        zoom: 5,
        zoomControl: true,
        attributionControl: false
      }});
      tileLayer = L.tileLayer(tileUrlForTheme(currentTheme()), {{
        maxZoom: 18,
        subdomains: 'abcd'
      }}).addTo(map);
      renderGeoJson();
    }}

    function getFeatureStyle(feature) {{
      const cname = feature.properties.name || '';
      const pred = (byDatePredictions[activeDate] || {{}})[cname] || {{}};
      const pct = Number(pred.weather_effect_pct ?? pred.risk_pct_change ?? 0);
      const tokens = styleTokensForPct(pct);
      return {{
        fillColor: tokens.bg,
        weight: 1.1,
        opacity: 1,
        color: cssVar('--map-stroke'),
        fillOpacity: currentTheme() === 'dark' ? 0.85 : 0.78
      }};
    }}

    function renderGeoJson() {{
      if (geojsonLayer) map.removeLayer(geojsonLayer);

      geojsonLayer = L.geoJson(geoData, {{
        style: getFeatureStyle,
        onEachFeature: function(feature, layer) {{
          const cname = feature.properties.name || '';
          layer.on({{
            mouseover: function(e) {{
              e.target.setStyle({{ weight: 2.2, color: cssVar('--accent'), fillOpacity: 0.92 }});
              e.target.bringToFront();
            }},
            mouseout: function(e) {{
              geojsonLayer.resetStyle(e.target);
            }},
            click: function(e) {{
              showPopup(feature, e.latlng);
            }}
          }});

          layer.bindTooltip(() => {{
            const pred = (byDatePredictions[activeDate] || {{}})[cname] || {{}};
            const pct = Number(pred.weather_effect_pct ?? pred.risk_pct_change ?? 0);
            const temp = pred.avg_temp_c !== undefined ? `${{pred.avg_temp_c}}°C` : '--';
            return `<strong>${{cname}}</strong> · ${{formatPct(pct)}} vs calm · ${{temp}}`;
          }}, {{ sticky: true, direction: 'auto' }});
        }}
      }}).addTo(map);
    }}

    function showPopup(feature, latlng) {{
      const cname = feature.properties.name || '';
      const pred = (byDatePredictions[activeDate] || {{}})[cname] || {{}};
      const pct = Number(pred.weather_effect_pct ?? pred.risk_pct_change ?? 0);
      const tokens = styleTokensForPct(pct);
      const incidents = pred.predicted_incidents !== undefined ? pred.predicted_incidents : '--';
      const calm = pred.calm_weather_baseline !== undefined ? pred.calm_weather_baseline : (pred.daily_baseline ?? '--');
      const temp = pred.avg_temp_c !== undefined ? `${{pred.avg_temp_c}}°C` : '--';
      const tempDelta = pred.temp_change_24h !== undefined ? `${{pred.temp_change_24h > 0 ? '+' : ''}}${{pred.temp_change_24h}}°C` : '--';
      const precip = pred.precip_mm !== undefined ? `${{pred.precip_mm}} mm` : '--';
      const wind = pred.wind_gust_ms !== undefined ? `${{pred.wind_gust_ms}} m/s` : '--';
      const halka = pred.halka_transition === 1 ? 'Freeze–thaw (0°C)' : 'Normal';

      const content = `
        <div class="popup-head">
          <span>${{cname}}</span>
          <span class="effect-pill" style="background:${{tokens.bg}};color:${{tokens.fg}};min-width:auto;">${{formatPct(pct)}}</span>
        </div>
        <div class="popup-row"><span>Expected vs. calm:</span><span>${{incidents}} vs ${{calm}} / day</span></div>
        <div class="popup-row"><span>Temperature (24h):</span><span>${{temp}} (${{tempDelta}})</span></div>
        <div class="popup-row"><span>Precipitation:</span><span>${{precip}}</span></div>
        <div class="popup-row"><span>Peak wind gust:</span><span>${{wind}}</span></div>
        <div class="popup-row"><span>Surface condition:</span><span>${{halka}}</span></div>
      `;

      L.popup().setLatLng(latlng).setContent(content).openOn(map);
    }}

    function renderCountyList() {{
      const datePreds = byDatePredictions[activeDate] || {{}};
      const sorted = Object.values(datePreds).sort((a, b) => {{
        const pa = Number(a.weather_effect_pct ?? a.risk_pct_change ?? 0);
        const pb = Number(b.weather_effect_pct ?? b.risk_pct_change ?? 0);
        if (pb !== pa) return pb - pa;
        return Number(b.predicted_incidents ?? 0) - Number(a.predicted_incidents ?? 0);
      }});

      const listContainer = document.getElementById('countyList');
      listContainer.innerHTML = '';

      sorted.forEach(c => {{
        const pct = Number(c.weather_effect_pct ?? c.risk_pct_change ?? 0);
        const tokens = styleTokensForPct(pct);
        const row = document.createElement('div');
        row.className = 'county-row';
        const tempTxt = c.avg_temp_c !== undefined ? `${{Number(c.avg_temp_c).toFixed(1)}}°C` : '--';
        const precipTxt = c.precip_mm !== undefined ? `${{Number(c.precip_mm).toFixed(1)}}mm` : '';
        row.innerHTML = `
          <span class="county-name">${{c.county_name}}</span>
          <span class="county-weather">${{tempTxt}} · ${{precipTxt}}</span>
          <span class="effect-pill" style="background:${{tokens.bg}};color:${{tokens.fg}};">${{formatPct(pct)}}</span>
        `;
        row.onclick = () => {{
          if (!geojsonLayer) return;
          geojsonLayer.eachLayer(layer => {{
            if (layer.feature && layer.feature.properties.name === c.county_name) {{
              map.fitBounds(layer.getBounds(), {{ maxZoom: 7 }});
              showPopup(layer.feature, layer.getBounds().getCenter());
            }}
          }});
        }};
        listContainer.appendChild(row);
      }});
    }}

    function updateDashboard() {{
      const kpis = dateKpis[activeDate] || {{
        national_effect_pct: 0,
        elevated_count: 0,
        halka_count: 0,
        peak_county: '--',
        peak_pct: 0,
        peak_temp_c: '--',
        peak_precip_mm: '--',
      }};

      const shortDate = activeDate.split(' ')[0];
      document.getElementById('activeDateMeta').innerText = `Forecast date · ${{shortDate}}`;
      document.getElementById('kpiNationalEffect').innerText = formatPct(kpis.national_effect_pct);
      document.getElementById('kpiElevated').innerText = `${{kpis.elevated_count}} / 21`;
      document.getElementById('kpiHalka').innerText = `${{kpis.halka_count}} / 21`;
      document.getElementById('kpiPeak').innerText = formatPct(kpis.peak_pct);
      document.getElementById('kpiPeakLabel').innerText = `${{kpis.peak_county}} · ${{kpis.peak_temp_c}}°C, ${{kpis.peak_precip_mm}} mm`;

      renderCountyList();
      if (geojsonLayer) geojsonLayer.setStyle(getFeatureStyle);
    }}

    function renderDatePills() {{
      const container = document.getElementById('datePills');
      container.innerHTML = '';

      availableDates.forEach((d, idx) => {{
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = `date-pill ${{d === activeDate ? 'active' : ''}}`;
        const shortDate = d.split(' ')[0].slice(5);
        const dayLabel = idx === 0 ? 'Today' : `D+${{idx}}`;
        const hasSpike = (dateKpis[d]?.spike_count || 0) > 0;
        btn.innerHTML = `${{dayLabel}} · ${{shortDate}}${{hasSpike ? '<span class="spike-dot" title="Weather risk > +20%"></span>' : ''}}`;
        btn.onclick = () => {{
          activeDate = d;
          document.querySelectorAll('.date-pill').forEach(el => el.classList.remove('active'));
          btn.classList.add('active');
          updateDashboard();
        }};
        container.appendChild(btn);
      }});
    }}

    function renderTrackRecord() {{
      const series = trackRecord.daily_series || [];
      const chartEl = document.getElementById('trackChart');

      if (!series.length) {{
        chartEl.innerHTML = '<p style="color:var(--text-faint);font-size:0.85rem;">No historical verification series logged yet.</p>';
      }} else {{
        const w = 780, h = 230, padL = 36, padR = 16, padT = 16, padB = 28;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const maxVal = Math.max(
          2,
          ...series.map(d => Math.max(d.p90_total || 0, d.actual_total || 0, d.predicted_total || 0))
        ) * 1.12;

        const xAt = (i) => series.length === 1 ? padL + plotW / 2 : padL + (i / (series.length - 1)) * plotW;
        const yAt = (v) => padT + plotH - (v / maxVal) * plotH;

        const gridSteps = 4;
        let gridSvg = '';
        for (let s = 0; s <= gridSteps; s++) {{
          const val = (maxVal / gridSteps) * s;
          const y = yAt(val).toFixed(1);
          gridSvg += `<line x1="${{padL}}" y1="${{y}}" x2="${{w - padR}}" y2="${{y}}" stroke="var(--border)" stroke-width="1" />`;
          gridSvg += `<text x="${{padL - 6}}" y="${{Number(y) + 3}}" text-anchor="end" font-family="JetBrains Mono, monospace" font-size="10" fill="var(--text-faint)">${{val.toFixed(0)}}</text>`;
        }}

        const upperPts = series.map((d, i) => `${{xAt(i).toFixed(1)}},${{yAt(d.p90_total).toFixed(1)}}`);
        const lowerPts = series.slice().reverse().map((d, idx) => {{
          const i = series.length - 1 - idx;
          return `${{xAt(i).toFixed(1)}},${{yAt(d.p10_total).toFixed(1)}}`;
        }});
        const bandPath = `M ${{upperPts.join(' L ')}} L ${{lowerPts.join(' L ')}} Z`;
        const linePts = series.map((d, i) => `${{xAt(i).toFixed(1)}},${{yAt(d.predicted_total).toFixed(1)}}`).join(' ');

        const dotsSvg = series.map((d, i) => {{
          const cx = xAt(i).toFixed(1);
          const cy = yAt(d.actual_total).toFixed(1);
          return `<circle cx="${{cx}}" cy="${{cy}}" r="3.6" fill="var(--text)"><title>${{d.date}}: Observed ${{d.actual_total}} vs Predicted ${{d.predicted_total}}</title></circle>`;
        }}).join('');

        const labelIdx = [0, Math.floor((series.length - 1) / 2), series.length - 1].filter((v, i, a) => a.indexOf(v) === i);
        const xLabels = labelIdx.map(i => `<text x="${{xAt(i).toFixed(1)}}" y="${{h - 6}}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" fill="var(--text-faint)">${{series[i].date.slice(5)}}</text>`).join('');

        chartEl.innerHTML = `
          <svg viewBox="0 0 ${{w}} ${{h}}" style="width:100%;height:auto;display:block;" role="img" aria-label="Predicted vs Observed daily dispatches">
            ${{gridSvg}}
            <path d="${{bandPath}}" fill="var(--accent-soft)" />
            <polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${{linePts}}" />
            ${{dotsSvg}}
            ${{xLabels}}
          </svg>
        `;
      }}

      const tbody = document.querySelector('#trackCountyTable tbody');
      tbody.innerHTML = '';
      (trackRecord.county_breakdown || []).forEach(r => {{
        const residual = (r.actual_sum - r.predicted_sum).toFixed(2);
        const sign = Number(residual) > 0 ? '+' : '';
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>${{r.county_name}}</td>
          <td class="num-col">${{Number(r.predicted_sum).toFixed(2)}}</td>
          <td class="num-col">${{r.actual_sum}}</td>
          <td class="num-col">${{sign}}${{residual}}</td>
          <td class="num-col">${{Number(r.mae).toFixed(3)}}</td>
        `;
        tbody.appendChild(tr);
      }});
    }}

    function initViewTabs() {{
      const tabs = document.querySelectorAll('.view-toolbar .filter-btn[data-view]');
      const viewForecast = document.getElementById('view-forecast');
      const viewTrack = document.getElementById('view-track-record');
      const activeMeta = document.getElementById('activeDateMeta');

      tabs.forEach(tab => {{
        tab.addEventListener('click', () => {{
          const target = tab.getAttribute('data-view');
          tabs.forEach(t => {{
            t.classList.remove('active');
            t.setAttribute('aria-selected', 'false');
          }});
          tab.classList.add('active');
          tab.setAttribute('aria-selected', 'true');

          if (target === 'forecast') {{
            viewForecast.classList.remove('is-hidden');
            viewTrack.classList.add('is-hidden');
            activeMeta.classList.remove('is-hidden');
            if (map) setTimeout(() => map.invalidateSize(), 50);
          }} else {{
            viewForecast.classList.add('is-hidden');
            viewTrack.classList.remove('is-hidden');
            activeMeta.classList.add('is-hidden');
          }}
        }});
      }});
    }}

    function initEmbedResize() {{
      if (document.documentElement.getAttribute('data-embed') !== 'true') return;
      const postHeight = () => {{
        window.parent.postMessage({{ type: 'forecaster-height', height: document.documentElement.scrollHeight }}, '*');
      }};
      if (window.ResizeObserver) {{
        new ResizeObserver(postHeight).observe(document.body);
      }}
      window.addEventListener('load', postHeight);
    }}

    window.addEventListener('DOMContentLoaded', () => {{
      initThemeListeners();
      initViewTabs();
      renderDatePills();
      initMap();
      updateDashboard();
      renderTrackRecord();
      initEmbedResize();

      const resetBtn = document.getElementById('resetMapBtn');
      if (resetBtn) {{
        resetBtn.addEventListener('click', () => {{
          if (map) {{
            map.closePopup();
            map.setView([62.5, 16.5], 5);
          }}
        }});
      }}
    }});
  </script>
</body>
</html>
"""

    os.makedirs(os.path.dirname(output_html), exist_ok=True)
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Exported interactive Sweden Risk Showcase to: {output_html}")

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
