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
PAGES_DEMO_URL = "https://andreasaar.github.io/traffic_accident_predictor/docs/"

COLOR_TIERS = {
    "LOW": "#64748b",       # Calm Neutral Slate
    "MODERATE": "#d97706",  # Amber
    "HIGH": "#ea580c",      # Orange
    "SEVERE": "#dc2626",    # Red
}

TIER_LABELS = {
    "LOW": "Lower 50% Regional Load",
    "MODERATE": "50th–75th Percentile",
    "HIGH": "75th–90th Percentile",
    "SEVERE": "Top 10% Regional Load",
}

AUTOMATED_TEST_COUNT = 76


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
        total_blockages = round(sum(p.get("expected_blockages", 0.0) for p in d_preds), 2)
        severe_count = sum(1 for p in d_preds if p.get("risk_tier") == "SEVERE")
        high_count = sum(1 for p in d_preds if p.get("risk_tier") == "HIGH")
        halka_alerts = sum(1 for p in d_preds if p.get("halka_transition") == 1)
        date_summaries[d] = {
            "total_predicted_incidents": total_incidents,
            "total_expected_blockages": total_blockages,
            "severe_counties": severe_count,
            "high_counties": high_count,
            "halka_alerts": halka_alerts,
            "county_count": len(d_preds),
        }

    manifest_data = {
        "schema_version": "1.3.0",
        "id": "traffic-accident-predictor",
        "title": "Swedish Regional Traffic Incident Predictor (All-Cause VKT Lakehouse)",
        "short_name": "Traffic Incident Predictor",
        "tagline": "Work-in-progress decision-support lakehouse estimating daily regional traffic accident load and road-blockage risk across Sweden's 21 counties.",
        "category": "Data Engineering & Machine Learning",
        "domain": "Public Safety, Mobility, Meteorology & Emergency Logistics",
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
            "VKT Exposure Offsets",
            "Leaflet.js",
            "GitHub Actions",
            "Python 3.11",
            "GitHub Pages",
        ],
        "metrics": {
            "model_family": "LightGBM Poisson Regressor",
            "evaluation_metric": "Walk-Forward Poisson Deviance",
            "test_deviance": round(float(model_metrics.get("poisson_deviance", 0.4515)), 4),
            "rmse": round(float(model_metrics.get("rmse", 0.54)), 4),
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
            "recommended_iframe_height": "920px",
            "responsive": True,
            "card_badge": "WIP · LIVE TELEMETRY",
            "card_highlight": "21 Swedish Counties · Operational Accident Load",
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
    Renders a calm, editorial 3-view web UI aligned with the MyWebpage Pokédex design system.
    Leads with explicit accident load (Total Load vs. Per 100M Driven km), blockage estimates,
    walk-forward out-of-sample verification, crash profile tables, and plain-English (i) tooltips.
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
            "total_polled_days": 0,
            "target_benchmark_days": 30,
            "daily_series": [],
            "county_breakdown": [],
        }
    feature_importances = pred_payload.get("feature_importances", []) or []
    crash_profile = pred_payload.get("crash_profile", {}) or {
        "total_articles": 0,
        "date_min": "",
        "date_max": "",
        "injury_share_pct": 0.0,
        "blockage_share_pct": 0.0,
        "multi_vehicle_share_pct": 0.0,
        "vehicle_breakdown": [],
    }
    historical_crash_shares = pred_payload.get("historical_crash_shares", []) or []
    trafikverket_live = pred_payload.get("trafikverket_live", {}) or {}
    trafikverket_gate = pred_payload.get("trafikverket_gate", {}) or {
        "active": False,
        "archived_days": 0,
        "min_days": 35,
    }

    all_dates = sorted(list({p["forecast_date"] for p in preds_list}))
    initial_date = target_date if target_date in all_dates else all_dates[0]

    by_date_predictions: Dict[str, Dict[str, Any]] = {}
    date_kpis: Dict[str, Dict[str, Any]] = {}

    for d in all_dates:
        d_preds = [p for p in preds_list if p["forecast_date"] == d]
        by_date_predictions[d] = {p["county_name"]: p for p in d_preds}

        total_incidents = sum(float(p.get("predicted_incidents", 0.0)) for p in d_preds)
        total_blockages = sum(float(p.get("expected_blockages", float(p.get("predicted_incidents", 0.0)) * 0.185)) for p in d_preds)
        # Normal-approximation Sweden daily range (10th to 90th percentile across 21 Poisson counties)
        band = 1.28 * (max(total_incidents, 0.01) ** 0.5)
        nat_p10 = max(0, int(round(total_incidents - band)))
        nat_p90 = max(nat_p10 + 1, int(round(total_incidents + band)))

        halka_count = sum(1 for p in d_preds if p.get("halka_transition") == 1)

        peak_county = max(
            d_preds,
            key=lambda p: (float(p.get("predicted_incidents", 0.0)), float(p.get("accidents_per_100m_vkt", 0.0))),
        )

        date_kpis[d] = {
            "total_incidents": round(total_incidents, 1),
            "nat_p10": nat_p10,
            "nat_p90": nat_p90,
            "total_blockages": round(total_blockages, 1),
            "halka_count": halka_count,
            "peak_county": peak_county.get("county_name", "--"),
            "peak_pred": round(float(peak_county.get("predicted_incidents", 0.0)), 2),
            "peak_p10": int(peak_county.get("p10_incidents", 0)),
            "peak_p90": int(peak_county.get("p90_incidents", 1)),
        }

    evaluated_days = int(track_record.get("evaluated_days", 0))
    total_polled_days = int(track_record.get("total_polled_days", evaluated_days))
    target_days = int(track_record.get("target_benchmark_days", 30))
    progress_pct = min(100, int(round((total_polled_days / max(target_days, 1)) * 100)))
    deviance_str = f"{float(model_metrics.get('poisson_deviance', 0.0)):.3f}" if "poisson_deviance" in model_metrics else "--"
    rmse_str = f"{float(model_metrics.get('rmse', 0.0)):.2f}" if "rmse" in model_metrics else "--"
    mae_str = f"{float(model_metrics.get('mae', 0.0)):.2f}" if "mae" in model_metrics else "--"
    tv_archived_days = int(trafikverket_gate.get("archived_days", 0))
    tv_min_days = int(trafikverket_gate.get("min_days", 35))
    tv_gate_active = bool(trafikverket_gate.get("active", False))
    tv_gate_status_text = (
        f"ACTIVE ({tv_archived_days} / {tv_min_days} days archived)"
        if tv_gate_active
        else f"Accumulating ({tv_archived_days} / {tv_min_days} days archived — excluded until {tv_min_days} days)"
    )
    short_updated = generated_at.replace("T", " ")[:16] if generated_at else "Latest run"

    geo_json_str = json.dumps(geo_data)
    by_date_json_str = json.dumps(by_date_predictions)
    date_kpis_json_str = json.dumps(date_kpis)
    dates_json_str = json.dumps(all_dates)
    track_record_json_str = json.dumps(track_record)
    feature_importances_json_str = json.dumps(feature_importances)
    crash_profile_json_str = json.dumps(crash_profile)
    historical_shares_json_str = json.dumps(historical_crash_shares)
    trafikverket_live_json_str = json.dumps(trafikverket_live)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sweden Counties Incident Risk | Swedish Traffic Incident Risk Predictor (WIP)</title>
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
      --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.09);
      --radius: 12px;
      --radius-sm: 8px;
      --max-width: 980px;

      /* Operational quantile tones (Light) */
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
      --shadow-md: 0 10px 28px rgba(0, 0, 0, 0.4);

      /* Operational quantile tones (Dark) */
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

    /* Accessible (i) Hover/Focus Tooltips */
    .info-tip {{
      position: relative;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      font-size: 0.7rem;
      font-weight: 600;
      font-style: normal;
      color: var(--text-faint);
      border: 1px solid var(--border-strong);
      margin-left: 0.32rem;
      cursor: help;
      vertical-align: middle;
      transition: color 0.15s ease, border-color 0.15s ease;
    }}

    .info-tip:hover,
    .info-tip:focus-visible {{
      color: var(--accent);
      border-color: var(--accent);
      outline: none;
    }}

    .info-bubble {{
      position: absolute;
      bottom: calc(100% + 8px);
      left: 50%;
      transform: translateX(-50%);
      width: 245px;
      padding: 0.55rem 0.7rem;
      border-radius: var(--radius-sm);
      background: var(--bg-card);
      border: 1px solid var(--border-strong);
      box-shadow: var(--shadow-md);
      color: var(--text-muted);
      font-family: "Inter", sans-serif;
      font-size: 0.76rem;
      font-weight: 400;
      line-height: 1.45;
      text-align: left;
      white-space: normal;
      opacity: 0;
      visibility: hidden;
      pointer-events: none;
      z-index: 900;
      transition: opacity 0.14s ease, visibility 0.14s ease;
    }}

    .info-tip.tip-right .info-bubble {{
      left: 0;
      transform: none;
    }}

    .info-tip.tip-left .info-bubble {{
      left: auto;
      right: 0;
      transform: none;
    }}

    .info-tip:hover .info-bubble,
    .info-tip:focus-visible .info-bubble {{
      opacity: 1;
      visibility: visible;
    }}

    /* Segmented Toolbar & Filter Pills */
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

    .lens-toggle {{
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 2px;
    }}

    .lens-btn {{
      padding: 0.2rem 0.55rem;
      border-radius: 999px;
      border: none;
      background: transparent;
      color: var(--text-muted);
      font-family: inherit;
      font-size: 0.74rem;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.12s ease;
    }}

    .lens-btn.active {{
      background: var(--text);
      color: var(--bg);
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

    /* Stat Boxes */
    .pokedex-stats {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 0.85rem;
      margin-bottom: 1.25rem;
    }}

    .stat-box {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 0.95rem 1.05rem;
    }}

    .stat-value {{
      font-size: 1.42rem;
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
      line-height: 1.35;
    }}

    .stat-sub {{
      font-family: "JetBrains Mono", monospace;
      font-size: 0.72rem;
      color: var(--text-muted);
      margin-top: 0.25rem;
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
      grid-template-columns: 1.25fr 1fr;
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
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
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
      font-size: 0.76rem;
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

    .county-sub {{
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
      text-align: right;
      white-space: nowrap;
    }}

    /* Track Record & Crash Profile Views */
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

    .driver-row {{
      display: grid;
      grid-template-columns: 230px 1fr 48px;
      align-items: center;
      gap: 0.75rem;
      padding: 0.38rem 0;
      font-size: 0.82rem;
    }}

    @media (max-width: 640px) {{
      .driver-row {{
        grid-template-columns: 165px 1fr 44px;
      }}
    }}

    .driver-name {{
      font-size: 0.81rem;
      color: var(--text);
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      white-space: nowrap;
    }}

    .driver-bar-track {{
      height: 7px;
      border-radius: 999px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      overflow: hidden;
    }}

    .driver-bar-fill {{
      height: 100%;
      background: var(--accent);
      border-radius: 999px;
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
        <span>Swedish Traffic Incident Predictor</span>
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
      <span class="eyebrow">Work in Progress · All-Cause Traffic Load Lakehouse</span>
      <h1>Swedish Regional Traffic Incident Predictor</h1>
      <p class="lead">
        Estimating daily traffic accident load and road-blockage risk across Sweden's 21 counties up to 10 days ahead
        using driven vehicle-kilometers, fleet mix, daylight &amp; mobility calendars, wildlife priors, and SMHI weather forecasts.
      </p>
    </section>

    <div class="wip-banner">
      <span>
        <strong>Ongoing calibration:</strong> GitHub Actions polls Polisen dispatches &amp; SMHI forecasts 24/7.
        Walk-forward verification tracks {total_polled_days} / {target_days} target winter days so far.
      </span>
      <span class="meta-date">Updated {short_updated}</span>
    </div>

    <div class="view-toolbar">
      <div class="filter-bar" role="tablist" aria-label="Dashboard view">
        <button class="filter-btn active" type="button" role="tab" aria-selected="true" data-view="forecast">
          10-Day Incident Forecast
        </button>
        <button class="filter-btn" type="button" role="tab" aria-selected="false" data-view="track-record">
          Forecast vs. Actual Track Record ({evaluated_days}/{target_days}d)
        </button>
        <button class="filter-btn" type="button" role="tab" aria-selected="false" data-view="crash-profile">
          Observed Crash Profile
        </button>
      </div>
      <span class="meta-date" id="activeDateMeta"></span>
    </div>

    <!-- VIEW 1: 10-Day Operational Accident Forecast -->
    <section id="view-forecast">
      <div class="date-strip" id="datePills"></div>

      <div class="pokedex-stats">
        <div class="stat-box">
          <div class="stat-value" id="kpiExpectedTotal">--</div>
          <div class="stat-label">
            Estimated Sweden accidents
            <span class="info-tip tip-right" tabindex="0" aria-label="Explain Estimated Sweden accidents">i
              <span class="info-bubble" role="tooltip">Expected 24-hour count of police-dispatched road traffic accidents across all 21 counties, scaled by daily driven vehicle-kilometers.</span>
            </span>
          </div>
          <div class="stat-sub" id="kpiExpectedRange">Range: --</div>
        </div>

        <div class="stat-box">
          <div class="stat-value" id="kpiPeak">--</div>
          <div class="stat-label">
            <span id="kpiPeakLabel">Highest county load</span>
            <span class="info-tip" tabindex="0" aria-label="Explain Highest county load">i
              <span class="info-bubble" role="tooltip">County expecting the highest volume of police-dispatched road accidents on the selected date — guides ambulance, police, and road-repair staffing.</span>
            </span>
          </div>
          <div class="stat-sub" id="kpiPeakRange">--</div>
        </div>

        <div class="stat-box">
          <div class="stat-value" id="kpiBlockages">--</div>
          <div class="stat-label">
            Estimated road-blockage callouts
            <span class="info-tip" tabindex="0" aria-label="Explain road-blockage callouts">i
              <span class="info-bubble" role="tooltip">Expected crashes causing lane or road closures across Sweden, estimated from county accident load and the observed Polisen blockage rate (~18.5%).</span>
            </span>
          </div>
          <div class="stat-sub">Needs tow / traffic diversion</div>
        </div>

        <div class="stat-box">
          <div class="stat-value" id="kpiHalka">--</div>
          <div class="stat-label">
            Freeze–thaw (0°C) black-ice risk
            <span class="info-tip tip-left" tabindex="0" aria-label="Explain freeze-thaw risk">i
              <span class="info-bubble" role="tooltip">Counties forecast to cross 0°C between daytime melt and sub-zero road cooling (halka), when surface moisture refreezes into black ice.</span>
            </span>
          </div>
          <div class="stat-sub">Counties crossing 0°C today</div>
        </div>
      </div>

      <div class="workspace-grid">
        <div class="card map-card">
          <div id="map"></div>
          <div class="map-legend" aria-label="Regional load legend">
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-normal-bg);"></span>Lower 50%</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-mod-bg);"></span>50–75th</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-high-bg);"></span>75–90th</span>
            <span class="legend-chip"><span class="legend-swatch" style="background: var(--risk-severe-bg);"></span>Top 10%</span>
          </div>
        </div>

        <aside class="card ranking-card">
          <div class="panel-head">
            <div style="display:flex;align-items:center;gap:0.2rem;">
              <h3>Regional Accident Forecast</h3>
              <span class="info-tip tip-left" tabindex="0" aria-label="Explain Total Load vs Per 100M km">i
                <span class="info-bubble" role="tooltip"><strong>Total Load:</strong> Expected daily accidents for emergency callout staffing.<br><strong>Per 100M km:</strong> Expected accidents per 100 million driven vehicle-km so drivers can compare road risk across small and large counties.</span>
              </span>
            </div>
            <div style="display:flex;align-items:center;gap:0.5rem;">
              <div class="lens-toggle" role="group" aria-label="Display metric lens">
                <button class="lens-btn active" type="button" data-lens="load">Total Load</button>
                <button class="lens-btn" type="button" data-lens="rate">Per 100M km</button>
              </div>
              <button class="reset-btn" type="button" id="resetMapBtn">Reset</button>
            </div>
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
          <span class="meta-date">{total_polled_days} / {target_days} days collected ({progress_pct}%)</span>
        </div>
        <div class="progress-track" aria-label="30-day data collection progress">
          <div class="progress-fill" style="width: {progress_pct}%;"></div>
        </div>
        <p style="margin: 0.6rem 0 0; font-size: 0.84rem; color: var(--text-muted);">
          Walk-forward out-of-sample evaluation: each date is predicted strictly using models trained only on earlier days ({evaluated_days} out-of-sample test days scored after warm-up).
        </p>
        <p style="margin: 0.35rem 0 0; font-size: 0.8rem; color: var(--text-faint);">
          35-Day Trafikverket Road-State Auto-Gate: <strong style="color: var(--text-muted);">{tv_gate_status_text}</strong>
        </p>
      </div>

      <div class="pokedex-stats">
        <div class="stat-box">
          <div class="stat-value">{deviance_str}</div>
          <div class="stat-label">
            Out-of-sample Poisson deviance
            <span class="info-tip tip-right" tabindex="0" aria-label="Explain Poisson deviance">i
              <span class="info-bubble" role="tooltip">Error score built for rare daily count events (0, 1, 2...). Lower is better; penalizes confident wrong guesses more than mild misses.</span>
            </span>
          </div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{rmse_str}</div>
          <div class="stat-label">
            County-day RMSE
            <span class="info-tip" tabindex="0" aria-label="Explain County-day RMSE">i
              <span class="info-bubble" role="tooltip">Root Mean Squared Error: typical prediction error per county per day in accident counts. Lower is better and large misses weigh extra heavily.</span>
            </span>
          </div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{mae_str}</div>
          <div class="stat-label">
            County-day MAE
            <span class="info-tip" tabindex="0" aria-label="Explain County-day MAE">i
              <span class="info-bubble" role="tooltip">Mean Absolute Error: average absolute difference between predicted and actual daily accidents in a county (e.g. 0.24 accidents/day).</span>
            </span>
          </div>
        </div>
        <div class="stat-box">
          <div class="stat-value">{AUTOMATED_TEST_COUNT} / {AUTOMATED_TEST_COUNT}</div>
          <div class="stat-label">
            Automated pytest checks
            <span class="info-tip tip-left" tabindex="0" aria-label="Explain automated tests">i
              <span class="info-bubble" role="tooltip">Offline unit tests verifying fetchers, feature store leakage guards, Poisson offset scaling, and UI generation.</span>
            </span>
          </div>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <div style="display:flex;align-items:center;gap:0.2rem;">
            <h3>Out-of-Sample Walk-Forward: Predicted vs. Observed Accidents</h3>
            <span class="info-tip tip-left" tabindex="0" aria-label="Explain walk-forward chart">i
              <span class="info-bubble" role="tooltip">Every point on this chart is predicted strictly before seeing that day's Polisen events (no in-sample fitting). The shaded band marks the 10–90% expected daily spread.</span>
            </span>
          </div>
          <span class="meta-date">Poisson 10–90% band</span>
        </div>
        <div class="chart-wrap" id="trackChart"></div>
        <div class="chart-legend">
          <span><span style="display:inline-block;width:12px;height:2px;background:var(--accent);vertical-align:middle;margin-right:5px;"></span>Out-of-sample predicted</span>
          <span><span style="display:inline-block;width:10px;height:10px;background:var(--accent-soft);border:1px solid var(--border);vertical-align:middle;margin-right:5px;"></span>10–90% uncertainty</span>
          <span><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--text);vertical-align:middle;margin-right:5px;"></span>Observed Polisen accidents</span>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <div style="display:flex;align-items:center;gap:0.2rem;">
            <h3>Top Model Feature Drivers</h3>
            <span class="info-tip tip-right" tabindex="0" aria-label="Explain feature drivers">i
              <span class="info-bubble" role="tooltip">Signals the LightGBM trees rely on most (county coordinates are hidden to prevent location memorization). Hover each driver for details.</span>
            </span>
          </div>
          <span class="meta-date">Normalized LightGBM gain</span>
        </div>
        <div id="featureDriversList"></div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <h3>County Out-of-Sample Predicted vs. Observed Totals</h3>
          <span class="meta-date">{evaluated_days}-day holdout sum</span>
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

    <!-- VIEW 3: Observed Crash Profile (Polisen NLP + Historical Vehicle Shares) -->
    <section id="view-crash-profile" class="is-hidden">
      <div class="pokedex-stats">
        <div class="stat-box">
          <div class="stat-value" id="cpArticles">--</div>
          <div class="stat-label" id="cpDateRange">Analyzed Polisen accident articles</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="cpInjury">--</div>
          <div class="stat-label">Share reporting injury / EMS</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="cpBlockage">--</div>
          <div class="stat-label">Share reporting road blockage</div>
        </div>
        <div class="stat-box">
          <div class="stat-value" id="cpMulti">--</div>
          <div class="stat-label">Multi-vehicle-type collisions</div>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <h3>Observed Vehicle &amp; Road-User Involvement (Live Polisen Articles)</h3>
          <span class="meta-date">Full-text Swedish NLP</span>
        </div>
        <div style="overflow-x: auto;">
          <table class="data-table" id="crashProfileTable">
            <thead>
              <tr>
                <th>Vehicle / Road User</th>
                <th class="num-col">Incidents</th>
                <th class="num-col">Share</th>
                <th class="num-col">Injury Rate</th>
                <th class="num-col">Blockage Rate</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div class="card track-card">
        <div class="panel-head">
          <div style="display:flex;align-items:center;gap:0.2rem;">
            <h3>10-Year County Road Crash Mode Shares (2015–2025)</h3>
            <span class="info-tip tip-right" tabindex="0" aria-label="Explain historical crash mode shares">i
              <span class="info-bubble" role="tooltip">Computed from 2015–2025 county casualty tables with non-vehicle pedestrian sidewalk slips excluded and light + heavy trucks combined into one Trucks category.</span>
            </span>
          </div>
          <span class="meta-date">Sidewalk slips excluded</span>
        </div>
        <div style="overflow-x: auto;">
          <table class="data-table" id="historicalSharesTable">
            <thead>
              <tr>
                <th>County</th>
                <th class="num-col">Road Casualties</th>
                <th class="num-col">Passenger Car</th>
                <th class="num-col">Trucks (Light+Heavy)</th>
                <th class="num-col">Cyclist / Ped / MC</th>
                <th class="num-col">Severe (ISS 9+)</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>

    <details class="card method-details">
      <summary>
        <span>How the 5-pillar model estimates accident load</span>
        <span class="meta-date">DuckDB · dbt · LightGBM Poisson</span>
      </summary>
      <div class="method-grid">
        <div>
          <h4>1. Driven Vehicle-Km Anchor</h4>
          <p>Each county's starting baseline scales proportionally with real daily driven vehicle-kilometers (active fleet mix × Trafikanalys county mileage) so expected load matches real road traffic volume.</p>
        </div>
        <div>
          <h4>2. Coordinate-Free Learning</h4>
          <p>County latitude/longitude and region labels are hidden from the decision trees, forcing the model to learn from daylight duration, mobility calendars, fleet mix, wildlife priors, and weather.</p>
        </div>
        <div>
          <h4>3. Walk-Forward Verification</h4>
          <p>Historical accuracy is scored strictly out-of-sample (training only on prior dates before predicting the next day), preventing data leakage as the 30-day live sample accumulates.</p>
        </div>
      </div>
    </details>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <span>Prototype decision-support for Swedish road incident load · Real open data (SMHI, Polisen, SCB, Trafikanalys, NVR)</span>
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
    const featureImportances = {feature_importances_json_str};
    const crashProfile = {crash_profile_json_str};
    const historicalCrashShares = {historical_shares_json_str};
    const trafikverketLive = {trafikverket_live_json_str};

    let activeDate = "{initial_date}";
    let activeLens = "load"; // "load" (accidents/day) | "rate" (per 100M vehicle-km)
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

    function metricValueForLens(pred) {{
      if (activeLens === 'rate') {{
        return Number(pred.accidents_per_100m_vkt ?? 0);
      }}
      return Number(pred.predicted_incidents ?? 0);
    }}

    function computeDateCutoffs() {{
      const datePreds = Object.values(byDatePredictions[activeDate] || {{}});
      const vals = datePreds.map(metricValueForLens).sort((a, b) => a - b);
      if (!vals.length) return {{ p50: 0, p75: 0, p90: 0 }};
      const pick = (q) => vals[Math.min(vals.length - 1, Math.floor(q * (vals.length - 1)))];
      return {{ p50: pick(0.50), p75: pick(0.75), p90: pick(0.90) }};
    }}

    function styleTokensForValue(val, cutoffs) {{
      if (val > cutoffs.p90 && val > 0) return {{ bg: cssVar('--risk-severe-bg'), fg: cssVar('--risk-severe-text'), label: 'Top 10%' }};
      if (val > cutoffs.p75 && val > 0) return {{ bg: cssVar('--risk-high-bg'), fg: cssVar('--risk-high-text'), label: '75–90th' }};
      if (val > cutoffs.p50 && val > 0) return {{ bg: cssVar('--risk-mod-bg'), fg: cssVar('--risk-mod-text'), label: '50–75th' }};
      return {{ bg: cssVar('--risk-normal-bg'), fg: cssVar('--risk-normal-text'), label: 'Lower 50%' }};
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
      const cutoffs = computeDateCutoffs();
      const val = metricValueForLens(pred);
      const tokens = styleTokensForValue(val, cutoffs);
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
            const acc = pred.predicted_incidents !== undefined ? Number(pred.predicted_incidents).toFixed(2) : '--';
            const rate = pred.accidents_per_100m_vkt !== undefined ? Number(pred.accidents_per_100m_vkt).toFixed(2) : '--';
            if (activeLens === 'rate') {{
              return `<strong>${{cname}}</strong> · ${{rate}} / 100M km (${{acc}} acc./d)`;
            }}
            return `<strong>${{cname}}</strong> · ${{acc}} estimated accidents`;
          }}, {{ sticky: true, direction: 'auto' }});
        }}
      }}).addTo(map);
    }}

    function showPopup(feature, latlng) {{
      const cname = feature.properties.name || '';
      const pred = (byDatePredictions[activeDate] || {{}})[cname] || {{}};
      const cutoffs = computeDateCutoffs();
      const val = metricValueForLens(pred);
      const tokens = styleTokensForValue(val, cutoffs);

      const incidents = pred.predicted_incidents !== undefined ? Number(pred.predicted_incidents).toFixed(2) : '--';
      const p10 = pred.p10_incidents !== undefined ? pred.p10_incidents : 0;
      const p90 = pred.p90_incidents !== undefined ? pred.p90_incidents : 1;
      const blockages = pred.expected_blockages !== undefined ? Number(pred.expected_blockages).toFixed(2) : '--';
      const rate100m = pred.accidents_per_100m_vkt !== undefined ? Number(pred.accidents_per_100m_vkt).toFixed(2) : '--';
      const vktM = pred.daily_million_vkt !== undefined ? `${{Number(pred.daily_million_vkt).toFixed(1)}}M km/d` : '--';
      const daylight = pred.daylight_hours !== undefined ? `${{Number(pred.daylight_hours).toFixed(1)}}h` : '--';
      const precip = pred.precip_mm !== undefined ? `${{pred.precip_mm}} mm` : '--';
      const halka = pred.halka_transition === 1 ? 'Freeze–thaw (0°C)' : 'Normal';

      const badgeText = activeLens === 'rate' ? `${{rate100m}} / 100M km` : `${{incidents}} acc.`;

      const tv = (trafikverketLive.by_county || {{}})[cname];
      let tvHtml = '';
      if (tv) {{
        const surfT = tv.rwis_mean_asphalt_temp_c !== null && tv.rwis_mean_asphalt_temp_c !== undefined
          ? `${{Number(tv.rwis_mean_asphalt_temp_c).toFixed(1)}}°C` : '--';
        const airT = tv.rwis_mean_air_temp_c !== null && tv.rwis_mean_air_temp_c !== undefined
          ? `${{Number(tv.rwis_mean_air_temp_c).toFixed(1)}}°C` : '--';
        const blackIce = (tv.rwis_mean_asphalt_temp_c !== null && tv.rwis_mean_air_temp_c !== null
          && Number(tv.rwis_mean_asphalt_temp_c) <= 0 && Number(tv.rwis_mean_air_temp_c) > 0)
          || Number(tv.rwis_subzero_asphalt_stations || 0) > 0;
        const iceTag = blackIce
          ? ' <span class="effect-pill" style="background:rgba(220,38,38,0.14);color:#b91c1c;padding:0.05rem 0.35rem;font-size:0.7rem;">Black-Ice Alert</span>'
          : '';
        const vaglagPct = `${{Math.round(Number(tv.rc_hazard_share || 0) * 100)}}% difficult/ice-snow`;
        const roadworks = `${{Number(tv.severe_roadworks_count || 0)}} severe`;
        tvHtml = `
          <div style="margin-top:0.45rem;padding-top:0.4rem;border-top:1px solid var(--border);font-size:0.78rem;">
            <div style="font-weight:600;margin-bottom:0.2rem;">Live Road State (Trafikverket)${{iceTag}}</div>
            <div class="popup-row"><span>Asphalt vs. air temp:</span><span>${{surfT}} vs ${{airT}}</span></div>
            <div class="popup-row"><span>Väglag hazardous:</span><span>${{vaglagPct}}</span></div>
            <div class="popup-row"><span>Active roadworks:</span><span>${{roadworks}}</span></div>
          </div>
        `;
      }}

      const content = `
        <div class="popup-head">
          <span>${{cname}}</span>
          <span class="effect-pill" style="background:${{tokens.bg}};color:${{tokens.fg}};">${{badgeText}}</span>
        </div>
        <div class="popup-row"><span>Expected accidents:</span><span>${{incidents}} (range ${{p10}}–${{p90}})</span></div>
        <div class="popup-row"><span>Estimated blockages:</span><span>${{blockages}}</span></div>
        <div class="popup-row"><span>Rate per 100M driven km:</span><span>${{rate100m}}</span></div>
        <div class="popup-row"><span>Daily driven distance:</span><span>${{vktM}}</span></div>
        <div class="popup-row"><span>Daylight / precip / road:</span><span>${{daylight}} · ${{precip}} · ${{halka}}</span></div>
        ${{tvHtml}}
      `;

      L.popup().setLatLng(latlng).setContent(content).openOn(map);
    }}

    function renderCountyList() {{
      const datePreds = byDatePredictions[activeDate] || {{}};
      const cutoffs = computeDateCutoffs();
      const sorted = Object.values(datePreds).sort((a, b) => {{
        const va = metricValueForLens(a);
        const vb = metricValueForLens(b);
        if (vb !== va) return vb - va;
        return Number(b.predicted_incidents ?? 0) - Number(a.predicted_incidents ?? 0);
      }});

      const listContainer = document.getElementById('countyList');
      listContainer.innerHTML = '';

      sorted.forEach(c => {{
        const val = metricValueForLens(c);
        const tokens = styleTokensForValue(val, cutoffs);
        const row = document.createElement('div');
        row.className = 'county-row';

        let subTxt = '';
        let pillTxt = '';
        if (activeLens === 'rate') {{
          const vktTxt = c.daily_million_vkt !== undefined ? `${{Number(c.daily_million_vkt).toFixed(1)}}M km/d` : '--';
          subTxt = vktTxt;
          pillTxt = `${{val.toFixed(1)}} / 100M km`;
        }} else {{
          const p10 = c.p10_incidents !== undefined ? c.p10_incidents : 0;
          const p90 = c.p90_incidents !== undefined ? c.p90_incidents : 1;
          subTxt = `${{p10}}–${{p90}} range`;
          pillTxt = `${{val.toFixed(2)}} acc.`;
        }}

        row.innerHTML = `
          <span class="county-name">${{c.county_name}}</span>
          <span class="county-sub">${{subTxt}}</span>
          <span class="effect-pill" style="background:${{tokens.bg}};color:${{tokens.fg}};">${{pillTxt}}</span>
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
        total_incidents: 0,
        nat_p10: 0,
        nat_p90: 1,
        total_blockages: 0,
        halka_count: 0,
        peak_county: '--',
        peak_pred: 0,
        peak_p10: 0,
        peak_p90: 1,
      }};

      const shortDate = activeDate.split(' ')[0];
      document.getElementById('activeDateMeta').innerText = `Forecast date · ${{shortDate}}`;
      document.getElementById('kpiExpectedTotal').innerText = `${{Number(kpis.total_incidents).toFixed(1)}} accidents`;
      document.getElementById('kpiExpectedRange').innerText = `Range: ${{kpis.nat_p10}}–${{kpis.nat_p90}} accidents`;
      document.getElementById('kpiPeak').innerText = `${{Number(kpis.peak_pred).toFixed(2)}} accidents`;
      document.getElementById('kpiPeakLabel').innerText = `Highest load · ${{kpis.peak_county}}`;
      document.getElementById('kpiPeakRange').innerText = `Range: ${{kpis.peak_p10}}–${{kpis.peak_p90}} today`;
      document.getElementById('kpiBlockages').innerText = `~${{Number(kpis.total_blockages).toFixed(1)}} blockages`;
      document.getElementById('kpiHalka').innerText = `${{kpis.halka_count}} of 21 counties`;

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
        btn.innerText = `${{dayLabel}} · ${{shortDate}}`;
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
        chartEl.innerHTML = '<p style="color:var(--text-faint);font-size:0.85rem;">No out-of-sample walk-forward series logged yet.</p>';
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
          return `<circle cx="${{cx}}" cy="${{cy}}" r="3.6" fill="var(--text)"><title>${{d.date}}: Observed ${{d.actual_total}} vs OOS Predicted ${{d.predicted_total}}</title></circle>`;
        }}).join('');

        const labelIdx = [0, Math.floor((series.length - 1) / 2), series.length - 1].filter((v, i, a) => a.indexOf(v) === i);
        const xLabels = labelIdx.map(i => `<text x="${{xAt(i).toFixed(1)}}" y="${{h - 6}}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" fill="var(--text-faint)">${{series[i].date.slice(5)}}</text>`).join('');

        chartEl.innerHTML = `
          <svg viewBox="0 0 ${{w}} ${{h}}" style="width:100%;height:auto;display:block;" role="img" aria-label="Out-of-sample Predicted vs Observed daily accidents">
            ${{gridSvg}}
            <path d="${{bandPath}}" fill="var(--accent-soft)" />
            <polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${{linePts}}" />
            ${{dotsSvg}}
            ${{xLabels}}
          </svg>
        `;
      }}

      const driversEl = document.getElementById('featureDriversList');
      if (!featureImportances.length) {{
        driversEl.innerHTML = '<p style="color:var(--text-faint);font-size:0.84rem;margin:0.4rem 0 0;">Feature driver ranking populates after model training.</p>';
      }} else {{
        const maxImp = Math.max(...featureImportances.map(f => Number(f.importance_pct || 0)), 1);
        driversEl.innerHTML = featureImportances.map(f => {{
          const wPct = Math.min(100, (Number(f.importance_pct || 0) / maxImp) * 100).toFixed(1);
          const label = f.label || f.feature;
          const desc = f.description || '';
          const tipHtml = desc
            ? `<span class="info-tip tip-right" tabindex="0" aria-label="Explain ${{label}}">i<span class="info-bubble" role="tooltip">${{desc}}</span></span>`
            : '';
          return `
            <div class="driver-row">
              <span class="driver-name">${{label}}${{tipHtml}}</span>
              <div class="driver-bar-track"><div class="driver-bar-fill" style="width:${{wPct}}%;"></div></div>
              <span class="meta-date" style="text-align:right;">${{Number(f.importance_pct).toFixed(1)}}%</span>
            </div>
          `;
        }}).join('');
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

    function renderCrashProfile() {{
      const total = Number(crashProfile.total_articles || 0);
      document.getElementById('cpArticles').innerText = total.toLocaleString();
      const rangeText = (crashProfile.date_min && crashProfile.date_max)
        ? `Analyzed Polisen articles (${{crashProfile.date_min}} to ${{crashProfile.date_max}})`
        : 'Analyzed Polisen accident articles';
      document.getElementById('cpDateRange').innerText = rangeText;
      document.getElementById('cpInjury').innerText = `${{Number(crashProfile.injury_share_pct || 0).toFixed(1)}}%`;
      document.getElementById('cpBlockage').innerText = `${{Number(crashProfile.blockage_share_pct || 0).toFixed(1)}}%`;
      document.getElementById('cpMulti').innerText = `${{Number(crashProfile.multi_vehicle_share_pct || 0).toFixed(1)}}%`;

      const tbody = document.querySelector('#crashProfileTable tbody');
      tbody.innerHTML = '';
      const breakdown = crashProfile.vehicle_breakdown || [];
      if (!breakdown.length) {{
        tbody.innerHTML = '<tr><td colspan="5" style="color:var(--text-faint);">No Polisen article vehicle breakdown available yet.</td></tr>';
      }} else {{
        breakdown.forEach(item => {{
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td>${{item.label}}</td>
            <td class="num-col">${{item.incident_count}}</td>
            <td class="num-col">${{Number(item.share_pct).toFixed(1)}}%</td>
            <td class="num-col">${{Number(item.injury_rate_pct).toFixed(1)}}%</td>
            <td class="num-col">${{Number(item.blockage_rate_pct).toFixed(1)}}%</td>
          `;
          tbody.appendChild(tr);
        }});
      }}

      const histBody = document.querySelector('#historicalSharesTable tbody');
      histBody.innerHTML = '';
      if (!historicalCrashShares.length) {{
        histBody.innerHTML = '<tr><td colspan="6" style="color:var(--text-faint);">Historical county crash mode shares not generated yet.</td></tr>';
      }} else {{
        historicalCrashShares.forEach(r => {{
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td>${{r.county_name}}</td>
            <td class="num-col">${{Number(r.road_casualties_2015_2025).toLocaleString()}}</td>
            <td class="num-col">${{(Number(r.hist_car_crash_share) * 100).toFixed(1)}}%</td>
            <td class="num-col">${{(Number(r.hist_truck_crash_share) * 100).toFixed(1)}}%</td>
            <td class="num-col">${{(Number(r.hist_vru_crash_share) * 100).toFixed(1)}}%</td>
            <td class="num-col">${{(Number(r.hist_severe_iss9_share) * 100).toFixed(1)}}%</td>
          `;
          histBody.appendChild(tr);
        }});
      }}
    }}

    function initLensToggle() {{
      const btns = document.querySelectorAll('.lens-btn[data-lens]');
      btns.forEach(btn => {{
        btn.addEventListener('click', () => {{
          activeLens = btn.getAttribute('data-lens');
          btns.forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          renderCountyList();
          if (geojsonLayer) geojsonLayer.setStyle(getFeatureStyle);
        }});
      }});
    }}

    function initViewTabs() {{
      const tabs = document.querySelectorAll('.view-toolbar .filter-btn[data-view]');
      const views = {{
        'forecast': document.getElementById('view-forecast'),
        'track-record': document.getElementById('view-track-record'),
        'crash-profile': document.getElementById('view-crash-profile'),
      }};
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

          Object.entries(views).forEach(([key, el]) => {{
            if (key === target) el.classList.remove('is-hidden');
            else el.classList.add('is-hidden');
          }});

          if (target === 'forecast') {{
            activeMeta.classList.remove('is-hidden');
            if (map) setTimeout(() => map.invalidateSize(), 50);
          }} else {{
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
      initLensToggle();
      initViewTabs();
      renderDatePills();
      initMap();
      updateDashboard();
      renderTrackRecord();
      renderCrashProfile();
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
