import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Optional exports
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch

st.set_page_config(page_title="Pricing Analytics (Dataset-Tailored)", layout="wide")
st.title(" Pricing Effectiveness, Revenue Impact & Competitor Tracking")
st.caption("Tailored to your dataset columns. Upload another file if you want to replace it.")

@st.cache_data(show_spinner=False)
def load_default():
    try:
        df = pd.read_excel('/mnt/data/Cleaned_28000_Rows.xlsx')
        return df
    except Exception:
        return None

@st.cache_data(show_spinner=False)
def load_file(file):
    if file is None:
        return None
    name = getattr(file, "name", "").lower()
    if name.endswith(".csv"):
        return pd.read_csv(file)
    return pd.read_excel(file)

def to_excel_bytes(df_dict):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, df in df_dict.items():
            df.to_excel(writer, index=False, sheet_name=str(name)[:31])
    output.seek(0)
    return output

def to_pdf_bytes(kpis, tables=None, title="Pricing Analytics Report"):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = []
    story.append(Paragraph(title, styles["Title"]))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("<b>Key Metrics</b>", styles["Heading2"]))
    for k, v in kpis.items():
        story.append(Paragraph(f"{k}: {v}", styles["Normal"]))
    story.append(Spacer(1, 0.2*inch))
    if tables:
        for name, df in tables.items():
            story.append(Paragraph(f"<b>{name}</b>", styles["Heading3"]))
            tbl_data = [list(df.columns)] + df.astype(str).values.tolist()
            tbl = Table(tbl_data, hAlign="LEFT")
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
                ("GRID", (0,0), (-1,-1), 0.25, colors.grey),
                ("FONTSIZE", (0,0), (-1,-1), 8),
            ]))
            story.append(tbl)
            story.append(Spacer(1, 0.2*inch))
    doc.build(story)
    buffer.seek(0)
    return buffer

# --------------------
# Load data
# --------------------
with st.sidebar:
    st.header("1) Data")
    uploaded = st.file_uploader("Upload CSV/XLSX (optional)", type=["csv","xlsx","xls"])
    df = load_file(uploaded) if uploaded else load_default()
    if df is None:
        st.stop()

# Map columns based on your dataset
# Detected columns from your file:
# ['Product_ID','Category','Brand','Season','Product_Name','Original_Price','Competitor_Price',
#  'Seasonality_Factor','Markdown_1','Markdown_2','Markdown_3','Markdown_4',
#  'Historical_Sales','Sales_After_M1','Sales_After_M2','Sales_After_M3','Sales_After_M4',
#  'Stock_Level','Promotion_Type','Customer Ratings','Return Rate','Optimal Discount']

df_cols = [str(c) for c in df.columns]
def pick(name, candidates):
    for c in candidates:
        for col in df_cols:
            if col.lower() == c.lower():
                return col
    return None

product_col  = pick("product",  ["Product_Name","Product","SKU","Item"])
category_col = pick("category", ["Category"])
price_col    = pick("price",    ["Original_Price","Price","Unit_Price"])
units_col    = pick("units",    ["Sales_After_M4","Historical_Sales","Units","Quantity"])
comp_col     = pick("competitor",["Competitor_Price","CompetitorPrice"])
rating_col   = pick("rating",   ["Customer Ratings","Customer_Ratings","Rating"])
return_col   = pick("return",   ["Return Rate","Return_Rate"])

# Normalize working columns
data = df.copy()
if product_col is None:
    data["__product"] = "ALL"
else:
    data["__product"] = data[product_col].astype(str)

if category_col is None:
    data["__category"] = "ALL"
else:
    data["__category"] = data[category_col].astype(str)

data["__price"] = pd.to_numeric(data[price_col], errors="coerce") if price_col else np.nan
data["__units"] = pd.to_numeric(data[units_col], errors="coerce") if units_col else np.nan
data["__revenue"] = data["__price"] * data["__units"]

if comp_col:
    data["__comp_price"] = pd.to_numeric(data[comp_col], errors="coerce")
else:
    data["__comp_price"] = np.nan

# Margin estimate: allow user to choose cost model
with st.sidebar:
    st.header("2) Margin Settings")
    cost_mode = st.selectbox("Cost mode", ["% of price","Absolute per unit"])
    if cost_mode == "% of price":
        cost_pct = st.slider("Cost % of price", 0, 100, 60)
        data["__cost"] = data["__price"] * cost_pct/100.0
    else:
        abs_cost = st.number_input("Cost per unit", min_value=0.0, value=10.0, step=0.5)
        data["__cost"] = abs_cost
    data["__margin_per_unit"] = data["__price"] - data["__cost"]
    data["__gross_margin"] = data["__margin_per_unit"] * data["__units"]

