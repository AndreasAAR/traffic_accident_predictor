import os
import sys
import json
import duckdb
import pandas as pd
import numpy as np
import streamlit as st
from streamlit_folium import folium_static
import folium

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(REPO_ROOT)

from visualization.export_static_map import (
    COLOR_TIERS,
    TIER_LABELS,
    DEFAULT_PRED_JSON,
    DEFAULT_GEOJSON,
)

# Page configuration
st.set_page_config(
    page_title="Sweden Traffic Incident Forecaster",
    page_icon="🇸🇪",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Styling
st.markdown("""
<style>
    .metric-card {
        background-color: #f8f9fa;
        border-left: 4px solid #1abc9c;
        padding: 15px;
        border-radius: 6px;
        margin-bottom: 10px;
    }
    .badge-severe { background-color: #e74c3c; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; }
    .badge-high { background-color: #e67e22; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; }
    .badge-moderate { background-color: #f1c40f; color: black; padding: 3px 8px; border-radius: 4px; font-weight: bold; }
    .badge-low { background-color: #2ecc71; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_predictions():
    if not os.path.exists(DEFAULT_PRED_JSON):
        return None
    with open(DEFAULT_PRED_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@st.cache_data
def load_geojson():
    if not os.path.exists(DEFAULT_GEOJSON):
        return None
    with open(DEFAULT_GEOJSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@st.cache_data
def load_recent_police_events():
    con = duckdb.connect(os.path.join(REPO_ROOT, "data", "lakehouse.duckdb"), read_only=True)
    dbt_dir = os.path.join(REPO_ROOT, "dbt_project").replace("\\", "/")
    con.execute(f"SET file_search_path = '{dbt_dir}'")
    try:
        df = con.execute("""
            SELECT 
                event_timestamp,
                event_date,
                county_name,
                incident_category,
                event_name,
                event_summary
            FROM stg_polisen_events
            WHERE incident_category IN ('traffic_accident', 'traffic_hazard')
            ORDER BY event_timestamp DESC
            LIMIT 15
        """).fetchdf()
        return df
    finally:
        con.close()


@st.cache_data
def load_strada_monthly_kpis():
    con = duckdb.connect(os.path.join(REPO_ROOT, "data", "lakehouse.duckdb"), read_only=True)
    dbt_dir = os.path.join(REPO_ROOT, "dbt_project").replace("\\", "/")
    con.execute(f"SET file_search_path = '{dbt_dir}'")
    try:
        df = con.execute("""
            SELECT 
                year_month,
                incident_year,
                incident_month,
                county_code,
                county_name,
                capital,
                police_region,
                total_casualties,
                severe_injuries,
                moderate_injuries,
                light_injuries,
                baseline_monthly_mean,
                vs_historical_baseline_pct,
                yoy_change_pct,
                rolling_12m_casualties,
                registered_passenger_cars,
                casualties_per_10k_vehicles
            FROM mart_strada_monthly_kpis
            ORDER BY incident_year DESC, incident_month DESC, county_code ASC
        """).fetchdf()
        return df
    finally:
        con.close()


def render_folium_map(geo_data, pred_map, active_date):
    m = folium.Map(
        location=[62.5, 16.5],
        zoom_start=5,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    def style_function(feature):
        cname = feature["properties"].get("name", "")
        pred = pred_map.get(cname, {})
        tier = pred.get("risk_tier", "LOW")
        color = COLOR_TIERS.get(tier, "#95a5a6")
        return {
            "fillColor": color,
            "color": "#2c3e50",
            "weight": 1.5,
            "fillOpacity": 0.65,
        }

    for feature in geo_data["features"]:
        cname = feature["properties"].get("name", "")
        pred = pred_map.get(cname, {})
        feature["properties"]["predicted_incidents"] = pred.get("predicted_incidents", "N/A")
        feature["properties"]["daily_baseline"] = pred.get("daily_baseline", "N/A")
        feature["properties"]["risk_pct_change"] = f"{pred.get('risk_pct_change', 0.0):+.1f}%"
        feature["properties"]["relative_risk_ratio"] = f"{pred.get('relative_risk_ratio', 1.0):.2f}x"
        feature["properties"]["risk_tier"] = pred.get("risk_tier", "LOW")
        feature["properties"]["capital"] = pred.get("capital", "N/A")
        feature["properties"]["avg_temp_c"] = pred.get("avg_temp_c", "N/A")
        feature["properties"]["precip_mm"] = pred.get("precip_mm", "N/A")
        feature["properties"]["temp_change_24h"] = f"{pred.get('temp_change_24h', 0.0):+.1f}°C"
        halka = "⚠️ Halka Alert (Freeze-Thaw)" if pred.get("halka_transition") == 1 else "Normal Surface"
        feature["properties"]["halka_status"] = halka

    folium.GeoJson(
        geo_data,
        name="Risk Choropleth",
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(
            fields=["name", "risk_tier", "predicted_incidents", "daily_baseline", "risk_pct_change", "avg_temp_c", "precip_mm", "halka_status"],
            aliases=["County:", "Risk Tier:", "Predicted Accidents:", "19-Yr Baseline Mean:", "vs Baseline:", "Mean Temp (°C):", "Precipitation (mm):", "Road Condition:"],
            labels=True,
        ),
        popup=folium.GeoJsonPopup(
            fields=["name", "capital", "risk_tier", "predicted_incidents", "daily_baseline", "relative_risk_ratio", "avg_temp_c", "temp_change_24h", "precip_mm", "halka_status"],
            aliases=["County:", "Capital Centroid:", "Risk Level:", "Expected Dispatches:", "19-Yr Baseline Mean:", "Risk Multiplier:", "Forecast Temp:", "24h Temp Trend:", "Rain/Snow:", "Road Ice Hazard:"],
            labels=True,
        ),
    ).add_to(m)

    return m


def main():
    st.title("🇸🇪 Swedish Road Incident & Weather Risk Forecaster")
    st.caption("Analytical Lakehouse & Poisson Machine Learning Platform | Decision Support for Emergency Services (Polisen, Räddningstjänsten)")

    pred_data = load_predictions()
    geo_data = load_geojson()

    if not pred_data or not geo_data:
        st.error("Prediction matrix or GeoJSON assets not found. Run models.inference first.")
        return

    preds_list = pred_data.get("predictions", [])
    df_preds = pd.DataFrame(preds_list)
    available_dates = sorted(df_preds["forecast_date"].unique().tolist())

    # Sidebar Controls
    with st.sidebar:
        st.header("⚙️ Forecast Horizon")
        selected_date = st.select_slider(
            "Select Forecast Target Date (10-Day Timeline)",
            options=available_dates,
            value=available_dates[0],
        )

        st.markdown("---")
        st.markdown("### 🚦 Risk Tier Reference")
        for tier, label in TIER_LABELS.items():
            color = COLOR_TIERS[tier]
            st.markdown(f"<div style='margin-bottom: 5px;'><span style='background:{color}; width:14px; height:14px; display:inline-block; border-radius:3px; margin-right:8px;'></span><strong>{tier}:</strong> {label}</div>", unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("### 📊 Architecture & Engine")
        st.markdown("""
        * **Lakehouse:** DuckDB & Parquet
        * **Transformation:** dbt-duckdb
        * **Model:** LightGBM Poisson Regressor
        * **Denominators:** SCB & Trafa exposure offsets
        * **Weather API:** SMHI snow1g 10-day NWP
        """)

    # Filter to active date
    df_active = df_preds[df_preds["forecast_date"] == selected_date].copy()
    pred_map = {row["county_name"]: row for _, row in df_active.iterrows()}

    # Two Cleanly Separated Views to prevent mixing operational dispatches with official monthly statistics
    tab_forecast, tab_strada = st.tabs([
        "🔮 10-Day Operational Risk Forecaster (Police Dispatch Alerts)",
        "📊 Official STRADA Monthly Macro KPIs & Trends (Transportstyrelsen)"
    ])

    with tab_forecast:
        st.info("ℹ️ **Operational Decision Support:** Forward predictions model daily police dispatch volume and weather hazard risk (SMHI 10-day). Historical STRADA monthly data serves as a macro-seasonal prior baseline.")

        # Top KPI Metrics Bar
        col1, col2, col3, col4 = st.columns(4)
        severe_count = (df_active["risk_tier"] == "SEVERE").sum()
        high_count = (df_active["risk_tier"] == "HIGH").sum()
        halka_count = (df_active["halka_transition"] == 1).sum()
        total_predicted = df_active["predicted_incidents"].sum()

        col1.metric("🔴 Severe Risk Counties", f"{severe_count} / 21")
        col2.metric("🟠 High Risk Counties", f"{high_count} / 21")
        col3.metric("⚠️ Halka (Freeze-Thaw) Alerts", f"{halka_count} Counties")
        col4.metric("📈 Total Predicted Incidents", f"{total_predicted:.1f}")

        # Layout: Map & Regional Risk Ranking
        map_col, stats_col = st.columns([7, 5])

        with map_col:
            st.subheader(f"🗺️ Regional Risk Map: {selected_date}")
            m = render_folium_map(geo_data, pred_map, selected_date)
            folium_static(m, width=720, height=580)

        with stats_col:
            st.subheader("📋 Regional Risk & Historical Baseline Prior")
            df_active["risk_pct_change_fmt"] = df_active["risk_pct_change"].apply(lambda v: f"{v:+.1f}%" if pd.notnull(v) else "N/A")
            df_active["multiplier_fmt"] = df_active["relative_risk_ratio"].apply(lambda v: f"{v:.2f}x" if pd.notnull(v) else "N/A")
            df_sorted = df_active.sort_values("predicted_incidents", ascending=False)[
                ["county_name", "risk_tier", "predicted_incidents", "daily_baseline", "multiplier_fmt", "risk_pct_change_fmt", "avg_temp_c", "precip_mm"]
            ].rename(columns={
                "county_name": "County",
                "risk_tier": "Risk Tier",
                "predicted_incidents": "Exp. Incidents",
                "daily_baseline": "19-Yr Baseline Mean",
                "multiplier_fmt": "Multiplier",
                "risk_pct_change_fmt": "vs Normal",
                "avg_temp_c": "Temp (°C)",
                "precip_mm": "Precip (mm)",
            })
            st.dataframe(df_sorted, use_container_width=True, height=540)

        st.markdown("---")

        # Lower Panels: Live Police Ground Truth Alerts & Model Evaluation
        alert_col, eval_col = st.columns([6, 6])

        with alert_col:
            st.subheader("🚨 Live Polisen Incident Ground-Truth Feed")
            try:
                police_df = load_recent_police_events()
                if not police_df.empty:
                    st.dataframe(
                        police_df[["event_timestamp", "county_name", "event_name", "event_summary"]].rename(columns={
                            "event_timestamp": "Timestamp",
                            "county_name": "County",
                            "event_name": "Event",
                            "event_summary": "Details",
                        }),
                        use_container_width=True,
                        height=300,
                    )
                else:
                    st.info("No recent police events recorded.")
            except Exception as e:
                st.warning(f"Could not load live police feed: {e}")

        with eval_col:
            st.subheader("🎯 Recruiter Showcase: Model Performance & Accuracy")
            st.markdown("""
            **Validation Framework (Walk-Forward Temporal Split):**
            * **Loss Function:** Poisson Deviance Loss with exposure offset $\log(\text{Registered Passenger Cars})$
            * **Operational Mapping:** Localized empirical regional percentiles ($P_{50}, P_{75}, P_{90}$)
            * **Anti-Leakage Protocol:** 24h embargo buffer between training cutoff and forecast horizons
            """)
            st.info("💡 **Why Poisson?** Incident occurrences are non-negative, discrete, and right-skewed. Poisson regression prevents negative predictions and scales naturally with population traffic density.")

    with tab_strada:
        st.subheader("📊 Official STRADA Road Safety Statistics (Transportstyrelsen)")
        st.caption("Official verified hospital- and police-recorded road casualties (2007–2025+) across Sweden's 21 counties. Updated continuously on a monthly release cycle.")

        df_strada = load_strada_monthly_kpis()
        if df_strada is None or df_strada.empty:
            st.warning("STRADA monthly KPI data not available.")
        else:
            col_f1, col_f2 = st.columns([1, 1])
            counties = ["All Sweden (Aggregated)"] + sorted(df_strada["county_name"].unique().tolist())
            selected_county = col_f1.selectbox("Filter by County", options=counties, index=0)

            years = sorted(df_strada["incident_year"].unique().tolist(), reverse=True)
            selected_year = col_f2.selectbox("Focus Year", options=["All Historical (2007-Present)"] + [str(y) for y in years], index=1)

            # Filter
            df_filtered = df_strada.copy()
            if selected_county != "All Sweden (Aggregated)":
                df_filtered = df_filtered[df_filtered["county_name"] == selected_county]

            # Latest month KPI cards
            latest_row = df_filtered.iloc[0] if not df_filtered.empty else None
            if latest_row is not None:
                kpi1, kpi2, kpi3, kpi4 = st.columns(4)
                latest_ym = latest_row["year_month"]
                latest_cas = df_filtered[df_filtered["year_month"] == latest_ym]["total_casualties"].sum()
                latest_base = df_filtered[df_filtered["year_month"] == latest_ym]["baseline_monthly_mean"].sum()
                base_diff = round((latest_cas - latest_base) / latest_base * 100.0, 1) if latest_base > 0 else 0.0

                kpi1.metric("🗓️ Latest Reported Period", f"{latest_ym}")
                kpi2.metric("🚗 Total Casualties", f"{int(latest_cas):,}", delta=f"{base_diff:+.1f}% vs 19-Yr Baseline", delta_color="inverse")
                kpi3.metric("📐 19-Yr Historical Baseline", f"{int(latest_base):,} Mean / Month")

                total_veh = df_filtered[df_filtered["year_month"] == latest_ym]["registered_passenger_cars"].sum()
                rate_10k = round(latest_cas / (total_veh / 10000.0), 2) if total_veh > 0 else 0.0
                kpi4.metric("🛡️ Casualties per 10k Cars", f"{rate_10k:.2f}")

            # Plot timeline
            st.markdown("### 📈 Multi-Year Casualty Trajectory")
            if selected_year != "All Historical (2007-Present)":
                df_chart_data = df_filtered[df_filtered["incident_year"] == int(selected_year)]
            else:
                df_chart_data = df_filtered

            timeline_agg = df_chart_data.groupby("year_month")[["total_casualties", "severe_injuries", "moderate_injuries", "light_injuries"]].sum().sort_index()
            st.line_chart(timeline_agg, height=320)

            # Data table
            st.markdown("### 📋 Monthly Casualty Breakdown Table")
            df_display = df_filtered[[
                "year_month", "county_name", "total_casualties", "severe_injuries", "moderate_injuries", "light_injuries",
                "baseline_monthly_mean", "vs_historical_baseline_pct", "yoy_change_pct", "casualties_per_10k_vehicles"
            ]].rename(columns={
                "year_month": "Period",
                "county_name": "County",
                "total_casualties": "Total Casualties",
                "severe_injuries": "Severe (ISS 9+)",
                "moderate_injuries": "Moderate (ISS 4-8)",
                "light_injuries": "Light (ISS 1-3)",
                "baseline_monthly_mean": "19-Yr Baseline Mean",
                "vs_historical_baseline_pct": "vs Baseline (%)",
                "yoy_change_pct": "YoY Change (%)",
                "casualties_per_10k_vehicles": "Per 10k Vehicles",
            })
            st.dataframe(df_display, use_container_width=True, height=400)


if __name__ == "__main__":
    main()
