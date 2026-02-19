"""
app.py – GIPL Ticket Analytics Dashboard  V2
Streamlit application — upload your CSV to explore ticket data.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from utils import (process_data, get_kpis, get_not_closed_distribution,
                   get_overdue_distribution, get_store_table, get_brand_table,
                   STATUS_LABEL)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="GIPL | Ticket Analytics Dashboard",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.main { background: #f0f2f6; }

/* ── KPI card ── */
.kpi-card {
    background: white;
    border-radius: 12px;
    padding: 18px 20px 14px;
    box-shadow: 0 2px 8px rgba(0,0,0,.08);
    border-left: 5px solid #4f8ef7;
    margin-bottom: 8px;
}
.kpi-label {
    font-size: 12px; font-weight: 600;
    color: #888; letter-spacing: .05em; text-transform: uppercase;
}
.kpi-value { font-size: 30px; font-weight: 700; color: #1a1a2e; line-height:1.1; }
.kpi-sub   { font-size: 11px; color: #aaa; margin-top:2px; }

/* ── Section title ── */
.section-title {
    font-size: 17px; font-weight: 700; color: #1a1a2e;
    margin: 24px 0 8px; display: flex; align-items: center; gap: 6px;
}

/* ── Info tooltip badge ── */
.info-badge {
    background: #e8f0fe; color: #4f8ef7;
    border-radius: 50%; width: 16px; height: 16px;
    font-size: 10px; font-weight: 700;
    display: inline-flex; align-items: center; justify-content: center;
    cursor: default; margin-left: 4px; vertical-align: middle;
}

/* ── Overdue table badge ── */
.badge-open       { background:#fff3cd; color:#856404; padding:2px 8px; border-radius:20px; font-size:11px; }
.badge-closed     { background:#d1e7dd; color:#0f5132; padding:2px 8px; border-radius:20px; font-size:11px; }
.badge-inprogress { background:#cfe2ff; color:#084298; padding:2px 8px; border-radius:20px; font-size:11px; }
.badge-onhold     { background:#f8d7da; color:#842029; padding:2px 8px; border-radius:20px; font-size:11px; }
.badge-completed  { background:#d2f4ea; color:#0a6640; padding:2px 8px; border-radius:20px; font-size:11px; }
.badge-rejected   { background:#e2e3e5; color:#383d41; padding:2px 8px; border-radius:20px; font-size:11px; }

/* divider */
.section-divider { border:none; border-top:1px solid #e4e6ea; margin:20px 0; }
</style>
""", unsafe_allow_html=True)

# ── Helper: info tooltip ───────────────────────────────────────────────────────
def info(tooltip: str) -> str:
    return f'<span class="info-badge" title="{tooltip}">i</span>'


# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="background:linear-gradient(90deg,#1a1a2e 0%,#16213e 100%);
            border-radius:14px; padding:22px 30px; margin-bottom:24px; display:flex;
            align-items:center; justify-content:space-between;">
  <div>
    <div style="font-size:11px;color:#8b9bb4;letter-spacing:.1em;text-transform:uppercase;font-weight:600">
      Client Dashboard
    </div>
    <div style="font-size:26px;font-weight:700;color:white;margin-top:2px;">
      GIPL — Ticket Analytics Dashboard
    </div>
  </div>
  <div style="font-size:22px;">🎫</div>
