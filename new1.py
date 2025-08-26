import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from io import BytesIO
from matplotlib.backends.backend_pdf import PdfPages
import datetime

# ----------------------------
# Load Data Function (SAFE)
# ----------------------------
def load_data(file, nrows=None):
    try:
        if isinstance(file, pd.DataFrame):
            df = file.copy()

        elif isinstance(file, (str, bytes)):
            if str(file).endswith(".csv"):
                df = pd.read_csv(file, nrows=nrows)
            elif str(file).endswith((".xls", ".xlsx")):
                df = pd.read_excel(file, nrows=nrows)
            else:
                raise ValueError(f"Unsupported file type: {file}")

        elif hasattr(file, "read"):  # Streamlit UploadedFile
            if file.name.endswith(".csv"):
                df = pd.read_csv(file, nrows=nrows)
            elif file.name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(file, nrows=nrows)
            else:
                raise ValueError(f"Unsupported uploaded file type: {file.name}")

        else:
            raise ValueError(f"Unsupported input type: {type(file)}")

        return df

    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return pd.DataFrame()  # Always return DataFrame


# ----------------------------
# Streamlit Dashboard
# ----------------------------
st.set_page_config(layout="wide")
st.title("📊 Interactive Dashboard with PDF Export")

# Upload or use default file
uploaded_file = st.file_uploader("Upload your dataset (CSV or Excel)", type=["csv", "xls", "xlsx"])

if uploaded_file:
    df = load_data(uploaded_file)
else:
    df = load_data("Cleaned_28000_Rows.xlsx")  # fallback to your dataset

# Ensure we actually have data
if df.empty:
    st.warning("No data loaded. Please upload a valid dataset.")
    st.stop()

st.success(f"Dataset Loaded with shape: {df.shape}")

# ----------------------------
# Sidebar Options
# ----------------------------
st.sidebar.header("Chart Options")

# Columns for visualization
numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
date_cols = df.select_dtypes(include=["datetime", "object"]).columns.tolist()

# Convert date columns if possible
for col in date_cols:
    try:
        df[col] = pd.to_datetime(df[col])
    except Exception:
        continue

# PDF buffer
pdf_buffer = BytesIO()
pdf = PdfPages(pdf_buffer)

# ----------------------------
# Bar Chart
# ----------------------------
if numeric_cols:
    st.subheader("📌 Bar Chart")
    bar_x = st.selectbox("Select X-axis for Bar Chart", options=df.columns, key="bar_x")
    bar_y = st.selectbox("Select Y-axis for Bar Chart", options=numeric_cols, key="bar_y")
    fig, ax = plt.subplots(figsize=(5, 3))
    sns.barplot(x=df[bar_x], y=df[bar_y], ax=ax)
    plt.xticks(rotation=45)
    st.pyplot(fig)
    pdf.savefig(fig)
    plt.close(fig)

# ----------------------------
# Line Chart
# ----------------------------
if numeric_cols:
    st.subheader("📌 Line Chart")
    line_x = st.selectbox("Select X-axis for Line Chart", options=df.columns, key="line_x")
    line_y = st.selectbox("Select Y-axis for Line Chart", options=numeric_cols, key="line_y")
    fig, ax = plt.subplots(figsize=(5, 3))
    sns.lineplot(x=df[line_x], y=df[line_y], ax=ax)
    plt.xticks(rotation=45)
    st.pyplot(fig)
    pdf.savefig(fig)
    plt.close(fig)

# ----------------------------
# Time Series Chart
# ----------------------------
if date_cols and numeric_cols:
    st.subheader("📌 Time Series Chart")
    time_x = st.selectbox("Select Time Column", options=date_cols, key="time_x")
    time_y = st.selectbox("Select Y-axis for Time Series", options=numeric_cols, key="time_y")
    fig, ax = plt.subplots(figsize=(5, 3))
    sns.lineplot(x=df[time_x], y=df[time_y], ax=ax)
    plt.xticks(rotation=45)
    st.pyplot(fig)
    pdf.savefig(fig)
    plt.close(fig)

# ----------------------------
# Heatmap
# ----------------------------
if numeric_cols:
    st.subheader("📌 Heatmap")
    fig, ax = plt.subplots(figsize=(5, 3))
    sns.heatmap(df[numeric_cols].corr(), annot=True, cmap="coolwarm", ax=ax)
    st.pyplot(fig)
    pdf.savefig(fig)
    plt.close(fig)

# ----------------------------
# Scatter Plot
# ----------------------------
if len(numeric_cols) >= 2:
    st.subheader("📌 Scatter Plot")
    scatter_x = st.selectbox("Select X-axis for Scatter", options=numeric_cols, key="scatter_x")
    scatter_y = st.selectbox("Select Y-axis for Scatter", options=numeric_cols, key="scatter_y")
    fig, ax = plt.subplots(figsize=(5, 3))
    sns.scatterplot(x=df[scatter_x], y=df[scatter_y], ax=ax)
    st.pyplot(fig)
    pdf.savefig(fig)
    plt.close(fig)

# ----------------------------
# Pie Chart
# ----------------------------
st.subheader("📌 Pie Chart")
pie_col = st.selectbox("Select column for Pie Chart", options=df.columns, key="pie_col")
fig, ax = plt.subplots(figsize=(5, 3))
df[pie_col].value_counts().plot.pie(autopct="%1.1f%%", ax=ax)
st.pyplot(fig)
pdf.savefig(fig)
plt.close(fig)

# ----------------------------
# Export PDF
# ----------------------------
pdf.close()
pdf_buffer.seek(0)

st.download_button(
    label="📥 Download All Charts as PDF",
    data=pdf_buffer,
    file_name=f"dashboard_charts_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
    mime="application/pdf"
)