with st.sidebar:
    st.header("3) Alerts")
    alert_threshold = st.slider("Alert threshold (%)", 1, 100, 15)

# KPIs
k_revenue = data["__revenue"].sum(skipna=True)
k_units   = data["__units"].sum(skipna=True)
avg_price = data["__price"].mean(skipna=True)
k_margin  = data["__gross_margin"].sum(skipna=True)

c1,c2,c3,c4 = st.columns(4)
c1.metric("Total Revenue", f"{k_revenue:,.2f}")
c2.metric("Units Sold", f"{k_units:,.0f}")
c3.metric("Avg. Price", f"{avg_price:,.2f}" if not np.isnan(avg_price) else "—")
c4.metric("Gross Margin", f"{k_margin:,.2f}")

st.divider()

# Pricing effectiveness: price vs units, price vs revenue
st.subheader("Pricing Effectiveness")
colA, colB = st.columns(2)
with colA:
    fig = px.scatter(data, x="__price", y="__units", hover_data=[product_col, category_col] if product_col and category_col else None,
                     trendline="ols", title="Price vs Units (Demand curve proxy)")
    st.plotly_chart(fig, use_container_width=True)
with colB:
    fig2 = px.scatter(data, x="__price", y="__revenue", hover_data=[product_col, category_col] if product_col and category_col else None,
                      trendline="ols", title="Price vs Revenue")
    st.plotly_chart(fig2, use_container_width=True)

# Simple elasticity estimate (log-log)
d = data.dropna(subset=["__price","__units"]).copy()
d = d[(d["__price"]>0) & (d["__units"]>0)]
if len(d) >= 10:
    d["ln_p"] = np.log(d["__price"])
    d["ln_q"] = np.log(d["__units"])
    # Overall elasticity
    b = np.polyfit(d["ln_p"], d["ln_q"], 1)[0]
    st.caption(f"Estimated price elasticity (overall): **{b:.3f}** (more negative ⇒ more sensitive)")
    # By category/product
    tabs = st.tabs(["By Category","By Product"])
    with tabs[0]:
        if "__category" in data.columns:
            elast = []
            for g, dd in d.groupby("__category"):
                if len(dd)>=10:
                    elast.append((g, np.polyfit(dd["ln_p"], dd["ln_q"], 1)[0]))
            if elast:
                df_el = pd.DataFrame(elast, columns=["Category","Price_Elasticity"]).sort_values("Price_Elasticity")
                st.dataframe(df_el)
                st.plotly_chart(px.bar(df_el, x="Category", y="Price_Elasticity", title="Elasticity by Category"), use_container_width=True)
    with tabs[1]:
        if "__product" in data.columns:
            elast_p = []
            for g, dd in d.groupby("__product"):
                if len(dd)>=10:
                    elast_p.append((g, np.polyfit(dd["ln_p"], dd["ln_q"], 1)[0]))
            if elast_p:
                df_ep = pd.DataFrame(elast_p, columns=["Product","Price_Elasticity"]).sort_values("Price_Elasticity")
                st.dataframe(df_ep.head(50))
else:
    st.info("Not enough data for elasticity (need > 10 rows with positive price & units).")

st.divider()

# Revenue Impact: price, volume, mix (approximate since no dates)
st.subheader("Revenue Impact (Price vs Volume vs Mix)")
grp = data.groupby(["__product","__category"], dropna=False, as_index=False).agg(
    price=("__price","mean"),
    units=("__units","sum"),
    revenue=("__revenue","sum")
)
st.dataframe(grp.sort_values("revenue", ascending=False).head(50))

# Mix approximation: category share
by_cat = data.groupby("__category", as_index=False).agg(revenue=("**revenue**".replace("*","_"),"sum"))
by_cat["share_%"] = by_cat["revenue"] / by_cat["revenue"].sum() * 100
st.plotly_chart(px.pie(by_cat, names="__category", values="revenue", title="Revenue Share by Category"), use_container_width=True)

st.divider()