</div>
""", unsafe_allow_html=True)

# ── File Upload ────────────────────────────────────────────────────────────────
uploaded = st.sidebar.file_uploader("📂 Upload Ticket CSV", type=["csv"])

if uploaded is None:
    st.info("👆 Upload your ticket CSV using the sidebar to load the dashboard.")
    st.stop()

# ── Load & process ─────────────────────────────────────────────────────────────
@st.cache_data(show_spinner="Processing data…")
def load(file_bytes):
    df = pd.read_csv(file_bytes)
    return process_data(df)

df_all = load(uploaded)

# ── Sidebar Filters ────────────────────────────────────────────────────────────
st.sidebar.header("Filters")

# Brand
all_brands = sorted(df_all["Brands"].dropna().unique())
sel_brands = st.sidebar.multiselect("Brand", all_brands, default=all_brands)

# Store (dynamic based on brand)
store_pool = sorted(df_all[df_all["Brands"].isin(sel_brands)]["Store"].dropna().unique())
sel_stores = st.sidebar.multiselect("Store", store_pool, default=store_pool)

# Region
if "Region" in df_all.columns:
    all_regions = sorted(df_all["Region"].dropna().unique())
    sel_regions = st.sidebar.multiselect("Region", all_regions, default=all_regions)
else:
    sel_regions = None

# Priority
if "Priority" in df_all.columns:
    all_prio = sorted(df_all["Priority"].dropna().unique())
    sel_prio = st.sidebar.multiselect("Priority", all_prio, default=all_prio)
else:
    sel_prio = None

# Date range
min_dt = df_all["Created At"].dropna().min().date()
max_dt = df_all["Created At"].dropna().max().date()
date_range = st.sidebar.date_input("Created At Range", [min_dt, max_dt])

# Apply filters
mask = (
    df_all["Brands"].isin(sel_brands) &
    df_all["Store"].isin(sel_stores) &
    (df_all["Created At"].dt.date >= date_range[0]) &
    (df_all["Created At"].dt.date <= date_range[1])
)
if sel_regions:
    mask = mask & df_all["Region"].isin(sel_regions)
if sel_prio:
    mask = mask & df_all["Priority"].isin(sel_prio)

df = df_all[mask].copy()

# ── KPI Row ────────────────────────────────────────────────────────────────────
kpis = get_kpis(df)

st.markdown('<div class="section-title">📊 Key Performance Indicators</div>', unsafe_allow_html=True)

kpi_defs = [
    ("Total Tickets",       kpis["Total Tickets"],       "#4f8ef7", "All tickets in the selected date/filter range."),
    ("Not Closed",          kpis["Not Closed"],          "#fd7e14", "Tickets whose status is NOT Closed (Open + In Progress + On Hold + Completed)."),
    ("Closed",              kpis["Closed"],              "#28a745", "Tickets with status = Closed."),
    ("Rejected",            kpis["Rejected"],            "#6c757d", "Tickets with status = Rejected. Included to ensure totals match."),
    ("Overdue",             kpis["Overdue"],             "#dc3545", "Overdue = Closure TAT > SLA (Hr) for closed tickets; or current time > Due Date for non-closed tickets."),
    ("SLA Compliance %",    f'{kpis["SLA Compliance %"]}%', "#6f42c1", "% of Closed tickets where Closure TAT ≤ SLA (Hr). Closure TAT excludes On-Hold time."),
    ("Avg Closure TAT (Hr)",kpis["Avg Closure TAT (Hr)"],"#17a2b8", "Average time (hrs) to close a ticket, excluding On-Hold duration."),
    ("Avg Response TAT (Hr)",kpis["Avg Response TAT (Hr)"],"#e83e8c", "Average time (hrs) from ticket creation to first claim/response."),
]

cols = st.columns(4)
for i, (label, value, color, tip) in enumerate(kpi_defs):
    with cols[i % 4]:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:{color}">
            <div class="kpi-label">{label}
                <span class="info-badge" title="{tip}">i</span>
            </div>
            <div class="kpi-value" style="color:{color}">{value:,}
            </div>
        </div>""".replace(":,}", ":,}") if isinstance(value, int) else f"""
        <div class="kpi-card" style="border-left-color:{color}">
            <div class="kpi-label">{label}
                <span class="info-badge" title="{tip}">i</span>
            </div>
            <div class="kpi-value" style="color:{color}">{value}</div>
        </div>""", unsafe_allow_html=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Not-Closed distribution + Overdue distribution ────────────────────────────
col_nc, col_od = st.columns(2)

with col_nc:
    nc_count = kpis["Not Closed"]
    st.markdown(
        f'<div class="section-title">🔓 Not-Closed Tickets — Status Breakdown'
        f'<span class="info-badge" title="Distribution of the {nc_count} Not-Closed tickets by current status.">i</span></div>',
        unsafe_allow_html=True
    )
    nc_dist = get_not_closed_distribution(df)
    if not nc_dist.empty:
        STATUS_COLOR = {
            "Open": "#fd7e14", "In Progress": "#4f8ef7",
            "On Hold": "#dc3545", "Completed": "#28a745",
        }
        fig_nc = px.bar(nc_dist, x="Status", y="Count",
                        color="Status",
                        color_discrete_map=STATUS_COLOR,
                        text="Count", template="plotly_white")
        fig_nc.update_traces(textposition="outside")
        fig_nc.update_layout(showlegend=False, margin=dict(l=0,r=0,t=10,b=0), height=300)
        st.plotly_chart(fig_nc, use_container_width=True)
    else:
        st.success("No Not-Closed tickets! 🎉")

