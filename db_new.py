# Save as pricing_dashboard.py
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
from sklearn.tree import DecisionTreeClassifier
from sklearn.cluster import MiniBatchKMeans
import numpy as np

st.set_page_config(page_title="Pricing Optimization Dashboard", layout="wide")
st.title("📊 Pricing Optimization Dashboard")

# ------------------------
# Load Data
# ------------------------
file_path = "Cleaned_28000_Rows.xlsx"
df = pd.read_excel(file_path, sheet_name="Sheet1")

# Sidebar filters
st.sidebar.header("Filters")
category_filter = st.sidebar.multiselect("Select Category", df["Category"].unique(), default=df["Category"].unique())
brand_filter = st.sidebar.multiselect("Select Brand", df["Brand"].unique(), default=df["Brand"].unique())
df = df[df["Category"].isin(category_filter) & df["Brand"].isin(brand_filter)]

# ------------------------
# 1. Bar Graph: Sales by Category
# ------------------------
st.subheader("📌 Total Historical Sales by Category")
fig1, ax1 = plt.subplots(figsize=(5,3))
sns.barplot(x="Category", y="Historical_Sales", data=df, estimator=sum, errorbar=None, ax=ax1)
ax1.set_title("Sales by Category")
st.pyplot(fig1)

# ------------------------
# 2. Time Series: Sales After Discounts
# ------------------------
st.subheader("📈 Sales Trend Over Discounts")
sales_cols = ["Historical_Sales", "Sales_After_M1", "Sales_After_M2", "Sales_After_M3", "Sales_After_M4"]
avg_sales = df[sales_cols].mean()

fig2, ax2 = plt.subplots(figsize=(5,3))
ax2.plot(avg_sales.index, avg_sales.values, marker="o")
ax2.set_title("Average Sales Trend")
ax2.set_xlabel("Sales Period")
ax2.set_ylabel("Average Sales")
ax2.grid(True)
st.pyplot(fig2)

# ------------------------
# 3. Confusion Matrix: Promotion Prediction
# ------------------------
st.subheader("📊 Confusion Matrix - Promotion Prediction")
le = LabelEncoder()
X = df[["Category", "Brand"]].apply(le.fit_transform)
y = le.fit_transform(df["Promotion_Type"])

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42)
model = DecisionTreeClassifier(random_state=42)
model.fit(X_train, y_train)
y_pred = model.predict(X_test)

cm = confusion_matrix(y_test, y_pred)
fig3, ax3 = plt.subplots(figsize=(4,3))
disp = ConfusionMatrixDisplay(confusion_matrix=cm)
disp.plot(cmap="Blues", ax=ax3, colorbar=False)
ax3.set_title("Confusion Matrix")
st.pyplot(fig3)

# ------------------------
# 4. Clustering (MiniBatchKMeans)
# ------------------------
st.subheader("👥 Customer Segmentation by Price & Sales")
X_cluster = df[["Original_Price", "Historical_Sales"]]
kmeans = MiniBatchKMeans(n_clusters=3, random_state=42, batch_size=1000)
df["Cluster"] = kmeans.fit_predict(X_cluster)

fig4, ax4 = plt.subplots(figsize=(5,3))
sns.scatterplot(x="Original_Price", y="Historical_Sales", hue="Cluster", palette="Set2", data=df, ax=ax4)
ax4.set_title("Customer Segmentation")
st.pyplot(fig4)

# ------------------------
# 5. Pricing Effectiveness & Revenue Impact
# ------------------------
st.subheader("💰 Pricing Effectiveness & Revenue Impact")
df["Revenue"] = df["Original_Price"] * df["Sales_After_M4"]
revenue_summary = df.groupby("Category")[["Revenue", "Sales_After_M4"]].sum().reset_index()

fig5, ax5 = plt.subplots(figsize=(5,3))
sns.barplot(x="Category", y="Revenue", data=revenue_summary, ax=ax5)
ax5.set_title("Revenue Impact by Category")
st.pyplot(fig5)

# ------------------------
# 6. Competitor Price Tracking
# ------------------------
if "Competitor_Price" in df.columns:
    st.subheader("🏷️ Competitor Price Tracking")
    df["Price_Diff_%"] = ((df["Original_Price"] - df["Competitor_Price"]) / df["Competitor_Price"]) * 100

    fig6, ax6 = plt.subplots(figsize=(5,3))
    sns.histplot(df["Price_Diff_%"], bins=30, kde=True, ax=ax6)
    ax6.set_title("Price Difference (%) vs Competitors")
    st.pyplot(fig6)

    alert_threshold = st.sidebar.slider("Set Competitor Price Gap Alert (%)", -50, 50, 20)
    alerts = df[df["Price_Diff_%"].abs() > alert_threshold]
    if not alerts.empty:
        st.warning(f"⚠️ {len(alerts)} products exceed the {alert_threshold}% competitor price gap!")

# ------------------------
# 7. Heatmap (Correlation)
# ------------------------
st.subheader("🔥 Correlation Heatmap")
fig7, ax7 = plt.subplots(figsize=(6,4))
corr = df.select_dtypes(include=[np.number]).corr()
sns.heatmap(corr, cmap="coolwarm", annot=True, fmt=".2f", ax=ax7)
ax7.set_title("Feature Correlation Heatmap")
st.pyplot(fig7)

# ------------------------
# 8. Pie Chart (Promotion Type Distribution)
# ------------------------
st.subheader("🥧 Promotion Type Distribution")
promotion_counts = df["Promotion_Type"].value_counts()

fig8, ax8 = plt.subplots(figsize=(4,4))
ax8.pie(promotion_counts, labels=promotion_counts.index, autopct='%1.1f%%', startangle=90)
ax8.set_title("Promotion Type Share")
st.pyplot(fig8)

# ------------------------
# 9. Downloadable Reports
# ------------------------
st.subheader("⬇️ Export Data & Reports")
st.download_button("Download Processed Data as CSV", df.to_csv(index=False), "processed_data.csv", "text/csv")

excel_file = pd.ExcelWriter("pricing_report.xlsx", engine="xlsxwriter")
df.to_excel(excel_file, sheet_name="Pricing_Report", index=False)
excel_file.close()
with open("pricing_report.xlsx", "rb") as f:
    st.download_button("Download Report as Excel", f, file_name="pricing_report.xlsx")
