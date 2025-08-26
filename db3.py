# Save this as pricing_dashboard.py
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
from sklearn.tree import DecisionTreeClassifier
from sklearn.cluster import MiniBatchKMeans

# ------------------------
# Load Data
# ------------------------
st.set_page_config(page_title="Pricing Optimization Dashboard", layout="wide")
st.title("📊 Pricing Optimization Dashboard")

file_path = "Cleaned_28000_Rows.xlsx"
df = pd.read_excel(file_path, sheet_name="Sheet1")

# Sidebar filters
st.sidebar.header("🔎 Filters")
category_filter = st.sidebar.multiselect("Select Category", df["Category"].unique(), default=df["Category"].unique())
brand_filter = st.sidebar.multiselect("Select Brand", df["Brand"].unique(), default=df["Brand"].unique())

df = df[df["Category"].isin(category_filter) & df["Brand"].isin(brand_filter)]

# ------------------------
# 1. Bar Graph: Sales by Category
# ------------------------
st.subheader("📌 Total Historical Sales by Category")
fig1, ax1 = plt.subplots(figsize=(4,2))
sns.barplot(x="Category", y="Historical_Sales", data=df, estimator=sum, ci=None, ax=ax1)
ax1.set_title("Total Historical Sales by Category")
st.pyplot(fig1)

# ------------------------
# 2. Time Series: Sales After Discounts
# ------------------------
st.subheader("📈 Sales Trend Over Discounts")
sales_cols = ["Historical_Sales", "Sales_After_M1", "Sales_After_M2", "Sales_After_M3", "Sales_After_M4"]
avg_sales = df[sales_cols].mean()

fig2, ax2 = plt.subplots(figsize=(4,2))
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

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=24)
model = DecisionTreeClassifier(random_state=24)
model.fit(X_train, y_train)
y_pred = model.predict(X_test)

cm = confusion_matrix(y_test, y_pred)
fig3, ax3 = plt.subplots()
disp = ConfusionMatrixDisplay(confusion_matrix=cm)
disp.plot(cmap="Blues", ax=ax3, colorbar=False)
ax3.set_title("Confusion Matrix for Promotion Prediction")
st.pyplot(fig3)

# ------------------------
# 4. Clustering (MiniBatchKMeans)
# ------------------------
st.subheader("📌 Customer Segmentation by Price & Sales")
X_cluster = df[["Original_Price", "Historical_Sales"]]
kmeans = MiniBatchKMeans(n_clusters=2, random_state=24, batch_size=100)
df["Cluster"] = kmeans.fit_predict(X_cluster)

fig4, ax4 = plt.subplots(figsize=(4,2))
sns.scatterplot(x="Original_Price", y="Historical_Sales", hue="Cluster", palette="Set2", data=df, ax=ax4)
ax4.set_title("Customer Segmentation (MiniBatchKMeans)")
st.pyplot(fig4)

# ------------------------
# Downloadable Reports
# ------------------------
st.subheader("📥 Export Data")
st.download_button("Download Processed Data as CSV", df.to_csv(index=False), "processed_data.csv", "text/csv")
