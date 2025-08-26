# pricing_dashboard.py
# Streamlit dashboard for Pricing Analytics, Competitor Tracking, and Price Sensitivity
# Runs without errors even if optional PDF deps are missing (PDF export auto-disables)

import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# -----------------------------
# OPTIONAL PDF EXPORT (safe import)
# -----------------------------
PDF_AVAILABLE = True
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import inch
except Exception:
    PDF_AVAILABLE = False

# -----------------------------
# PAGE CONFIG + THEME
# -----------------------------
st.set_page_config(page_title="Pricing Optimization Dashboard", layout="wide")
st.markdown(
    """
    <style>
    .big-metric {font-size: 28px; font-weight: 700; color: #0F766E;}
    .section-title {font-size: 22px; font-weight: 700; color: #1D4ED8; margin-top: 0.5rem;}
    .sub-note {color:#6B7280; font-size: 13px;}
    .card {
        background: #F8FAFC;
        border: 1px solid #E5E7EB;
        border-radius: 16px;
        padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown("<h1 style='text-align:center;color:#111827;'>💰 Pricing Optimization & Competitor Analytics</h1>", unsafe_allow_html=True)
st.caption("Compact UI • Colorful visuals • Exports • Sensitivity & Elasticity • Competitor gap alerts")

# -----------------------------
# HELPERS
# -----------------------------
@st.cache_data(show_spinner=False)
def load_df_from_path_or_upload(default_path: str, sheet: str | None = "Sheet1"):
    uploaded = st.sidebar.file_uploader("Upload your dataset (CSV/XLSX)", type=["csv", "xlsx", "xls"])
    if uploaded is not None:
        try:
            if uploaded.name.lower().endswith(".csv"):
                df = pd.read_csv(uploaded)
            else:
                df = pd.read_excel(uploaded)
            return df
        except Exception as e:
            st.sidebar.error(f"Failed to read uploaded file: {e}")
            return None
    # Fallback to default path on disk (if exists)
    try:
        df = pd.read_excel(default_path, sheet_name=sheet)
        return df
    except Exception:
        try:
            df = pd.read_excel(default_path)
            return df
        except Exception:
            return None

def to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    # Use openpyxl to avoid requiring xlsxwriter
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            # ensure sheet name <= 31 chars
            safe = str(name)[:31]
            frame.to_excel(writer, index=False, sheet_name=safe)
    buf.seek(0)
    return buf.read()

def to_pdf_bytes(kpis: dict, tables: dict[str, pd.DataFrame], title="Pricing Analytics Report") -> bytes | None:
    if not PDF_AVAILABLE:
        return None
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=32, leftMargin=32, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    story = []
    story.append(Paragraph(title, styles["Title"]))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Key Metrics", styles["Heading2"]))
    for k, v in kpis.items():
        story.append(Paragraph(f"<b>{k}</b>: {v}", styles["Normal"]))
    story.append(Spacer(1, 0.18*inch))
    for name, df in tables.items():
        story.append(Paragraph(name, styles["Heading3"]))
        small = df.copy()
        # limit rows/cols for PDF readability
        if len(small) > 30:
            small = small.head(30)
        if small.shape[1] > 10:
            small = small.iloc[:, :10]
        data = [list(small.columns)] + small.astype(str).values.tolist()
        tbl = Table(data, hAlign="LEFT")
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#E5E7EB")),
            ("GRID", (0,0), (-1,-1), 0.25, colors.grey),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("BOTTOMPADDING", (0,0), (-1,0), 6),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 0.15*inch))
    doc.build(story)
    buffer.seek(0)
    return buffer.read()

def estimate_elasticity(price: pd.Series, qty: pd.Series) -> float | None:
    s = pd.DataFrame({"p": pd.to_numeric(price, errors="coerce"),
                      "q": pd.to_numeric(qty, errors="coerce")}).dropna()
    s = s[(s["p"] > 0) & (s["q"] > 0)]
    if len(s) < 10:
        return None
    lp = np.log(s["p"].values)
    lq = np.log(s["q"].values)
    # slope of ln(Q) on ln(P)
    b, _ = np.polyfit(lp, lq, 1)
    return float(b)

# -----------------------------
# LOAD DATA
# -----------------------------
st.sidebar.header("1) Data")
df = load_df_from_path_or_upload(default_path="Cleaned_28000_Rows.xlsx", sheet="Sheet1")

if df is None:
    st.info("Please upload your dataset or place **Cleaned_28000_Rows.xlsx** next to this script.")
    st.stop()

# Column mapping (auto-map for your dataset; change here if needed)
# Expected columns: Category, Brand, Product_Name, Original_Price, Competitor_Price,
# Historical_Sales, Sales_After_M1..M4
def pick(colnames, *candidates):
    lower = {c.lower(): c for c in colnames}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None

cols = list(df.columns)
COL_CATEGORY = pick(cols, "Category")
COL_BRAND = pick(cols, "Brand")
COL_PRODUCT = pick(cols, "Product_Name", "Product", "SKU", "Item")
COL_PRICE = pick(cols, "Original_Price", "Price", "Unit_Price")
COL_COMP = pick(cols, "Competitor_Price", "CompetitorPrice")
COL_QTY = pick(cols, "Sales_After_M4", "Historical_Sales", "Units", "Quantity")

# Validate minimal columns
needed = [COL_CATEGORY, COL_BRAND, COL_PRODUCT, COL_PRICE, COL_QTY]
if any(c is None for c in needed):
    st.error("Missing required columns. Make sure your file has at least: "
             "`Category`, `Brand`, `Product_Name`, `Original_Price`, and a sales column like `Sales_After_M4`.")
    st.stop()

# Normalize working columns
data = df.copy()
data["__category"] = data[COL_CATEGORY].astype(str)
data["__brand"] = data[COL_BRAND].astype(str)
data["__product"] = data[COL_PRODUCT].astype(str)
data["__price"] = pd.to_numeric(data[COL_PRICE], errors="coerce")
data["__units"] = pd.to_numeric(data[COL_QTY], errors="coerce")
if COL_COMP:
    data["__comp"] = pd.to_numeric(data[COL_COMP], errors="coerce")
else:
    data["__comp"] = np.nan
data["__revenue"] = data["__price"] * data["__units"]

# -----------------------------
# FILTERS (compact UI)
# -----------------------------
st.sidebar.header("2) Filters")
cat_opts = sorted(data["__category"].dropna().unique().tolist())
brand_opts = sorted(data["__brand"].dropna().unique().tolist())
sel_cat = st.sidebar.multiselect("Category", cat_opts, default=cat_opts)
sel_brand = st.sidebar.multiselect("Brand", brand_opts, default=brand_opts)

filt = data[(data["__category"].isin(sel_cat)) & (data["__brand"].isin(sel_brand))].copy()
if filt.empty:
    st.warning("No rows after filtering. Adjust filters.")
    st.stop()

# -----------------------------
# MARGIN SETTINGS
# -----------------------------
st.sidebar.header("3) Margin Settings")
mode = st.sidebar.selectbox("Cost model", ["% of price", "Absolute per unit"])
if mode == "% of price":
    cost_pct = st.sidebar.slider("Cost % of price", 0, 100, 60)
    filt["__cost"] = filt["__price"] * cost_pct / 100.0
else:
    abs_cost = st.sidebar.number_input("Cost per unit", min_value=0.0, value=10.0, step=0.5)
    filt["__cost"] = abs_cost
filt["__margin_unit"] = filt["__price"] - filt["__cost"]
filt["__gross_margin"] = filt["__margin_unit"] * filt["__units"]

# -----------------------------
# KPIs (compact cards)
# -----------------------------
rev = float(np.nansum(filt["__revenue"]))
units = float(np.nansum(filt["__units"]))
avg_price = float(np.nanmean(filt["__price"]))
gm = float(np.nansum(filt["__gross_margin"]))

k1, k2, k3, k4 = st.columns(4)
with k1: st.markdown(f"<div class='card big-metric'>Revenue<br>{rev:,.2f}</div>", unsafe_allow_html=True)
with k2: st.markdown(f"<div class='card big-metric'>Units<br>{units:,.0f}</div>", unsafe_allow_html=True)
with k3: st.markdown(f"<div class='card big-metric'>Avg Price<br>{avg_price:,.2f}</div>", unsafe_allow_html=True)
with k4: st.markdown(f"<div class='card big-metric'>Gross Margin<br>{gm:,.2f}</div>", unsafe_allow_html=True)

st.markdown("<div class='section-title'>📊 Reporting & Analytics</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-note'>Detailed views on pricing effectiveness, revenue impact, and market trends.</div>", unsafe_allow_html=True)

# -----------------------------
# PRICING EFFECTIVENESS
# -----------------------------
c1, c2 = st.columns(2)
with c1:
    fig = px.scatter(
        filt, x="__price", y="__units", color="__category",
        hover_data=["__product", "__brand"],
        trendline="ols", title="Price vs Units (demand proxy)"
    )
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, use_container_width=True)

with c2:
    fig2 = px.scatter(
        filt, x="__price", y="__revenue", color="__category",
        hover_data=["__product", "__brand"],
        trendline="ols", title="Price vs Revenue"
    )
    fig2.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig2, use_container_width=True)

# TOPS
t1, t2, t3 = st.columns(3)
by_prod_rev = filt.groupby("__product", as_index=False).agg(revenue=("__revenue", "sum"))
by_cat_rev = filt.groupby("__category", as_index=False).agg(revenue=("__revenue", "sum"))
by_brand_rev = filt.groupby("__brand", as_index=False).agg(revenue=("__revenue", "sum"))

with t1:
    top_prod = by_prod_rev.sort_values("revenue", ascending=False).head(15)
    figp = px.bar(top_prod, x="__product", y="revenue", title="Top Products by Revenue")
    figp.update_layout(height=300, xaxis_tickangle=45, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(figp, use_container_width=True)
with t2:
    top_cat = by_cat_rev.sort_values("revenue", ascending=False).head(15)
    figc = px.bar(top_cat, x="__category", y="revenue", title="Top Categories by Revenue")
    figc.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(figc, use_container_width=True)
with t3:
    top_brand = by_brand_rev.sort_values("revenue", ascending=False).head(15)
    figb = px.bar(top_brand, x="__brand", y="revenue", title="Top Brands by Revenue")
    figb.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(figb, use_container_width=True)

# -----------------------------
# COMPETITOR PRICE TRACKING & ALERTS
# -----------------------------
st.markdown("<div class='section-title'>⚖️ Competitor Price Tracking</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-note'>Upload competitor file to override in-file competitor column (optional).</div>", unsafe_allow_html=True)

comp_upload = st.file_uploader("Upload competitor CSV/XLSX (columns: product, competitor_price)", type=["csv", "xlsx", "xls"])
comp_df = None
if comp_upload is not None:
    try:
        comp_df = pd.read_csv(comp_upload) if comp_upload.name.lower().endswith(".csv") else pd.read_excel(comp_upload)
        # normalize
        low_cols = {c.lower(): c for c in comp_df.columns}
        pcol = low_cols.get("product") or next((c for c in comp_df.columns if "product" in c.lower()), None)
        prcol = low_cols.get("competitor_price") or next((c for c in comp_df.columns if "price" in c.lower()), None)
        if pcol and prcol:
            comp_df = comp_df.rename(columns={pcol: "__product", prcol: "__comp"})
        else:
            comp_df = None
            st.warning("Competitor file missing required columns.")
    except Exception as e:
        st.error(f"Failed to read competitor file: {e}")

if comp_df is not None:
    merged = pd.merge(
        filt[["__product", "__price", "__units", "__revenue"]],
        comp_df[["__product", "__comp"]],
        on="__product", how="inner"
    )
else:
    merged = filt.dropna(subset=["__comp"])[["__product", "__price", "__comp", "__units", "__revenue"]]

colA, colB = st.columns([2, 1])
with colA:
    if not merged.empty:
        merged["gap_pct"] = (merged["__price"] - merged["__comp"]) / merged["__comp"] * 100
        figgap = px.bar(
            merged.sort_values("gap_pct", ascending=False).head(30),
            x="__product", y="gap_pct", title="Price Gap vs Competitor (%)"
        )
        figgap.update_layout(height=320, xaxis_tickangle=45, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(figgap, use_container_width=True)
    else:
        st.info("No competitor price data available.")

with colB:
    threshold = st.slider("Alert threshold (%)", 1, 100, 15)
    if not merged.empty:
        alerts = merged.loc[merged["gap_pct"].abs() >= threshold, ["__product", "__price", "__comp", "gap_pct"]]
        st.markdown(f"**Alerts ≥ {threshold}%:** {len(alerts)}")
        st.dataframe(alerts.sort_values("gap_pct", ascending=False), use_container_width=True, height=280)

# -----------------------------
# PRICE SENSITIVITY & SCENARIO SIMULATION
# -----------------------------
st.markdown("<div class='section-title'>📉 Price Sensitivity & Scenario Simulation</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-note'>Elasticity from historical price–quantity; simulate revenue & margin under new prices.</div>", unsafe_allow_html=True)

elasticity = estimate_elasticity(filt["__price"], filt["__units"])
colE, colF, colG = st.columns([1.2, 1, 1])

with colE:
    if elasticity is None:
        st.info("Not enough signal to estimate elasticity (need ≥10 rows with positive price & units).")
    else:
        st.success(f"Estimated price elasticity (overall): **{elasticity:.3f}** (more negative ⇒ more sensitive)")

with colF:
    sim_change = st.slider("Simulated price change (%)", -50, 50, 0)
with colG:
    apply_margin = st.checkbox("Recompute margin with same cost model", value=True)

if elasticity is not None:
    # Baseline
    p0 = np.nanmean(filt["__price"])
    q0 = np.nansum(filt["__units"])
    rev0 = np.nansum(filt["__revenue"])
    gm0 = np.nansum(filt["__gross_margin"])

    # Scenario
    p1 = p0 * (1 + sim_change / 100)
    # q1 = q0 * (p1/p0) ** elasticity  (constant elasticity)
    q1 = q0 * (p1 / p0) ** elasticity if p0 and q0 else np.nan
    rev1 = p1 * q1 if not np.isnan(q1) else np.nan
    if apply_margin:
        # aggregate margin assumes same cost model ratio/unit
        if mode == "% of price":
            cost_pct = cost_pct if 'cost_pct' in locals() else 60
            cost1 = p1 * cost_pct / 100.0
        else:
            cost1 = abs_cost if 'abs_cost' in locals() else 10.0
        mu1 = p1 - cost1
        gm1 = mu1 * q1
    else:
        gm1 = np.nan

    st.markdown(
        f"""
        <div class='card'>
        <b>Scenario Results (change = {sim_change:+d}%):</b><br>
        • Baseline Revenue: {rev0:,.2f} → Scenario Revenue: {rev1:,.2f}<br>
        • Baseline Units: {q0:,.0f} → Scenario Units: {q1:,.0f}<br>
        • Baseline Gross Margin: {gm0:,.2f} → Scenario Gross Margin: {gm1:,.2f}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Simple scenario waterfall
    wf = pd.DataFrame({
        "component": ["Baseline Rev", "Price Effect", "Quantity Effect", "Scenario Rev"],
        "measure":   ["absolute", "relative", "relative", "total"],
        "value":     [rev0, (p1 - p0) * q0, p0 * (q1 - q0), rev1]
    })
    figw = go.Figure(go.Waterfall(
        x=wf["component"], measure=wf["measure"], y=wf["value"], connector={"line":{"width":1}}
    ))
    figw.update_layout(title="Revenue Scenario Decomposition", height=320, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(figw, use_container_width=True)

# -----------------------------
# EXPORTS
# -----------------------------
st.markdown("<div class='section-title'>📦 Export Reports</div>", unsafe_allow_html=True)
base = st.text_input("Base file name", value=f"pricing_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}")

export_tables = {
    "Filtered_Data": filt.drop(columns=[c for c in filt.columns if c.startswith("__") and c not in ["__category","__brand","__product","__price","__units","__revenue","__gross_margin","__margin_unit","__cost","__comp"]], errors="ignore"),
    "By_Product_Revenue": by_prod_rev.sort_values("revenue", ascending=False),
    "By_Category_Revenue": by_cat_rev.sort_values("revenue", ascending=False),
    "By_Brand_Revenue": by_brand_rev.sort_values("revenue", ascending=False),
}
excel_bytes = to_excel_bytes(export_tables)
st.download_button("⬇️ Download Excel", data=excel_bytes,
                   file_name=f"{base}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

kpis = {
    "Revenue": f"{rev:,.2f}",
    "Units": f"{units:,.0f}",
    "Avg Price": f"{avg_price:,.2f}",
    "Gross Margin": f"{gm:,.2f}",
    "Elasticity": f"{elasticity:.3f}" if elasticity is not None else "N/A",
}
pdf_bytes = to_pdf_bytes(kpis, {"Top Categories (Revenue)": by_cat_rev.sort_values("revenue", ascending=False).head(20)})
if PDF_AVAILABLE and pdf_bytes is not None:
    st.download_button("📄 Download PDF (summary)", data=pdf_bytes, file_name=f"{base}.pdf", mime="application/pdf")
else:
    st.info("PDF export requires the optional package **reportlab**. Install with: `pip install reportlab` (Excel export works now).")
