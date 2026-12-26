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

# --- Custom Executive Styling (CSS) ---
st.markdown(
    """
    <style>
    /* Global spacing & font polish */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
    }
    /* Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #312e81 100%);
        padding: 1.75rem 2rem;
        border-radius: 16px;
        color: #f8fafc;
        margin-bottom: 1.25rem;
        border: 1px solid rgba(148, 163, 184, 0.2);
        box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.35);
    }
    .hero-title {
        font-size: 2rem;
        font-weight: 800;
        margin: 0 0 0.35rem 0;
        letter-spacing: -0.02em;
    }
    .hero-sub {
        font-size: 0.98rem;
        color: #cbd5e1;
        margin: 0 0 0.9rem 0;
    }
    .verdict-pill {
        display: inline-block;
        background: rgba(239, 68, 68, 0.18);
        border: 1px solid rgba(248, 113, 113, 0.45);
        color: #fecaca;
        padding: 0.4rem 0.9rem;
        border-radius: 999px;
        font-size: 0.88rem;
        font-weight: 600;
    }
    /* KPI Cards */
    .kpi-card {
        background: #111827;
        border: 1px solid #1f2937;
        border-top: 3px solid #6366f1;
        border-radius: 12px;
        padding: 1rem 1.1rem;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.18);
        height: 100%;
    }
    .kpi-card.neg { border-top-color: #ef4444; }
    .kpi-card.pos { border-top-color: #10b981; }
    .kpi-card.warn { border-top-color: #f59e0b; }
    .kpi-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #9ca3af;
        margin-bottom: 0.35rem;
    }
    .kpi-value {
        font-size: 1.55rem;
        font-weight: 700;
        color: #f9fafb;
        line-height: 1.2;
    }
    .kpi-delta {
        font-size: 0.8rem;
        margin-top: 0.3rem;
        color: #cbd5e1;
    }
    /* Tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 0.5rem 1.1rem;
        font-weight: 600;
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


def to_float_df(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


@st.cache_data(show_spinner=False)
def load_orders(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    num_cols = [
        "gmv",
        "refunded_gmv",
        "variable_cm",
        "net_revenue",
        "rider_cost",
        "delivered_minutes",
        "promised_minutes",
    ]
    df = to_float_df(df, num_cols)
    if "city_clean" not in df.columns and "city" in df.columns:
        df["city_clean"] = df["city"]
    if "week_start_ist" in df.columns:
        df["week_str"] = df["week_start_ist"].astype(str)
    else:
        df["week_str"] = "All Weeks"
    return df


@st.cache_data(show_spinner=False)
def load_spine(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    spine = pd.read_parquet(path)
    return to_float_df(spine, ["fixed_night_cost", "night_stores", "store_nights"])


@st.cache_data(show_spinner=False)
def load_csv_if_exists(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    return pd.read_csv(path)


def kpi_html(label: str, value: str, delta: str = "", tone: str = "neutral") -> str:
    tone_cls = f"kpi-card {tone}" if tone in {"neg", "pos", "warn"} else "kpi-card"
    delta_html = f'<div class="kpi-delta">{delta}</div>' if delta else ""
    return (
        f'<div class="{tone_cls}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f"{delta_html}"
        f"</div>"
    )


if not PARQUET_PATH.exists():
    st.error("`outputs/clean_orders.parquet` not found. Run your DuckDB pipeline first.")
    st.stop()

df = load_orders(PARQUET_PATH)
spine_df = load_spine(SPINE_PATH)
lift_df = load_csv_if_exists(WEEKLY_LIFT_PATH)
itt_df = load_csv_if_exists(ITT_PATH)

# --- Sidebar Controls ---
with st.sidebar:
    st.markdown("## 🦉 Zippto Controls")
    st.caption("Filter orders, time window, and experiment cohort.")

    cities = sorted(df["city_clean"].dropna().unique()) if "city_clean" in df.columns else []
    sel_cities = st.multiselect("Cities", cities, default=cities)

    bands = sorted(df["hour_band"].dropna().unique()) if "hour_band" in df.columns else []
    sel_bands = st.multiselect("Hour Band", bands, default=bands)

    has_exp = "experiment_group" in df.columns
    groups = sorted(df["experiment_group"].dropna().unique()) if has_exp else []
    sel_groups = st.multiselect("Experiment Group", groups, default=groups) if has_exp else []

    only_launch = st.toggle("Post-Launch Only (28 Sep 2026+)", value=True)

    weeks = sorted(df["week_str"].dropna().unique())
    if len(weeks) > 1:
        start_w, end_w = st.select_slider(
            "Week Range (IST)",
            options=weeks,
            value=(weeks[0], weeks[-1]),
        )
        week_mask = df["week_str"].between(start_w, end_w)
    else:
        start_w, end_w = (weeks[0], weeks[0]) if weeks else ("", "")
        week_mask = pd.Series(True, index=df.index)

    st.divider()
    st.caption("📌 **Dataset Scope**")
    st.caption("• Raw rows: 340,249\n• Clean delivered: 316,981\n• Refund rate (`-R` strip): **1.98%**")

# Apply Filters
mask = week_mask.copy()
if cities:
    mask &= df["city_clean"].isin(sel_cities)
if bands:
    mask &= df["hour_band"].isin(sel_bands)
if has_exp and groups:
    mask &= df["experiment_group"].isin(sel_groups)

fdf = df[mask].copy()
if only_launch and "since_launch" in fdf.columns:
    fdf = fdf[fdf["since_launch"] == True]

# --- Hero Banner ---
st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-title">🦉 Zippto Night Owl — Executive Command Center</div>
        <div class="hero-sub">
            Unit economics, store-night fixed cost spine (₹2,300/night), and free-delivery experiment readout (IST).
        </div>
        <span class="verdict-pill">
            VERDICT: Do NOT make free night delivery permanent — consolidate Hyderabad &amp; Gurugram first
        </span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Compute Top KPIs ---
total_orders = len(fdf)
gmv_sum = float(fdf["gmv"].sum()) if "gmv" in fdf.columns and total_orders else 0.0
ref_sum = float(fdf["refunded_gmv"].fillna(0.0).sum()) if "refunded_gmv" in fdf.columns and total_orders else 0.0
net_gmv = gmv_sum - ref_sum
aov = float(fdf["gmv"].mean()) if "gmv" in fdf.columns and total_orders else 0.0

if {"delivered_minutes", "promised_minutes"}.issubset(fdf.columns) and total_orders:
    ontime_pct = float((fdf["delivered_minutes"] <= fdf["promised_minutes"]).mean() * 100.0)
else:
    ontime_pct = 0.0

avg_var_cm = float(fdf["variable_cm"].mean()) if "variable_cm" in fdf.columns and total_orders else 0.0
tot_var_cm = float(fdf["variable_cm"].sum()) if "variable_cm" in fdf.columns and total_orders else 0.0

night_fixed_cost = 0.0
if spine_df is not None and "fixed_night_cost" in spine_df.columns and "Night" in sel_bands:
    sp = spine_df.copy()
    if "city_clean" in sp.columns and sel_cities:
        sp = sp[sp["city_clean"].isin(sel_cities)]
    if only_launch and "week_start_ist" in sp.columns and len(weeks) > 1:
        sp = sp[sp["week_start_ist"].astype(str).between(start_w, end_w)]
    night_fixed_cost = float(sp["fixed_night_cost"].fillna(0.0).sum())

net_after_fixed = tot_var_cm - night_fixed_cost

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.markdown(kpi_html("Delivered Orders", f"{total_orders:,}", "Filtered cohort", "neutral"), unsafe_allow_html=True)
c2.markdown(kpi_html("Net GMV", f"₹{net_gmv/1e7:,.2f} Cr" if net_gmv >= 1e7 else f"₹{net_gmv:,.0f}", f"Gross: ₹{gmv_sum:,.0f}", "neutral"), unsafe_allow_html=True)
c3.markdown(kpi_html("Avg Order Value", f"₹{aov:,.2f}", "Night ₹475 vs Day ₹575", "warn"), unsafe_allow_html=True)
c4.markdown(kpi_html("On-Time %", f"{ontime_pct:.2f}%", "Night is faster (80.3%)", "pos" if ontime_pct >= 75 else "warn"), unsafe_allow_html=True)
c5.markdown(kpi_html("Var CM / Order", f"₹{avg_var_cm:,.2f}", "Before fixed store cost", "pos" if avg_var_cm >= 0 else "neg"), unsafe_allow_html=True)
c6.markdown(kpi_html("Net CM (Post-Fixed)", f"₹{net_after_fixed/1e5:,.2f} L", f"Fixed: -₹{night_fixed_cost/1e5:,.2f} L", "pos" if net_after_fixed >= 0 else "neg"), unsafe_allow_html=True)

st.write("")

# --- Tabs ---
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📊 Overview & Trends",
        "🏪 City Profitability",
        "🎛️ What-If Simulator",
        "🧪 Experiment & Novelty",
        "🧾 Data Audit & Q9",
    ]
)

with tab1:
    if total_orders == 0:
        st.warning("No orders match the selected filters.")
    else:
        col_l, col_r = st.columns([1.8, 1.2])
        with col_l:
            st.subheader("Weekly Orders by Hour Band")
            wk_hb = (
                fdf.groupby(["week_str", "hour_band"], as_index=False)
                .size()
                .rename(columns={"size": "orders"})
            )
            if HAS_PLOTLY:
                fig_wk = px.bar(
                    wk_hb,
                    x="week_str",
                    y="orders",
                    color="hour_band",
                    barmode="stack",
                    color_discrete_map={"Day": "#38bdf8", "Night": "#6366f1"},
                    labels={"week_str": "Week (IST)", "orders": "Orders", "hour_band": "Band"},
                    template="plotly_dark",
                )
                fig_wk.update_layout(margin=dict(l=10, r=10, t=20, b=10), legend=dict(orientation="h", y=1.12))
                st.plotly_chart(fig_wk, use_container_width=True)
            else:
                st.bar_chart(wk_hb.pivot(index="week_str", columns="hour_band", values="orders").fillna(0))

        with col_r:
            st.subheader("Weekly Variable CM (₹)")
            wk_cm = (
                fdf.groupby(["week_str", "hour_band"], as_index=False)["variable_cm"]
                .sum()
            )
            if HAS_PLOTLY:
                fig_cm = px.line(
                    wk_cm,
                    x="week_str",
                    y="variable_cm",
                    color="hour_band",
                    markers=True,
                    color_discrete_map={"Day": "#10b981", "Night": "#f59e0b"},
                    labels={"week_str": "Week (IST)", "variable_cm": "Variable CM (₹)", "hour_band": "Band"},
                    template="plotly_dark",
                )
                fig_cm.update_layout(margin=dict(l=10, r=10, t=20, b=10), legend=dict(orientation="h", y=1.12))
                st.plotly_chart(fig_cm, use_container_width=True)
            else:
                st.line_chart(wk_cm.pivot(index="week_str", columns="hour_band", values="variable_cm").fillna(0))

        st.subheader("Day vs Night Summary")
        hb_tbl = (
            fdf.groupby("hour_band", as_index=False)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                aov=("gmv", "mean"),
                ontime_pct=("delivered_minutes", lambda s: 100.0 * (s <= fdf.loc[s.index, "promised_minutes"]).mean()),
                total_var_cm=("variable_cm", "sum"),
                avg_var_cm=("variable_cm", "mean"),
            )
        )
        st.dataframe(hb_tbl.round(2), use_container_width=True, hide_index=True)

with tab2:
    if total_orders == 0:
        st.warning("No data available for selected filters.")
    else:
        st.subheader("City × Hour Band Breakdown")
        city_tbl = (
            fdf.groupby(["city_clean", "hour_band"], as_index=False)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                aov=("gmv", "mean"),
                total_var_cm=("variable_cm", "sum"),
                avg_var_cm=("variable_cm", "mean"),
            )
            .sort_values(["city_clean", "hour_band"])
        )
        st.dataframe(city_tbl.round(2), use_container_width=True, hide_index=True)

        if spine_df is not None and "Night" in sel_bands:
            st.subheader("Night Store Fixed Cost Overlay (Why Margins Flip Negative)")
            sp = spine_df.copy()
            if "city_clean" in sp.columns and sel_cities:
                sp = sp[sp["city_clean"].isin(sel_cities)]
            spine_city = sp.groupby("city_clean", as_index=False)["fixed_night_cost"].sum()
            night_orders_city = (
                fdf[fdf["hour_band"] == "Night"]
                .groupby("city_clean", as_index=False)
                .agg(
                    night_orders=("order_id", "count"),
                    night_var_cm=("variable_cm", "sum"),
                )
            )
            overlay = night_orders_city.merge(spine_city, on="city_clean", how="outer").fillna(0.0)
            overlay["night_var_cm"] = pd.to_numeric(overlay["night_var_cm"], errors="coerce").fillna(0.0)
            overlay["fixed_night_cost"] = pd.to_numeric(overlay["fixed_night_cost"], errors="coerce").fillna(0.0)
            overlay["net_night_cm"] = overlay["night_var_cm"] - overlay["fixed_night_cost"]
            overlay["net_cm_per_night_order"] = np.where(
                overlay["night_orders"] > 0,
                overlay["net_night_cm"] / overlay["night_orders"],
                np.nan,
            )
            overlay = overlay.sort_values("net_cm_per_night_order")

            col_a, col_b = st.columns([1.2, 1])
            with col_a:
                if HAS_PLOTLY:
                    fig_city = px.bar(
                        overlay,
                        x="city_clean",
                        y="net_cm_per_night_order",
                        color="net_cm_per_night_order",
                        color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
                        text_auto=".2f",
                        labels={"city_clean": "City", "net_cm_per_night_order": "Net Night CM / Order (₹)"},
                        template="plotly_dark",
                    )
                    fig_city.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
                    fig_city.update_layout(margin=dict(l=10, r=10, t=20, b=10), coloraxis_showscale=False)
                    st.plotly_chart(fig_city, use_container_width=True)
                else:
                    st.bar_chart(overlay.set_index("city_clean")["net_cm_per_night_order"])

            with col_b:
                st.dataframe(overlay.round(2), use_container_width=True, hide_index=True)

        st.download_button(
            "⬇️ Download Filtered City Summary (CSV)",
            data=city_tbl.round(2).to_csv(index=False).encode("utf-8"),
            file_name="zippto_city_summary.csv",
            mime="text/csv",
        )

with tab3:
    st.subheader("🎛️ Interactive Break-Even Simulator (Night Operations)")
    st.caption("Adjust levers below to test when each city flips from loss-making to profitable.")

    s1, s2, s3 = st.columns(3)
    cost_mult = s1.slider("Fixed Store Cost Adjustment (%)", -50, 20, 0, step=5, help="Simulate consolidating dark stores or trimming night hours.")
    vol_lift = s2.slider("Night Order Volume Growth (%)", -20, 80, 0, step=5, help="Simulate higher order density.")
    extra_cm = s3.slider("Extra CM / Night Order (₹)", 0, 50, 0, step=2, help="Simulate minimum cart threshold or delivery fee tweak.")

    base_cities = pd.DataFrame(
        {
            "City": ["Hyderabad", "Gurugram", "Mumbai", "Bengaluru"],
            "Night Orders": [5061, 5239, 8973, 10070],
            "Base Fixed Cost (₹)": [515200.0, 515200.0, 515200.0, 515200.0],
            "Base Net CM/Order (₹)": [-52.14, -50.65, -9.41, -1.77],
        }
    )
    base_cities["Base Var CM/Order (₹)"] = base_cities["Base Net CM/Order (₹)"] + (
        base_cities["Base Fixed Cost (₹)"] / base_cities["Night Orders"]
    )
    sim = base_cities.copy()
    sim["Sim Orders"] = (sim["Night Orders"] * (1 + vol_lift / 100.0)).round(0).astype(int)
    sim["Sim Fixed Cost (₹)"] = sim["Base Fixed Cost (₹)"] * (1 + cost_mult / 100.0)
    sim["Sim Var CM/Order (₹)"] = sim["Base Var CM/Order (₹)"] + extra_cm
    sim["Sim Net CM (₹)"] = sim["Sim Orders"] * sim["Sim Var CM/Order (₹)"] - sim["Sim Fixed Cost (₹)"]
    sim["Sim Net CM/Order (₹)"] = sim["Sim Net CM (₹)"] / sim["Sim Orders"]
    sim["Status"] = np.where(sim["Sim Net CM/Order (₹)"] >= 0, "✅ Profitable", "🔴 Loss")

    total_sim_cm = float(sim["Sim Net CM (₹)"].sum())
    st.metric(
        "Simulated Total Night Net CM",
        f"₹{total_sim_cm:,.0f}",
        delta=f"{'Profit' if total_sim_cm >= 0 else 'Loss'} across 4 cities",
        delta_color="normal" if total_sim_cm >= 0 else "inverse",
    )

    if HAS_PLOTLY:
        fig_sim = px.bar(
            sim,
            x="City",
            y="Sim Net CM/Order (₹)",
            color="Status",
            color_discrete_map={"✅ Profitable": "#10b981", "🔴 Loss": "#ef4444"},
            text_auto=".2f",
            template="plotly_dark",
        )
        fig_sim.add_hline(y=0, line_dash="dash", line_color="#e2e8f0")
        fig_sim.update_layout(margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_sim, use_container_width=True)

    st.dataframe(
        sim[["City", "Sim Orders", "Sim Fixed Cost (₹)", "Sim Net CM (₹)", "Sim Net CM/Order (₹)", "Status"]].round(2),
        use_container_width=True,
        hide_index=True,
    )

with tab4:
    st.subheader("🧪 Free-Delivery Experiment Readout (M4)")
    e1, e2, e3, e4 = st.columns(4)
    e1.markdown(kpi_html("Overall Lift", "+14.85%", "0.7467 vs 0.6501 orders/user", "warn"), unsafe_allow_html=True)
    e2.markdown(kpi_html("Week 1 → Week 8", "+36.5% → -0.1%", "Novelty decay confirmed", "neg"), unsafe_allow_html=True)
    e3.markdown(kpi_html("Var CM / User", "-30.96%", "-₹12.48 per assigned user", "neg"), unsafe_allow_html=True)
    e4.markdown(kpi_html("Daytime Halo", "+0.002", "3.439 vs 3.437 day orders", "neutral"), unsafe_allow_html=True)

    st.write("")
    if lift_df is not None and {"week_start", "lift_pct"}.issubset(lift_df.columns):
        lift_clean = lift_df.copy()
        lift_clean["lift_pct"] = pd.to_numeric(lift_clean["lift_pct"], errors="coerce")
        if HAS_PLOTLY:
            fig_lift = px.area(
                lift_clean,
                x="week_start",
                y="lift_pct",
                markers=True,
                labels={"week_start": "Week Start (IST)", "lift_pct": "Order Lift %"},
                template="plotly_dark",
            )
            fig_lift.update_traces(line_color="#f59e0b", fillcolor="rgba(245, 158, 11, 0.2)")
            fig_lift.add_hline(y=0, line_dash="dash", line_color="#ef4444")
            fig_lift.update_layout(margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_lift, use_container_width=True)
        else:
            st.line_chart(lift_clean.set_index("week_start")["lift_pct"])
        st.dataframe(lift_clean, use_container_width=True, hide_index=True)

    if itt_df is not None:
        st.subheader("ITT Summary Table")
        st.dataframe(itt_df, use_container_width=True, hide_index=True)

with tab5:
    st.subheader("🧾 Data Quality & Q9 (-R Refund Audit)")
    a1, a2, a3, a4 = st.columns(4)
    a1.markdown(kpi_html("Raw Rows", "340,249", "16-week orders.csv", "neutral"), unsafe_allow_html=True)
    a2.markdown(kpi_html("UTC Rows Fixed", "102,224", "Converted to IST (+05:30)", "warn"), unsafe_allow_html=True)
    a3.markdown(kpi_html("Duplicates Removed", "3,579", "Non-refund order_id", "neutral"), unsafe_allow_html=True)
    a4.markdown(kpi_html("Q9 Refund Rate", "1.98%", "5,677 matched (-R strip)", "pos"), unsafe_allow_html=True)

    st.write("")
    st.markdown(
        """
        **Why Q9 Initially Showed `0.0%` (AI Judgment Catch):**
        - Early SQL joined `REFUNDED` rows directly on `order_id` against `DELIVERED` orders.
        - Inspecting raw rows revealed refund IDs carry a **`-R` suffix** (e.g., `O0306630-R`).
        - After stripping `-R` via `REGEXP_REPLACE(order_id, '-R$', '')`, **5,677 orders** matched (**4,320 Day**, **1,357 Night**), giving an overall post-launch refund rate of **1.98% of GMV** (`₹19,21,877.97` / `₹9,70,03,805.44`).
        """
    )