with col_od:
    od_count = kpis["Overdue"]
    st.markdown(
        f'<div class="section-title">⏰ Overdue Tickets — Status Breakdown'
        f'<span class="info-badge" title="Distribution of the {od_count} Overdue tickets by current status. A ticket is Overdue when Closure TAT > SLA (Hr) (closed) or current time > Due Date (not closed).">i</span></div>',
        unsafe_allow_html=True
    )
    od_dist = get_overdue_distribution(df)
    if not od_dist.empty:
        OD_COLOR = {
            "Open":"#fd7e14","In Progress":"#4f8ef7","On Hold":"#dc3545",
            "Completed":"#28a745","Closed":"#6c757d","Rejected":"#aaa"
        }
        fig_od = px.bar(od_dist, x="Status", y="Count",
                        color="Status",
                        color_discrete_map=OD_COLOR,
                        text="Count", template="plotly_white")
        fig_od.update_traces(textposition="outside")
        fig_od.update_layout(showlegend=False, margin=dict(l=0,r=0,t=10,b=0), height=300)
        st.plotly_chart(fig_od, use_container_width=True)
    else:
        st.success("No Overdue tickets in this selection! 🎉")

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Ticket Trend + Category Distribution ──────────────────────────────────────
col_t1, col_t2 = st.columns([3, 2])

with col_t1:
    st.markdown('<div class="section-title">📈 Ticket Volume Trend (Daily)</div>', unsafe_allow_html=True)
    trend = df.groupby(df["Created At"].dt.date).size().reset_index(name="Count")
    trend.columns = ["Date", "Count"]
    fig_trend = px.area(trend, x="Date", y="Count", template="plotly_white",
                        color_discrete_sequence=["#4f8ef7"])
    fig_trend.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=300)
    st.plotly_chart(fig_trend, use_container_width=True)

with col_t2:
    st.markdown('<div class="section-title">🗂️ Ticket Status Mix</div>', unsafe_allow_html=True)
    status_dist = df["Status"].value_counts().reset_index()
    status_dist.columns = ["Status","Count"]
    status_dist["Status"] = status_dist["Status"].map(STATUS_LABEL).fillna(status_dist["Status"])
    PIE_COLORS = ["#28a745","#fd7e14","#4f8ef7","#dc3545","#6f42c1","#6c757d"]
    fig_status = px.pie(status_dist, values="Count", names="Status", hole=0.45,
                        color_discrete_sequence=PIE_COLORS, template="plotly_white")
    fig_status.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=300)
    st.plotly_chart(fig_status, use_container_width=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Brand-wise grouped bars ────────────────────────────────────────────────────
st.markdown('<div class="section-title">🏷️ Brand-Wise Ticket Overview</div>', unsafe_allow_html=True)
brand_tbl = get_brand_table(df)
if not brand_tbl.empty:
    fig_brand = px.bar(
        brand_tbl.melt(id_vars="Brand",
                       value_vars=["Open","In Progress","On Hold","Completed","Closed","Rejected","Overdue"],
                       var_name="Status", value_name="Count"),
        x="Brand", y="Count", color="Status", barmode="group",
        template="plotly_white",
        color_discrete_map={
            "Open":"#fd7e14","In Progress":"#4f8ef7","On Hold":"#f5a623",
            "Completed":"#28a745","Closed":"#6c757d","Rejected":"#aaa","Overdue":"#dc3545"
        }
    )
    fig_brand.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=350, legend_title="Status")
    st.plotly_chart(fig_brand, use_container_width=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Priority distribution + Category breakdown ─────────────────────────────────
col_p1, col_p2 = st.columns(2)

with col_p1:
    st.markdown('<div class="section-title">🚦 Tickets by Priority</div>', unsafe_allow_html=True)
    if "Priority" in df.columns:
        prio_df = df.groupby(["Priority","Status"]).size().reset_index(name="Count")
        prio_df["Status"] = prio_df["Status"].map(STATUS_LABEL).fillna(prio_df["Status"])
        PRIO_ORDER = ["Critical","High","Medium","Low","Unknown"]
        prio_df["Priority"] = pd.Categorical(prio_df["Priority"], categories=PRIO_ORDER, ordered=True)
        prio_df = prio_df.sort_values("Priority")
        fig_prio = px.bar(prio_df, x="Priority", y="Count", color="Status",
                          barmode="stack", template="plotly_white",
                          color_discrete_map={
                              "Open":"#fd7e14","In Progress":"#4f8ef7","On Hold":"#f5a623",
                              "Completed":"#28a745","Closed":"#6c757d","Rejected":"#aaa"
                          })
        fig_prio.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=320)
        st.plotly_chart(fig_prio, use_container_width=True)
    else:
        st.info("Priority column not found in data.")

