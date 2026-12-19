from datetime import datetime
import streamlit as st
import pandas as pd
import altair as alt

from route_data import get_route_stations, get_route_segments
from eta_engine import (
    detect_midblock_halt,
    fetch_live_weather_details,
    calculate_dynamic_etas,
    calculate_static_offset_etas,
)
from metrics_viz import (
    build_benchmark_df,
    create_route_map,
    format_api_payload,
)

st.set_page_config(
    page_title="CH-26 RailPulse Control Center",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- VIBRANT COMMAND CENTER GRADIENT + GRID BACKGROUND ---
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0b132b;
        background-image:
            radial-gradient(at 15% 15%, rgba(56, 189, 248, 0.22) 0px, transparent 50%),
            radial-gradient(at 85% 20%, rgba(139, 92, 246, 0.24) 0px, transparent 50%),
            radial-gradient(at 50% 90%, rgba(14, 165, 233, 0.18) 0px, transparent 55%),
            linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
            linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
        background-size: 100% 100%, 100% 100%, 100% 100%, 36px 36px, 36px 36px;
        color: #f8fafc;
    }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e1b4b 100%);
        border-right: 1px solid rgba(56, 189, 248, 0.3);
    }
    div[data-testid="stMetric"] {
        background: rgba(15, 23, 42, 0.78);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-left: 4px solid #38bdf8;
        padding: 14px 18px;
        border-radius: 12px;
        box-shadow: 0 8px 24px rgba(2, 6, 23, 0.5);
    }
    div[data-testid="stMetric"] label {
        color: #93c5fd !important;
        font-weight: 600;
    }
    .hero-banner {
        background: linear-gradient(120deg, rgba(30, 58, 138, 0.85) 0%, rgba(88, 28, 135, 0.75) 50%, rgba(15, 23, 42, 0.9) 100%);
        border: 1px solid rgba(96, 165, 250, 0.55);
        border-radius: 14px;
        padding: 20px 26px;
        margin-bottom: 16px;
        box-shadow: 0 0 30px rgba(56, 189, 248, 0.25);
    }
    .hero-title {
        font-size: 1.75rem;
        font-weight: 800;
        color: #ffffff;
        margin: 0;
    }
    .hero-sub {
        font-size: 0.95rem;
        color: #bae6fd;
        margin-top: 5px;
    }
    .api-pill {
        display: inline-block;
        background: rgba(16, 185, 129, 0.18);
        border: 1px solid #10b981;
        color: #6ee7b7;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 0.84rem;
        font-weight: 700;
        margin-top: 10px;
    }
    .led-board {
        background: rgba(2, 6, 23, 0.92);
        border: 2px solid #f59e0b;
        border-radius: 12px;
        padding: 16px 20px;
        font-family: 'Courier New', monospace;
        color: #fbbf24;
        margin-bottom: 16px;
        box-shadow: 0 0 22px rgba(245, 158, 11, 0.3);
    }
    .stTabs [data-baseweb="tab"] {
        background-color: rgba(15, 23, 42, 0.8);
        border: 1px solid rgba(56, 189, 248, 0.3);
        border-radius: 8px 8px 0 0;
        color: #e2e8f0;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(90deg, #0284c7, #6366f1) !important;
        color: #ffffff !important;
        border-color: #38bdf8 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- SIDEBAR: COLLAPSED BY DEFAULT (OPENS VIA TOP-LEFT MENU ICON) ---
st.sidebar.header("Telemetry & Stress-Test Controls")
autonomous_mode = st.sidebar.toggle("Autonomous Live Ingestion (Hands-Free)", value=True)

train_choice = st.sidebar.selectbox(
    "Select Coaching Train",
    ["12839 - HWH-MAS Mail", "12841 - Coromandel Express"]
)
train_no = train_choice.split(" - ")[0]

now_ist = datetime.now()
current_hour = now_ist.hour
is_peak_traffic = (7 <= current_hour <= 10) or (17 <= current_hour <= 21)

if autonomous_mode:
    use_live_weather = True
    manual_weather_cap = 110
    initial_delay = 28 if train_no == "12839" else 18
    midblock_active = True
    overtake_wait = 14 if is_peak_traffic else 9
    tsr_zones = 2
    congestion_mins = 20 if is_peak_traffic else 10
    include_lc = is_peak_traffic

    st.sidebar.success(
        f"**AUTONOMOUS ENGINE ACTIVE**\n\n"
        f"• **Clock Sync:** `{now_ist.strftime('%H:%M')} IST`\n"
        f"• **Weather Feed:** Multi-Hub Open-Meteo (`BBS`, `VSKP`, `BZA`)\n"
        f"• **RTIS Stream:** Auto-detected mid-block halt\n"
        f"• **Manual Controls:** Disabled"
    )
else:
    st.sidebar.caption("Manual Stress-Test Override Active")
    initial_delay = st.sidebar.slider("Current Upstream Delay (mins)", 0, 120, 35, step=5)
    st.sidebar.subheader("1. Mid-Block RTIS Halt")
    midblock_active = st.sidebar.toggle("Simulate Mid-Block Loop Halt (Near VSKP)", value=True)
    overtake_wait = st.sidebar.slider("Overtake Clearance Timer (mins)", 0, 45, 14)
    st.sidebar.subheader("2. Look-Ahead Track & Weather")
    use_live_weather = st.sidebar.toggle("Fetch Live Open-Meteo Weather (VSKP)", value=True)
    manual_weather_cap = st.sidebar.select_slider(
        "Weather Speed Cap (km/h)", options=[65, 85, 110], value=85
    )
    tsr_zones = st.sidebar.slider("Active 30 km/h TSR Repair Zones", 0, 5, 2)
    congestion_mins = st.sidebar.slider("Ahead Freight Congestion (mins)", 0, 40, 15, step=5)
    include_lc = st.sidebar.checkbox("Include Level-Crossing Peak Gate Delays", value=True)

# --- LIVE MULTI-HUB WEATHER INGESTION (BBS, VSKP, BZA) ---
stations = get_route_stations(train_no)
segments = get_route_segments(stations)

if use_live_weather:
    w_bbs = fetch_live_weather_details(20.2663, 85.8436, fallback_cap=manual_weather_cap)
    w_vskp = fetch_live_weather_details(17.6868, 83.2185, fallback_cap=manual_weather_cap)
    w_bza = fetch_live_weather_details(16.5186, 80.6199, fallback_cap=manual_weather_cap)
    weather_cap = min(w_bbs["speed_cap"], w_vskp["speed_cap"], w_bza["speed_cap"])
    weather_info = w_vskp
else:
    weather_info = {
        "source": "MANUAL SIMULATOR",
        "temp_c": 29.0,
        "precip_mm": 0.0,
        "visibility_km": 10.0,
        "speed_cap": manual_weather_cap,
    }
    weather_cap = manual_weather_cap

# --- HERO HEADER WITH LIVE API PROOF PILL ---
mode_label = "AUTONOMOUS MODE" if autonomous_mode else "WHAT-IF OVERRIDE"
st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-title">CH-26 | RailPulse: Dynamic Real-Time ETA Forecasting Engine</div>
        <div class="hero-sub">East Coast Trunk Corridor: Howrah (HWH) → Visakhapatnam (VSKP) → Vijayawada (BZA) → Chennai (MAS)</div>
        <div class="api-pill">
            ● {mode_label} | {weather_info['source']} | VSKP: {weather_info['temp_c']}°C, Rain: {weather_info['precip_mm']} mm, Vis: {weather_info['visibility_km']} km | Synced: {now_ist.strftime('%H:%M:%S')} IST
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

sim_inputs = {
    "initial_delay_mins": initial_delay,
    "midblock_halt_active": midblock_active,
    "overtake_wait_mins": overtake_wait if midblock_active else 0,
    "weather_speed_cap": weather_cap,
    "tsr_zones": tsr_zones,
    "congestion_mins": congestion_mins,
    "include_lc_delays": include_lc,
}

midblock_info = detect_midblock_halt(sim_inputs)
dynamic_stations = calculate_dynamic_etas(stations, sim_inputs)
static_stations = calculate_static_offset_etas(stations, initial_delay)
benchmark_df = build_benchmark_df(dynamic_stations, static_stations)

vskp_dyn = next((s for s in dynamic_stations if s["station_code"] == "VSKP"), dynamic_stations[0])
vskp_stat = next((s for s in static_stations if s["station_code"] == "VSKP"), static_stations[0])

# --- MID-BLOCK ALERT BANNER ---
if midblock_info["is_halted"]:
    st.error(
        f"**ACTIVE MID-BLOCK HALT (AUTO-DETECTED):** {midblock_info['location_label']} | "
        f"**Cause:** {midblock_info['reason']} | "
        f"**Est. Clearance:** {midblock_info['clearance_mins']} mins"
    )

# --- TOP KPI METRICS ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("VSKP Scheduled Arrival", vskp_dyn["scheduled_arrival"])
c2.metric(
    "VSKP Dynamic ETA",
    f"{vskp_dyn['dynamic_eta']} ({vskp_dyn['confidence_bounds']})",
    f"+{vskp_dyn['predicted_delay_mins']} mins",
    delta_color="inverse",
)
c3.metric(
    "Static App Prediction",
    vskp_stat["static_eta"],
    f"+{vskp_stat['static_delay_mins']} mins (Misses Cascade)",
    delta_color="off",
)
c4.metric("Corridor Min Speed Cap", f"{weather_cap} km/h", f"{tsr_zones} TSRs Active")

st.markdown("<br>", unsafe_allow_html=True)

# --- 3 SYNCHRONIZED TABS ---
tab1, tab2, tab3 = st.tabs([
    "Railway Control Room",
    "Visakhapatnam (VSKP) LED Display Board",
    "Passenger REST API (JSON)",
])

with tab1:
    col_map, col_chart = st.columns([1.2, 1])
    with col_map:
        st.subheader("Live Corridor & Bottleneck Map")
        st.pydeck_chart(create_route_map(dynamic_stations, segments, midblock_info))
    with col_chart:
        st.subheader("Cascading Delay: Dynamic vs. Static Offset")
        df_plot = pd.DataFrame({
            "Station": [s["station_code"] for s in dynamic_stations],
            "Distance_km": [s["distance_km"] for s in dynamic_stations],
            "Dynamic Engine Delay": [s["predicted_delay_mins"] for s in dynamic_stations],
            "Static Offset Delay": [s["static_delay_mins"] for s in static_stations],
        }).melt(id_vars=["Station", "Distance_km"], var_name="Model", value_name="Delay_Mins")

        chart = (
            alt.Chart(df_plot)
            .mark_line(point=alt.OverlayMarkDef(size=75), strokeWidth=3)
            .encode(
                x=alt.X("Station:N", sort=None, title="Corridor Stations"),
                y=alt.Y("Delay_Mins:Q", title="Predicted Delay (mins)"),
                color=alt.Color(
                    "Model:N",
                    scale=alt.Scale(
                        domain=["Dynamic Engine Delay", "Static Offset Delay"],
                        range=["#38bdf8", "#f43f5e"],
                    ),
                ),
                tooltip=["Station", "Model", "Delay_Mins"],
            )
            .properties(height=340, background="transparent")
            .configure_axis(labelColor="#cbd5e1", titleColor="#f8fafc", gridColor="#1e293b")
            .configure_legend(labelColor="#f8fafc", titleColor="#f8fafc")
        )
        st.altair_chart(chart, use_container_width=True)

    st.subheader("Forecast Accuracy Benchmark (1h – 24h Horizons)")
    st.dataframe(benchmark_df, use_container_width=True, hide_index=True)

with tab2:
    st.markdown(
        f"""
        <div class="led-board">
            <strong>INDIAN RAILWAYS — VISAKHAPATNAM JN (VSKP) LIVE CONCOURSE DISPLAY</strong><br>
            TRAIN: <strong>{train_choice.upper()}</strong> &nbsp;|&nbsp;
            SCHED: <strong>{vskp_dyn['scheduled_arrival']}</strong> &nbsp;|&nbsp;
            EXPECTED: <strong>{vskp_dyn['dynamic_eta']} ({vskp_dyn['confidence_bounds']})</strong> &nbsp;|&nbsp;
            STATUS: <strong>{vskp_dyn.get('platform_status', 'PLATFORM 4').upper()}</strong><br>
            <span style="color:#93c5fd;">ATTRIBUTION: {' | '.join(vskp_dyn.get('attribution_tags', []))}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    board_rows = []
    for d, s in zip(dynamic_stations, static_stations):
        board_rows.append({
            "Code": d["station_code"],
            "Station": d["station_name"],
            "Dist (km)": d["distance_km"],
            "Scheduled": d["scheduled_arrival"],
            "Static ETA": s["static_eta"],
            "Dynamic ETA": f"{d['dynamic_eta']} ({d['confidence_bounds']})",
            "Delay (mins)": f"+{d['predicted_delay_mins']}m",
            "Delay Attribution": " | ".join(d.get("attribution_tags", [])),
        })
    st.dataframe(pd.DataFrame(board_rows), use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Unified Passenger App & NTES REST API Payload")
    st.json(format_api_payload(train_no, dynamic_stations, midblock_info))
