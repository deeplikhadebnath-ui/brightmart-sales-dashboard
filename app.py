import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ==============================================================================
# 1. PAGE CONFIGURATION
# ==============================================================================
st.set_page_config(
    page_title="BrightMart Sales Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling for polished KPI metric cards and badges
st.markdown("""
    <style>
    div[data-testid="stMetricValue"] {
        font-size: 1.85rem !important;
        font-weight: 700 !important;
        color: #0f52ba;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.95rem !important;
        font-weight: 600 !important;
        color: #333333;
    }
    </style>
""", unsafe_allow_html=True)


# ==============================================================================
# 2. DATA PREPARATION & CACHED INGESTION (PART A)
# ==============================================================================
@st.cache_data
def load_and_prepare_data():
    """
    Loads all four relational CSV files, executes multi-table merges,
    handles type conversions, and computes analytical columns.
    """
    # Load CSV files
    customers = pd.read_csv("customers.csv")
    products = pd.read_csv("products.csv")
    orders = pd.read_csv("orders.csv")
    order_items = pd.read_csv("order_items.csv")

    # Multi-table merge: order_items -> orders -> customers -> products
    df_merged = order_items.merge(orders, on="order_id", how="inner")
    df_merged = df_merged.merge(customers, on="customer_id", how="inner")
    df_master = df_merged.merge(products, on="product_id", how="inner")

    # Type casting
    df_master["order_date"] = pd.to_datetime(df_master["order_date"])
    df_master["signup_date"] = pd.to_datetime(df_master["signup_date"])

    # Derived revenue & sales fields
    df_master["gross_sales"] = df_master["quantity"] * df_master["unit_price"]
    df_master["line_revenue"] = (
            df_master["quantity"] * df_master["unit_price"] * (1 - df_master["discount"])
    )
    df_master["discount_amount"] = df_master["gross_sales"] - df_master["line_revenue"]
    df_master["order_month"] = df_master["order_date"].dt.strftime("%Y-%m")

    # Separate non-cancelled vs master records
    df_clean = df_master[df_master["order_status"] != "Cancelled"].copy()

    return df_master, df_clean


# Load data
df_master_all, df_master_clean = load_and_prepare_data()

# ==============================================================================
# 3. SIDEBAR FILTERS
# ==============================================================================
st.sidebar.image("https://img.icons8.com/fluency/96/shop.png", width=64)
st.sidebar.title("Filter Controls")

# Status toggle: include cancelled orders or not
include_cancelled = st.sidebar.checkbox(
    "Include Cancelled Orders",
    value=False,
    help="When unchecked, cancelled orders are excluded from total sales & KPI calculations."
)

base_df = df_master_all if include_cancelled else df_master_clean

# Date Range Filter
min_date = base_df["order_date"].min().date()
max_date = base_df["order_date"].max().date()

date_range = st.sidebar.date_input(
    "Select Order Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# Region Multiselect
all_regions = sorted(base_df["region"].dropna().unique().tolist())
selected_regions = st.sidebar.multiselect(
    "Region",
    options=all_regions,
    default=all_regions
)

# Category Multiselect
all_categories = sorted(base_df["category"].dropna().unique().tolist())
selected_categories = st.sidebar.multiselect(
    "Product Category",
    options=all_categories,
    default=all_categories
)

# Segment Multiselect
all_segments = sorted(base_df["segment"].dropna().unique().tolist())
selected_segments = st.sidebar.multiselect(
    "Customer Segment",
    options=all_segments,
    default=all_segments
)

# Filter validation and masking
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

filtered_df = base_df[
    (base_df["order_date"].dt.date >= start_date) &
    (base_df["order_date"].dt.date <= end_date) &
    (base_df["region"].isin(selected_regions)) &
    (base_df["category"].isin(selected_categories)) &
    (base_df["segment"].isin(selected_segments))
    ]

st.sidebar.info(
    f"Showing **{len(filtered_df):,}** item records across **{filtered_df['order_id'].nunique():,}** orders.")

# ==============================================================================
# 4. MAIN DASHBOARD LAYOUT & TABS
# ==============================================================================
st.title("🛍️ BrightMart Retail Intelligence Hub")
st.markdown("Operational sales performance, customer trends, and product-level distributions.")

tab1, tab2, tab3 = st.tabs([
    "📈 Executive Overview & Visual Analytics",
    "👤 Customer Deep-Dive (Bonus)",
    "📑 Data Explorer & Export"
])

# ------------------------------------------------------------------------------
# TAB 1: EXECUTIVE OVERVIEW & CHARTS
# ------------------------------------------------------------------------------
with tab1:
    if filtered_df.empty:
        st.warning("⚠️ No records match the selected sidebar filters. Please adjust your criteria.")
    else:
        # Core Sales & Operational Metrics Calculation
        total_gross_sales = filtered_df["gross_sales"].sum()
        total_orders = filtered_df["order_id"].nunique()
        total_customers = filtered_df["customer_id"].nunique()
        aov = total_gross_sales / total_orders if total_orders > 0 else 0
        total_units = filtered_df["quantity"].sum()

        # KPI Metrics Row with Stretched Gross Sales column
        col1, col2, col3, col4, col5 = st.columns([1.5, 1, 1, 1, 1])
        col1.metric("Total Gross Sales", f"₹{round(total_gross_sales):,}")
        col2.metric("Total Orders", f"{total_orders:,}")
        col3.metric("Avg Order Value (AOV)", f"₹{round(aov):,}")
        col4.metric("Unique Customers", f"{total_customers:,}")
        col5.metric("Total Units Sold", f"{total_units:,}")

        st.divider()

        # Visualizations - Row 1
        vcol1, vcol2 = st.columns(2)

        with vcol1:
            # 1. Monthly Gross Sales Trend Line
            monthly_trend = (
                filtered_df.groupby("order_month")["gross_sales"]
                .sum()
                .reset_index()
                .sort_values("order_month")
            )
            fig_trend = px.line(
                monthly_trend,
                x="order_month",
                y="gross_sales",
                markers=True,
                title="Monthly Gross Sales Trend (₹)",
                labels={"order_month": "Month", "gross_sales": "Gross Sales (₹)"},
                color_discrete_sequence=["#1f77b4"]
            )
            fig_trend.update_layout(xaxis_tickangle=-45, template="plotly_white", hovermode="x unified")
            st.plotly_chart(fig_trend, width="stretch")

        with vcol2:
            # 2. Gross Sales by Sub-Category Bar Chart
            subcat_rev = (
                filtered_df.groupby(["category", "sub_category"])["gross_sales"]
                .sum()
                .reset_index()
                .sort_values("gross_sales", ascending=True)
            )
            fig_cat = px.bar(
                subcat_rev,
                x="gross_sales",
                y="sub_category",
                color="category",
                orientation="h",
                title="Gross Sales by Product Category & Sub-Category",
                labels={"gross_sales": "Gross Sales (₹)", "sub_category": "Sub-Category"},
                text_auto=".2s"
            )
            fig_cat.update_layout(template="plotly_white", legend_title="Category")
            st.plotly_chart(fig_cat, width="stretch")

        # Visualizations - Row 2
        vcol3, vcol4 = st.columns(2)

        with vcol3:
            # 3. Top 10 Customers by Gross Sales
            top10_cust = (
                filtered_df.groupby(["customer_name", "segment"])["gross_sales"]
                .sum()
                .reset_index()
                .sort_values(by="gross_sales", ascending=True)
                .tail(10)
            )
            fig_cust = px.bar(
                top10_cust,
                x="gross_sales",
                y="customer_name",
                color="segment",
                orientation="h",
                title="Top 10 Customers by Gross Spend (₹)",
                labels={"gross_sales": "Gross Sales (₹)", "customer_name": "Customer Name"},
                text_auto=".2s"
            )
            fig_cust.update_layout(template="plotly_white")
            st.plotly_chart(fig_cust, width="stretch")

        with vcol4:
            # 4. Regional Gross Sales Share & Shipping Mode Distribution
            chart_type = st.radio("Distribution View:", ["Region", "Ship Mode"], horizontal=True)
            split_col = "region" if chart_type == "Region" else "ship_mode"

            dist_data = (
                filtered_df.groupby(split_col)["gross_sales"]
                .sum()
                .reset_index()
            )
            fig_donut = px.pie(
                dist_data,
                names=split_col,
                values="gross_sales",
                hole=0.45,
                title=f"Gross Sales Share by {chart_type}",
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            fig_donut.update_traces(textposition="inside", textinfo="percent+label")
            fig_donut.update_layout(template="plotly_white")
            st.plotly_chart(fig_donut, width="stretch")

# ------------------------------------------------------------------------------
# TAB 2: CUSTOMER DEEP-DIVE (BONUS +5 MARKS)
# ------------------------------------------------------------------------------
with tab2:
    st.subheader("Customer Intelligence Profile")

    # List of unique customers
    customer_list = sorted(filtered_df["customer_name"].dropna().unique().tolist())

    if not customer_list:
        st.info("No customers available in the current filter selection.")
    else:
        selected_cust_name = st.selectbox("Select Customer to Inspect:", customer_list)
        cust_records = filtered_df[filtered_df["customer_name"] == selected_cust_name]

        # Profile summary calculations
        c_id = cust_records["customer_id"].iloc[0]
        c_segment = cust_records["segment"].iloc[0]
        c_city = cust_records["city"].iloc[0]
        c_state = cust_records["state"].iloc[0]
        c_signup = cust_records["signup_date"].iloc[0].strftime("%d %b %Y")

        c_gross = cust_records["gross_sales"].sum()
        c_order_count = cust_records["order_id"].nunique()
        c_top_cat = cust_records.groupby("category")["gross_sales"].sum().idxmax()

        c1, c2, c3, c4 = st.columns([1, 1, 1.5, 1])
        c1.metric("Customer ID", c_id)
        c2.metric("Segment", c_segment)
        c3.metric("Total Gross Sales", f"₹{round(c_gross):,}")
        c4.metric("Orders Placed", c_order_count)

        st.caption(
            f"📍 Location: **{c_city}, {c_state}** | 📅 Member Since: **{c_signup}** | ⭐ Primary Category: **{c_top_cat}**")

        st.markdown("#### Order Line-Item History")
        cust_view_cols = [
            "order_id", "order_date", "product_name", "category",
            "quantity", "unit_price", "discount", "gross_sales", "line_revenue", "order_status"
        ]
        st.dataframe(
            cust_records[cust_view_cols].sort_values("order_date", ascending=False),
            width="stretch",
            hide_index=True
        )

# ------------------------------------------------------------------------------
# TAB 3: DATA EXPLORER & EXPORT
# ------------------------------------------------------------------------------
with tab3:
    st.subheader("Filtered Master Dataset")
    st.write(f"Displaying **{len(filtered_df)}** records matching the active sidebar parameters.")

    display_columns = [
        "order_id", "order_date", "customer_id", "customer_name", "city",
        "state", "region", "segment", "product_id", "product_name",
        "category", "sub_category", "unit_price", "quantity", "discount",
        "gross_sales", "line_revenue", "ship_mode", "order_status"
    ]

    st.dataframe(
        filtered_df[display_columns].sort_values("order_date", ascending=False),
        width="stretch",
        hide_index=True
    )

    # Download Button
    csv_data = filtered_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Download Filtered Data as CSV",
        data=csv_data,
        file_name="brightmart_filtered_sales.csv",
        mime="text/csv"
    )