with col_p2:
    st.markdown('<div class="section-title">🗃️ Top 10 Categories</div>', unsafe_allow_html=True)
    cat_df = df["Category"].value_counts().head(10).reset_index()
    cat_df.columns = ["Category","Count"]
    fig_cat = px.bar(cat_df, x="Count", y="Category", orientation="h",
                     template="plotly_white", color="Count",
                     color_continuous_scale="Blues")
    fig_cat.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=320,
                          yaxis=dict(autorange="reversed"), coloraxis_showscale=False)
    st.plotly_chart(fig_cat, use_container_width=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Region heatmap ─────────────────────────────────────────────────────────────
if "Region" in df.columns:
    st.markdown('<div class="section-title">🗺️ Region × Brand Heatmap (Ticket Volume)</div>', unsafe_allow_html=True)
    heat = df.groupby(["Region","Brands"]).size().unstack(fill_value=0)
    fig_heat = px.imshow(heat, text_auto=True, aspect="auto",
                         color_continuous_scale="Blues", template="plotly_white")
    fig_heat.update_layout(margin=dict(l=0,r=0,t=10,b=30), height=280)
    st.plotly_chart(fig_heat, use_container_width=True)
    st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── TAT Analytics ──────────────────────────────────────────────────────────────
st.markdown(
    '<div class="section-title">⏱️ TAT Analytics — By Brand'
    '<span class="info-badge" title="'
    'Response TAT = Claimed At − Created At | '
    'Completed TAT = Completed At − Created At − OnHold | '
    'Closure TAT = Closed At − Created At − OnHold">'
    'i</span></div>',
    unsafe_allow_html=True
)
tat_options = [c for c in ["Response TAT (Hr)","Completed TAT (Hr)","Closed TAT (Hr)","OnHold TAT (Hr)"]
               if c in df.columns]
if tat_options:
    sel_tat = st.selectbox("Select TAT metric to analyse", tat_options)
    tat_brand = df.groupby("Brands")[sel_tat].mean().dropna().reset_index()
    tat_brand.columns = ["Brand","Avg TAT (Hr)"]
    tat_brand["Avg TAT (Hr)"] = tat_brand["Avg TAT (Hr)"].round(1)
    fig_tat = px.bar(tat_brand, x="Brand", y="Avg TAT (Hr)", text="Avg TAT (Hr)",
                     template="plotly_white", color="Brand",
                     color_discrete_sequence=px.colors.qualitative.Safe)
    fig_tat.update_traces(textposition="outside")
    fig_tat.update_layout(showlegend=False, margin=dict(l=0,r=0,t=10,b=0), height=320)
    st.plotly_chart(fig_tat, use_container_width=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Weekly trend by status ─────────────────────────────────────────────────────
st.markdown('<div class="section-title">📅 Weekly Ticket Trend by Status</div>', unsafe_allow_html=True)
df["Week"] = df["Created At"].dt.to_period("W").astype(str)
weekly = df.groupby(["Week","Status"]).size().reset_index(name="Count")
weekly["Status"] = weekly["Status"].map(STATUS_LABEL).fillna(weekly["Status"])
fig_weekly = px.line(weekly, x="Week", y="Count", color="Status",
                     markers=True, template="plotly_white",
                     color_discrete_map={
                         "Open":"#fd7e14","In Progress":"#4f8ef7","On Hold":"#f5a623",
                         "Completed":"#28a745","Closed":"#6c757d","Rejected":"#aaa"
                     })
fig_weekly.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=320,
                         xaxis=dict(tickangle=-30))
st.plotly_chart(fig_weekly, use_container_width=True)

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Escalated tickets ─────────────────────────────────────────────────────────
if "Escalated" in df.columns:
    esc_df = df[df["Escalated"].astype(str).str.lower() == "yes"]
    n_esc = len(esc_df)
    st.markdown(
        f'<div class="section-title" style="color:#dc3545">🔴 Escalated Tickets ({n_esc})</div>',
        unsafe_allow_html=True
    )
    if n_esc > 0:
        esc_by_brand = esc_df.groupby("Brands").size().reset_index(name="Escalated Count")
        col_ea, col_eb = st.columns([1,2])
        with col_ea:
            st.dataframe(esc_by_brand, use_container_width=True, hide_index=True)
        with col_eb:
            fig_esc = px.bar(esc_by_brand, x="Brands", y="Escalated Count",
                             template="plotly_white", color_discrete_sequence=["#dc3545"],
                             text="Escalated Count")
            fig_esc.update_traces(textposition="outside")
            fig_esc.update_layout(showlegend=False, margin=dict(l=0,r=0,t=10,b=0), height=250)
            st.plotly_chart(fig_esc, use_container_width=True)
    st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Brand × Store table (sortable) ────────────────────────────────────────────
st.markdown(
    '<div class="section-title">🏪 Store-Wise Ticket Summary'
    '<span class="info-badge" title="Click any column header to sort. SLA% = % of Closed tickets where Closure TAT ≤ SLA (Hr).">i</span></div>',
    unsafe_allow_html=True
)
store_tbl = get_store_table(df)
if not store_tbl.empty:
    st.dataframe(store_tbl, use_container_width=True, hide_index=True,
                 column_config={
                     "SLA %":         st.column_config.NumberColumn(format="%.1f %%"),
                     "Avg Closure TAT (Hr)": st.column_config.NumberColumn(format="%.1f hr"),
                     "Overdue":       st.column_config.NumberColumn(help="Overdue: Closure TAT > SLA (Hr)"),
                 })

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Brand-wise table (sortable) ────────────────────────────────────────────────
st.markdown(
    '<div class="section-title">🏷️ Brand-Wise Summary Table</div>',
    unsafe_allow_html=True
)
btbl = get_brand_table(df)
if not btbl.empty:
    st.dataframe(btbl, use_container_width=True, hide_index=True,
                 column_config={
                     "SLA %": st.column_config.NumberColumn(format="%.1f %%"),
                 })

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Overdue / Urgent Ticket Table ─────────────────────────────────────────────
st.markdown(
    '<div class="section-title" style="color:#dc3545">🚨 Overdue Ticket Detail'
    '<span class="info-badge" title="'
    'A ticket is marked Overdue when: (1) Status=Closed and Closure TAT > SLA (Hr), OR '
    '(2) Status≠Closed and current time > Due Date. '
    'This table shows ALL overdue tickets in the filtered dataset regardless of store selection — '
    'it is a fixed view of overdue risk across your current filter.">i</span></div>',
    unsafe_allow_html=True
)

overdue_df = df[df["Is Overdue"] == True].copy()
if not overdue_df.empty:
    show_cols = [c for c in
        ["Ticket Id","Store","Brands","Title","Status","Priority",
         "Created At","Due Date","SLA (Hr)","Closed TAT (Hr)",
         "Closed At","Category","Sub Category 1","Escalated"]
        if c in overdue_df.columns]

    overdue_display = overdue_df[show_cols].copy()
    overdue_display["Status"] = overdue_display["Status"].map(STATUS_LABEL).fillna(overdue_display["Status"])
    if "Created At" in overdue_display.columns:
        overdue_display["Created At"] = overdue_display["Created At"].dt.strftime("%d %b %Y")
    if "Due Date" in overdue_display.columns:
        overdue_display["Due Date"] = overdue_display["Due Date"].dt.strftime("%d %b %Y")
    if "Closed At" in overdue_display.columns:
        overdue_display["Closed At"] = overdue_display["Closed At"].dt.strftime("%d %b %Y")

    st.dataframe(
        overdue_display.reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
        column_config={
            "SLA (Hr)":        st.column_config.NumberColumn(format="%.1f hr", help="Allowed time from creation to due date."),
            "Closed TAT (Hr)": st.column_config.NumberColumn(format="%.1f hr", help="Actual closure time (excl. On-Hold)."),
        }
    )
    st.caption(f"Showing {len(overdue_display)} overdue tickets matching current filters.")
else:
    st.success("No overdue tickets in the current selection! 🎉")

st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

# ── Sub-category analysis ──────────────────────────────────────────────────────
st.markdown('<div class="section-title">🔍 Sub-Category Breakdown (Top 15)</div>', unsafe_allow_html=True)
if "Sub Category 1" in df.columns:
    sub_df = df.groupby(["Category","Sub Category 1"]).size().reset_index(name="Count")
    sub_df = sub_df.sort_values("Count", ascending=False).head(15)
    fig_sub = px.bar(sub_df, x="Count", y="Sub Category 1", color="Category",
                     orientation="h", template="plotly_white",
                     color_discrete_sequence=px.colors.qualitative.Safe)
    fig_sub.update_layout(margin=dict(l=0,r=0,t=10,b=0), height=400,
                          yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig_sub, use_container_width=True)

# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="text-align:center;color:#aaa;font-size:12px;margin-top:30px;padding:16px 0;">
    GIPL Ticket Analytics Dashboard • Powered by Streamlit
</div>
""", unsafe_allow_html=True)
