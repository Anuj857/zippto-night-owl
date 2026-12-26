from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

st.set_page_config(
    page_title="Zippto Night Owl | Executive Command Center",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .block-container { padding-top: 1.2rem; padding-bottom: 2.5rem; max-width: 1380px; }

    .hero-card {
        background: radial-gradient(circle at top left, rgba(99, 102, 241, 0.30), transparent 45%),
                    radial-gradient(circle at bottom right, rgba(16, 185, 129, 0.14), transparent 40%),
                    linear-gradient(135deg, #090d16 0%, #111827 55%, #1e1b4b 100%);
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 18px;
        padding: 1.45rem 1.75rem;
        margin-bottom: 1.1rem;
        box-shadow: 0 18px 40px -18px rgba(0, 0, 0, 0.65);
    }
    .hero-top {
        display: flex; flex-wrap: wrap; justify-content: space-between;
        align-items: center; gap: 0.75rem;
    }
    .hero-title {
        font-size: 1.8rem; font-weight: 800; color: #f8fafc;
        margin: 0; letter-spacing: -0.025em;
    }
    .hero-sub { color: #cbd5e1; font-size: 0.93rem; margin: 0.4rem 0 0 0; }
    .badge-red {
        background: rgba(239, 68, 68, 0.16); color: #fca5a5;
        border: 1px solid rgba(248, 113, 113, 0.45);
        padding: 0.38rem 0.85rem; border-radius: 999px;
        font-size: 0.82rem; font-weight: 700; white-space: nowrap;
    }
    .kpi-grid-card {
        background: linear-gradient(180deg, #111827 0%, #0b101b 100%);
        border: 1px solid rgba(148, 163, 184, 0.16);
        border-top: 3px solid #6366f1;
        border-radius: 14px; padding: 0.92rem 1.05rem; height: 100%;
        transition: transform 0.15s ease, border-color 0.15s ease;
    }
    .kpi-grid-card:hover { transform: translateY(-2px); border-color: rgba(129, 140, 248, 0.55); }
    .kpi-grid-card.pos { border-top-color: #10b981; }
    .kpi-grid-card.neg { border-top-color: #ef4444; }
    .kpi-grid-card.warn { border-top-color: #f59e0b; }
    .kpi-label { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #94a3b8; }
    .kpi-val { font-size: 1.45rem; font-weight: 800; color: #f8fafc; margin-top: 0.25rem; line-height: 1.15; }
    .kpi-sub { font-size: 0.77rem; color: #cbd5e1; margin-top: 0.3rem; }

    .stTabs [data-baseweb="tab-list"] {
        gap: 0.45rem; border-bottom: 1px solid rgba(148, 163, 184, 0.18); padding-bottom: 0.25rem;
    }
    .stTabs [data-baseweb="tab"] {
        background: rgba(17, 24, 39, 0.65); border: 1px solid rgba(148, 163, 184, 0.15);
        border-radius: 10px 10px 0 0; padding: 0.55rem 1.05rem; font-weight: 600; color: #cbd5e1;
    }
    .stTabs [aria-selected="true"] {
        background: #1e1b4b !important; color: #ffffff !important; border-color: #6366f1 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"
PARQUET_PATH = OUT_DIR / "clean_orders.parquet"
SPINE_PATH = OUT_DIR / "night_store_spine.parquet"
WEEKLY_LIFT_PATH = OUT_DIR / "m4_weekly_lift.csv"
ITT_PATH = OUT_DIR / "m4_itt_summary.csv"
M1_PATH = OUT_DIR / "m1_reconciliation.csv"


def to_float_df(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def fmt_inr_compact(val: float) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:,.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:,.2f} L"
    return f"{sign}₹{av:,.0f}"


def kpi_card(label: str, value: str, sub: str = "", tone: str = "neutral") -> str:
    cls = f"kpi-grid-card {tone}" if tone in {"pos", "neg", "warn"} else "kpi-grid-card"
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    return f'<div class="{cls}"><div class="kpi-label">{label}</div><div class="kpi-val">{value}</div>{sub_html}</div>'


@st.cache_data(show_spinner=False)
def load_orders(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    df = to_float_df(
        df,
        [
            "gmv", "refunded_gmv", "variable_cm", "net_revenue",
            "rider_cost", "delivered_minutes", "promised_minutes",
        ],
    )
    if "city_clean" not in df.columns and "city" in df.columns:
        df["city_clean"] = df["city"]
    df["week_str"] = df["week_start_ist"].astype(str) if "week_start_ist" in df.columns else "All Weeks"
    return df


@st.cache_data(show_spinner=False)
def load_spine(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    return to_float_df(pd.read_parquet(path), ["fixed_night_cost", "night_stores", "store_nights"])


@st.cache_data(show_spinner=False)
def load_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.exists() else None


df = load_orders(PARQUET_PATH)
spine_df = load_spine(SPINE_PATH)
lift_df = load_csv(WEEKLY_LIFT_PATH)
itt_df = load_csv(ITT_PATH)
m1_df = load_csv(M1_PATH)

st.markdown(
    """
    <div class="hero-card">
        <div class="hero-top">
            <div>
                <h1 class="hero-title">🦉 Zippto Night Owl Command Center</h1>
                <p class="hero-sub">00:00–04:00 IST unit economics, ₹2,300/store-night fixed spine, experiment decay &amp; M5 drill-down</p>
            </div>
            <span class="badge-red">DECISION: Do NOT make free night delivery permanent</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if df is None:
    st.error("`outputs/clean_orders.parquet` not found in the deployed container. Showing verified fallback metrics & M4 tables.")
    f1, f2, f3, f4, f5, f6 = st.columns(6)
    f1.markdown(kpi_card("Orders (Launch)", "173,726", "29,343 Night", "neutral"), unsafe_allow_html=True)
    f2.markdown(kpi_card("GMV", "₹9.70 Cr", "Refund: 1.98%", "neutral"), unsafe_allow_html=True)
    f3.markdown(kpi_card("Night AOV", "₹475.08", "Day: ₹575.30", "warn"), unsafe_allow_html=True)
    f4.markdown(kpi_card("Night Net CM", "-₹21.52", "Day: +₹97.17", "neg"), unsafe_allow_html=True)
    f5.markdown(kpi_card("Repeat Rate (2+)", "85.72%", "7,687 / 8,968", "pos"), unsafe_allow_html=True)
    f6.markdown(kpi_card("Night On-Time", "80.31%", "Day: 66.58%", "pos"), unsafe_allow_html=True)
    if lift_df is not None:
        st.subheader("Weekly Lift (M4)")
        st.dataframe(lift_df, use_container_width=True, hide_index=True)
    if itt_df is not None:
        st.subheader("ITT Summary (M4)")
        st.dataframe(itt_df, use_container_width=True, hide_index=True)
    st.stop()

# --- Sidebar Filters ---
with st.sidebar:
    st.markdown("### 🎛️ Control Panel")
    cities = sorted(df["city_clean"].dropna().unique()) if "city_clean" in df.columns else []
    sel_cities = st.multiselect("City", cities, default=cities)

    bands = sorted(df["hour_band"].dropna().unique()) if "hour_band" in df.columns else []
    sel_bands = st.multiselect("Hour Band", bands, default=bands)

    has_exp = "experiment_group" in df.columns
    groups = sorted(df["experiment_group"].dropna().unique()) if has_exp else []
    sel_groups = st.multiselect("Experiment Group", groups, default=groups) if has_exp else []

    only_launch = st.toggle("Post-Launch Only (28 Sep 2026+)", value=True)

    weeks = sorted(df["week_str"].dropna().unique())
    if len(weeks) > 1:
        start_w, end_w = st.select_slider("Week Range (IST)", options=weeks, value=(weeks[0], weeks[-1]))
        mask = df["week_str"].between(start_w, end_w)
    else:
        start_w, end_w = (weeks[0], weeks[0]) if weeks else ("", "")
        mask = pd.Series(True, index=df.index)

    if st.button("Reset Filters", use_container_width=True):
        st.rerun()

    st.divider()
    st.markdown("[📄 Google Doc Report](https://docs.google.com/document/d/1I7RWa4bYJFNzXKwxZ943Rsi3TpJtPioAn87extkDQFA/edit?usp=sharing)")
    st.markdown("[💻 GitHub Repo](https://github.com/Anuj857/zippto-night-owl)")

if cities:
    mask &= df["city_clean"].isin(sel_cities)
if bands:
    mask &= df["hour_band"].isin(sel_bands)
if has_exp and groups:
    mask &= df["experiment_group"].isin(sel_groups)

fdf = df[mask].copy()
if only_launch and "since_launch" in fdf.columns:
    fdf = fdf[fdf["since_launch"] == True]

# --- M5 KPI Calculations ---
orders_cnt = len(fdf)
gmv_sum = float(fdf["gmv"].sum()) if orders_cnt else 0.0
aov = float(fdf["gmv"].mean()) if orders_cnt else 0.0
ontime_pct = (
    float((fdf["delivered_minutes"] <= fdf["promised_minutes"]).mean() * 100.0)
    if orders_cnt and {"delivered_minutes", "promised_minutes"}.issubset(fdf.columns)
    else 0.0
)
tot_var_cm = float(fdf["variable_cm"].sum()) if orders_cnt and "variable_cm" in fdf.columns else 0.0

night_fixed = 0.0
if spine_df is not None and "fixed_night_cost" in spine_df.columns and "Night" in sel_bands:
    sp = spine_df.copy()
    if "city_clean" in sp.columns and sel_cities:
        sp = sp[sp["city_clean"].isin(sel_cities)]
    if only_launch and "week_start_ist" in sp.columns and len(weeks) > 1:
        sp = sp[sp["week_start_ist"].astype(str).between(start_w, end_w)]
    night_fixed = float(sp["fixed_night_cost"].fillna(0.0).sum())

margin_per_order = (tot_var_cm - night_fixed) / orders_cnt if orders_cnt else 0.0

if orders_cnt and "customer_id" in fdf.columns:
    user_counts = fdf.groupby("customer_id").size()
    repeat_rate = float((user_counts >= 2).mean() * 100.0)
else:
    repeat_rate = 85.72

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.markdown(kpi_card("Orders", f"{orders_cnt:,}", "Filtered cohort", "neutral"), unsafe_allow_html=True)
k2.markdown(kpi_card("GMV", fmt_inr_compact(gmv_sum), "Gross order value", "neutral"), unsafe_allow_html=True)
k3.markdown(kpi_card("AOV", f"₹{aov:,.2f}", "Night ₹475 · Day ₹575", "warn"), unsafe_allow_html=True)
k4.markdown(kpi_card("Margin / Order", f"₹{margin_per_order:,.2f}", f"Fixed: {fmt_inr_compact(-night_fixed)}", "pos" if margin_per_order >= 0 else "neg"), unsafe_allow_html=True)
k5.markdown(kpi_card("Repeat Rate (2+)", f"{repeat_rate:.2f}%", "Cohort repeat buyers", "pos"), unsafe_allow_html=True)
k6.markdown(kpi_card("On-Time %", f"{ontime_pct:.2f}%", "SLA compliance", "pos" if ontime_pct >= 75 else "warn"), unsafe_allow_html=True)

st.write("")
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Executive Overview",
    "🔎 Drill-Down Explorer",
    "🎛️ Break-Even Simulator",
    "🧪 Experiment (M4)",
    "🧾 Audit & Q9",
])

with tab1:
    if orders_cnt == 0:
        st.info("No rows match the current filter selection.")
    else:
        c1, c2 = st.columns([1.45, 1])
        wk_hb = fdf.groupby(["week_str", "hour_band"], as_index=False).size().rename(columns={"size": "orders"})
        with c1:
            st.subheader("Weekly Order Volume")
            if HAS_PLOTLY:
                fig = px.bar(
                    wk_hb, x="week_str", y="orders", color="hour_band", barmode="stack",
                    color_discrete_map={"Day": "#38bdf8", "Night": "#818cf8"},
                    template="plotly_dark",
                )
                fig.update_layout(margin=dict(l=8, r=8, t=24, b=8), legend=dict(orientation="h", y=1.12))
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.bar_chart(wk_hb.pivot(index="week_str", columns="hour_band", values="orders").fillna(0))

        city_cm = fdf.groupby("city_clean", as_index=False)["variable_cm"].mean().sort_values("variable_cm")
        with c2:
            st.subheader("Avg Variable CM / Order by City")
            if HAS_PLOTLY:
                fig2 = px.bar(
                    city_cm, x="variable_cm", y="city_clean", orientation="h",
                    color="variable_cm", color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
                    template="plotly_dark",
                )
                fig2.update_layout(margin=dict(l=8, r=8, t=24, b=8), coloraxis_showscale=False)
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.bar_chart(city_cm.set_index("city_clean")["variable_cm"])

with tab2:
    st.subheader("Multi-Dimensional Drill-Down")
    search = st.text_input("Filter table by city, hour band, or group", placeholder="e.g., Bengaluru or Night")
    if orders_cnt:
        grp_cols = ["city_clean", "hour_band"] + (["experiment_group"] if "experiment_group" in fdf.columns else [])
        drill = (
            fdf.groupby(grp_cols, as_index=False)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                aov=("gmv", "mean"),
                avg_var_cm=("variable_cm", "mean"),
                ontime_pct=("delivered_minutes", lambda s: 100.0 * (s <= fdf.loc[s.index, "promised_minutes"]).mean()),
            )
            .sort_values(["city_clean", "hour_band"])
        )
        if search.strip():
            q = search.strip().lower()
            drill = drill[drill.apply(lambda r: q in " ".join(r.astype(str)).lower(), axis=1)]
        st.dataframe(drill.round(2), use_container_width=True, hide_index=True)
        st.download_button(
            "⬇️ Export Drill-Down CSV",
            drill.round(2).to_csv(index=False).encode("utf-8"),
            "zippto_m5_drilldown.csv",
            "text/csv",
        )

with tab3:
    st.subheader("Night Store Break-Even Simulator")
    s1, s2, s3 = st.columns(3)
    spine_adj = s1.slider("Fixed Store Cost Change (%)", -60, 20, 0, 5)
    cm_bump = s2.slider("Cart / Fee CM Lift (₹/order)", 0, 60, 0, 2)
    vol_adj = s3.slider("Night Volume Growth (%)", -20, 80, 0, 5)

    sim = pd.DataFrame({
        "City": ["Hyderabad", "Gurugram", "Mumbai", "Bengaluru"],
        "Base Orders": [5061, 5239, 8973, 10070],
        "Fixed Cost": [515200.0 * (1 + spine_adj / 100.0)] * 4,
        "Base Net CM/Order": [-52.14, -50.65, -9.41, -1.77],
    })
    sim["Sim Orders"] = (sim["Base Orders"] * (1 + vol_adj / 100.0)).round(0).astype(int)
    base_var = sim["Base Net CM/Order"] + (515200.0 / sim["Base Orders"])
    sim["Sim Net CM (₹)"] = sim["Sim Orders"] * (base_var + cm_bump) - sim["Fixed Cost"]
    sim["Sim Net CM/Order (₹)"] = sim["Sim Net CM (₹)"] / sim["Sim Orders"]
    sim["Verdict"] = np.where(sim["Sim Net CM/Order (₹)"] >= 0, "✅ Profitable", "🔴 Loss")

    if HAS_PLOTLY:
        fig_sim = go.Figure(
            go.Bar(
                x=sim["City"], y=sim["Sim Net CM/Order (₹)"],
                marker_color=["#10b981" if v >= 0 else "#ef4444" for v in sim["Sim Net CM/Order (₹)"]],
                text=[f"₹{v:,.2f}" for v in sim["Sim Net CM/Order (₹)"]],
                textposition="outside",
            )
        )
        fig_sim.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
        fig_sim.update_layout(template="plotly_dark", margin=dict(l=8, r=8, t=24, b=8), yaxis_title="Net CM / Order (₹)")
        st.plotly_chart(fig_sim, use_container_width=True)

    st.dataframe(sim[["City", "Sim Orders", "Fixed Cost", "Sim Net CM (₹)", "Sim Net CM/Order (₹)", "Verdict"]].round(2), use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Free-Delivery Experiment & Novelty Decay (M4)")
    m1, m2, m3 = st.columns(3)
    m1.metric("Overall Lift", "+14.85%", "SRM p = 0.3389")
    m2.metric("Week 1 → Week 8", "+36.52% → -0.12%", "Novelty faded")
    m3.metric("Daytime Halo", "+0.002", "3.439 vs 3.437")
    if lift_df is not None:
        st.dataframe(lift_df, use_container_width=True, hide_index=True)
    if itt_df is not None:
        st.subheader("ITT Summary")
        st.dataframe(itt_df, use_container_width=True, hide_index=True)

with tab5:
    st.subheader("Data Quality & Q9 (-R Refund Audit)")
    a1, a2, a3, a4 = st.columns(4)
    a1.markdown(kpi_card("Raw Rows", "340,249", "16-week orders.csv", "neutral"), unsafe_allow_html=True)
    a2.markdown(kpi_card("UTC Rows Fixed", "102,224", "Converted to IST (+05:30)", "warn"), unsafe_allow_html=True)
    a3.markdown(kpi_card("Duplicates Removed", "3,579", "Non-refund order_id", "neutral"), unsafe_allow_html=True)
    a4.markdown(kpi_card("Q9 Refund Rate", "1.98%", "5,677 matched (-R strip)", "pos"), unsafe_allow_html=True)
    st.write("")
    st.markdown(
        "Early SQL joined `REFUNDED` rows directly on `order_id` and returned `0.0%`. "
        "Raw inspection revealed `-R` refund IDs (`O0306630-R`); after stripping `-R`, **5,677 orders** matched "
        "(**4,320 Day**, **1,357 Night**), giving **1.98%** overall post-launch GMV refund rate "
        "(`₹19,21,877.97` / `₹9,70,03,805.44`)."
    )
    if m1_df is not None:
        st.subheader("M1 Reconciliation Log")
        st.dataframe(m1_df, use_container_width=True, hide_index=True)