# Market Trends (top movers by revenue/units/margin)
st.subheader("Market Trends")
top_revenue = data.groupby("__product", as_index=False).agg(revenue=("__revenue","sum")).sort_values("revenue", ascending=False).head(20)
top_units   = data.groupby("__product", as_index=False).agg(units=("__units","sum")).sort_values("units", ascending=False).head(20)
top_margin  = data.groupby("__product", as_index=False).agg(gross_margin=("__gross_margin","sum")).sort_values("gross_margin", ascending=False).head(20)

t1, t2, t3 = st.tabs(["Top by Revenue","Top by Units","Top by Margin"])
with t1:
    st.dataframe(top_revenue)
    st.plotly_chart(px.bar(top_revenue, x="__product", y="revenue", title="Top Products by Revenue"), use_container_width=True)
with t2:
    st.dataframe(top_units)
    st.plotly_chart(px.bar(top_units, x="__product", y="units", title="Top Products by Units"), use_container_width=True)
with t3:
    st.dataframe(top_margin)
    st.plotly_chart(px.bar(top_margin, x="__product", y="gross_margin", title="Top Products by Margin"), use_container_width=True)

st.divider()

# Competitor Price Tracking & Alerts (uses Competitor_Price in your dataset; also allows external file)
st.subheader("Competitor Price Tracking & Alerts")

with st.expander("Use an external competitor file (optional)"):
    comp_file = st.file_uploader("Upload competitor CSV/XLSX with columns: product, competitor_price", type=["csv","xlsx","xls"], key="comp")
    comp_df = None
    if comp_file is not None:
        try:
            comp_df = pd.read_csv(comp_file) if comp_file.name.lower().endswith(".csv") else pd.read_excel(comp_file)
            # normalize
            cc = [c.lower() for c in comp_df.columns]
            prod = next((c for c in comp_df.columns if "product" in c.lower()), None)
            price = next((c for c in comp_df.columns if "price" in c.lower()), None)
            if prod and price:
                comp_df = comp_df.rename(columns={prod:"__product", price:"__comp_price"})
        except Exception as e:
            st.error(f"Failed to read competitor file: {e}")

# Merge competitor price (priority to uploaded file)
if 'comp_df' in locals() and comp_df is not None:
    merged = pd.merge(
        data[["__product","__price","__units","__revenue"]],
        comp_df[["__product","__comp_price"]],
        on="__product", how="inner"
    )
else:
    merged = data.dropna(subset=["__comp_price"])[["__product","__price","__comp_price","__units","__revenue"]]

if not merged.empty:
    merged = merged.dropna(subset=["__price","__comp_price"])
    merged["gap_pct"] = (merged["__price"] - merged["__comp_price"]) / merged["__comp_price"] * 100
    st.dataframe(merged.sort_values("gap_pct", ascending=False).head(100))
    st.plotly_chart(px.bar(merged.sort_values("gap_pct", ascending=False).head(30),
                           x="__product", y="gap_pct", title="Price Gap vs Competitor (%)"), use_container_width=True)

    # Alerts
    alerts = merged.loc[merged["gap_pct"].abs() >= alert_threshold, ["__product","__price","__comp_price","gap_pct"]]
    if not alerts.empty:
        st.success(f"{len(alerts)} competitor gap alerts (>|= {alert_threshold}%):")
        st.dataframe(alerts.sort_values("gap_pct", ascending=False))
    else:
        st.info("No competitor alerts at the current threshold.")
else:
    st.info("No competitor price data found. Add a Competitor_Price column or upload a competitor file.")

st.divider()

# Exports
st.subheader("Export Reports")
export_name = st.text_input("Base filename", value=f"pricing_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}")

export_tables = {
    "Data": data,
    "Top_Revenue": top_revenue,
    "Top_Units": top_units,
    "Top_Margin": top_margin,
}
excel_bytes = to_excel_bytes(export_tables)
st.download_button(" Download Excel", data=excel_bytes, file_name=f"{export_name}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

kpis = {
    "Total Revenue": f"{k_revenue:,.2f}",
    "Units Sold": f"{k_units:,.0f}",
    "Average Price": f"{avg_price:,.2f}" if not np.isnan(avg_price) else "—",
    "Gross Margin": f"{k_margin:,.2f}",
}
pdf_bytes = to_pdf_bytes(kpis=kpis, tables={
    "Top by Revenue": top_revenue,
    "Top by Units": top_units,
    "Top by Margin": top_margin,
})
st.download_button(" Download PDF (summary)", data=pdf_bytes, file_name=f"{export_name}.pdf", mime="application/pdf")

st.caption("Tip: run with `python -m streamlit run pricing_dashboard_dataset.py` if the `streamlit` command is not on PATH.")
