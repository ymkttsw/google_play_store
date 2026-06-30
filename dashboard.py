import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Google Play Store Analytics",
    page_icon="📱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data
def load_data():
    """
    Load and prepare the cleaned Google Play Store dataset.

    Reads the pre-cleaned CSV (9,658 apps, 22 columns) and adds a numeric
    Price_num column by stripping the leading '$' from the raw Price field
    so paid-app monetisation charts can do arithmetic on it.

    Returns
    -------
    pd.DataFrame
        Full dataset with the extra Price_num column appended.
    """
    df = pd.read_csv("googleplaystore_orginal_cleaned_version1.csv")
    # Price column stores '$0.99' for paid apps and '0' for free; strip '$' so
    # we can use it as a float for revenue calculations.
    df["Price_num"] = (
        df["Price"]
        .astype(str)
        .str.replace("$", "", regex=False)
        .replace("0", "0.0")
        .pipe(pd.to_numeric, errors="coerce")
    )
    return df

df = load_data()

# ── Sidebar filters ───────────────────────────────────────────────────────────
# All three filters (category, type, year) are applied together as a combined
# boolean mask so every chart below reflects the same user selection.
st.sidebar.title("Filters")

all_categories = sorted(df["Category"].dropna().unique())
selected_categories = st.sidebar.multiselect(
    "Category", all_categories, default=all_categories
)

type_options = df["Type"].dropna().unique().tolist()
selected_types = st.sidebar.multiselect("Type", type_options, default=type_options)

year_min, year_max = int(df["Year"].min()), int(df["Year"].max())
year_range = st.sidebar.slider("Last Updated Year", year_min, year_max, (year_min, year_max))

all_genres1 = sorted(df["Genres_1"].dropna().unique())
selected_genres1 = st.sidebar.multiselect("Main Genre", all_genres1, default=all_genres1)

all_genres2 = sorted(df["Genres_2"].dropna().unique())
selected_genres2 = st.sidebar.multiselect("Sub Genre", all_genres2, default=all_genres2)

# Apply filters
mask = (
    df["Category"].isin(selected_categories)
    & df["Type"].isin(selected_types)
    & df["Year"].between(year_range[0], year_range[1])
    & df["Genres_1"].isin(selected_genres1)
    & (df["Genres_2"].isin(selected_genres2) | df["Genres_2"].isna())
)
dff = df[mask].copy()

# ── Title ─────────────────────────────────────────────────────────────────────
st.title("📱 Google Play Store Analytics")
st.caption(f"Showing **{len(dff):,}** of {len(df):,} apps after filters")
st.divider()

# ═══════════════════════════════════════════════════════════════════════════════
# TIER 1 – Core KPIs
# ═══════════════════════════════════════════════════════════════════════════════
st.header("Tier 1 — Core KPIs")

# ── KPI metric cards ──────────────────────────────────────────────────────────
# Four headline numbers that summarise the filtered dataset at a glance:
# total apps, cumulative installs, average rating, and free/paid counts.
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Apps", f"{len(dff):,}")
k2.metric("Total Installs", f"{dff['Installs_num'].sum():,.0f}")
k3.metric("Avg Rating", f"{dff['Rating'].mean():.2f} ★" if dff["Rating"].notna().any() else "N/A")
free_count = (dff["Type"] == "Free").sum()
paid_count = (dff["Type"] == "Paid").sum()
k4.metric("Free / Paid", f"{free_count:,} / {paid_count:,}")

st.markdown("")

col1, col2 = st.columns(2)

# ── Chart 1: Free vs Paid split ───────────────────────────────────────────────
# Donut pie showing the proportion of free vs paid apps in the filtered set.
with col1:
    type_counts = dff["Type"].value_counts().reset_index()
    type_counts.columns = ["Type", "Count"]
    fig_type = px.pie(
        type_counts,
        names="Type",
        values="Count",
        title="Free vs Paid Split",
        color="Type",
        color_discrete_map={"Free": "#4C9BE8", "Paid": "#F4845F"},
        hole=0.45,
    )
    fig_type.update_traces(textinfo="percent+label")
    fig_type.update_layout(showlegend=False)
    st.plotly_chart(fig_type, use_container_width=True)

# ── Chart 2: Installs by Category ─────────────────────────────────────────────
# Horizontal bar chart of summed Installs_num per category, sorted ascending
# so the largest bar lands at the top when rendered bottom-to-top by Plotly.
with col2:
    installs_cat = (
        dff.groupby("Category")["Installs_num"]
        .sum()
        .sort_values(ascending=True)
        .reset_index()
    )
    installs_cat.columns = ["Category", "Total Installs"]
    fig_inst = px.bar(
        installs_cat,
        x="Total Installs",
        y="Category",
        orientation="h",
        title="Total Installs by Category",
        color="Total Installs",
        color_continuous_scale="Blues",
    )
    fig_inst.update_layout(coloraxis_showscale=False, yaxis_title="")
    st.plotly_chart(fig_inst, use_container_width=True)

# ── Chart 3: Top 20 Apps by Installs ─────────────────────────────────────────
# Deduplicates by App name first (keeps the highest-install row) so the same
# app cannot appear twice; coloured by category to reveal which verticals
# dominate the top of the chart.
top20 = (
    dff[["App", "Installs_num", "Category"]]
    .sort_values("Installs_num", ascending=False)
    .drop_duplicates("App")
    .head(20)
    .sort_values("Installs_num", ascending=True)
)
fig_top20 = px.bar(
    top20,
    x="Installs_num",
    y="App",
    orientation="h",
    color="Category",
    title="Top 20 Apps by Total Installs",
    labels={"Installs_num": "Installs", "App": ""},
)
fig_top20.update_layout(legend_title_text="Category")
st.plotly_chart(fig_top20, use_container_width=True)

# ── Chart 4: Top 10 Genres — Trend by Year ───────────────────────────────────
# Picks the top 10 genres by app count within the filtered set, then plots how
# each genre's app count changed year-over-year across the dataset's time span.
top10_genres = dff["Genres_1"].value_counts().head(10).index.tolist()
genre_trend = (
    dff[dff["Genres_1"].isin(top10_genres)]
    .groupby(["Year", "Genres_1"])
    .size()
    .reset_index(name="App Count")
)
fig_genre_trend = px.line(
    genre_trend,
    x="Year",
    y="App Count",
    color="Genres_1",
    markers=True,
    title="Top 10 Genres — App Count Trend by Year",
    labels={"Genres_1": "Genre"},
)
fig_genre_trend.update_layout(xaxis=dict(dtick=1), legend_title_text="Genre")
st.plotly_chart(fig_genre_trend, use_container_width=True)

st.divider()

# ═══════════════════════════════════════════════════════════════════════════════
# TIER 2 – Quality & Ratings
# ═══════════════════════════════════════════════════════════════════════════════
st.header("Tier 2 — Quality & Ratings")

rated = dff[dff["Rating"].notna()]

col3, col4 = st.columns(2)

# ── Chart 4: Rating Distribution ──────────────────────────────────────────────
# Histogram of all rated apps (NaN ratings excluded) across the 1–5 scale;
# shows the skew toward high ratings typical of app stores.
with col3:
    fig_rdist = px.histogram(
        rated,
        x="Rating",
        nbins=40,
        title="Rating Distribution",
        color_discrete_sequence=["#4C9BE8"],
        labels={"Rating": "Rating (1–5)"},
    )
    fig_rdist.update_layout(bargap=0.05, yaxis_title="App Count")
    st.plotly_chart(fig_rdist, use_container_width=True)

# ── Chart 5: Avg Rating by Category ──────────────────────────────────────────
# Mean rating per category coloured on a Red-Yellow-Green scale anchored at
# 3.5–5.0 so the colour difference between categories is visually meaningful.
with col4:
    avg_rating_cat = (
        rated.groupby("Category")["Rating"]
        .mean()
        .sort_values(ascending=True)
        .reset_index()
    )
    avg_rating_cat.columns = ["Category", "Avg Rating"]
    fig_rcat = px.bar(
        avg_rating_cat,
        x="Avg Rating",
        y="Category",
        orientation="h",
        title="Avg Rating by Category",
        color="Avg Rating",
        color_continuous_scale="RdYlGn",
        range_color=[3.5, 5.0],
    )
    fig_rcat.update_layout(coloraxis_showscale=False, yaxis_title="")
    st.plotly_chart(fig_rcat, use_container_width=True)

# ── Chart 6: Rating vs Reviews Scatter ───────────────────────────────────────
# Samples up to 3,000 points (random_state=42 for reproducibility) so the
# chart stays responsive; log x-axis compresses the wide Reviews range
# (1 to ~78M) into a readable spread.
scatter_df = rated[rated["Reviews"] > 0].copy()
scatter_df["log_Reviews"] = scatter_df["Reviews"].apply(lambda x: x ** 0.5)
fig_scatter = px.scatter(
    scatter_df.sample(min(3000, len(scatter_df)), random_state=42),
    x="Reviews",
    y="Rating",
    color="Type",
    color_discrete_map={"Free": "#4C9BE8", "Paid": "#F4845F"},
    opacity=0.45,
    title="Rating vs Reviews",
    log_x=True,
    labels={"Reviews": "Reviews (log scale)"},
    hover_data=["App", "Category"],
)
fig_scatter.update_traces(marker_size=5)
st.plotly_chart(fig_scatter, use_container_width=True)

# ── Table: Top 20 Best Rated & Most Reviewed Apps ────────────────────────────
# Sorts by Rating first, then Reviews as a tiebreaker; deduplicates on App name
# so the same app cannot appear twice (keeps the highest-rated instance).
st.subheader("Top 20 — Highest Rated & Most Reviewed")
top20_table = (
    rated[["App", "Rating", "Reviews", "Installs_num", "Type"]]
    .sort_values(["Rating", "Reviews"], ascending=[False, False])
    .drop_duplicates("App")
    .head(20)
    .reset_index(drop=True)
)
top20_table.index += 1
top20_table = top20_table.rename(columns={
    "App": "App Name",
    "Installs_num": "Install Count",
})
st.dataframe(top20_table, use_container_width=True)

st.divider()

# ═══════════════════════════════════════════════════════════════════════════════
# TIER 3 – Monetisation
# ═══════════════════════════════════════════════════════════════════════════════
st.header("Tier 3 — Monetisation")

col5, col6 = st.columns(2)

# ── Chart 7: Price Distribution (Paid only) ───────────────────────────────────
# Capped at $50 to exclude a handful of outlier prices (up to ~$400) that
# would collapse the histogram and make the main price bands unreadable.
with col5:
    paid_df = dff[(dff["Type"] == "Paid") & (dff["Price_num"] > 0) & (dff["Price_num"] <= 50)]
    fig_price = px.histogram(
        paid_df,
        x="Price_num",
        nbins=50,
        title="Price Distribution (Paid Apps, ≤ $50)",
        color_discrete_sequence=["#F4845F"],
        labels={"Price_num": "Price (USD)"},
    )
    fig_price.update_layout(bargap=0.05, yaxis_title="App Count")
    st.plotly_chart(fig_price, use_container_width=True)

# ── Chart 8: Free vs Paid Avg Rating ─────────────────────────────────────────
# Simple bar comparison of mean rating between Free and Paid; y-axis is fixed
# to 0–5.2 so a small real-world gap between the two isn't visually exaggerated.
with col6:
    fp_rating = (
        rated.groupby("Type")["Rating"]
        .agg(["mean", "median", "count"])
        .reset_index()
        .rename(columns={"mean": "Avg Rating", "median": "Median Rating", "count": "Apps"})
    )
    fig_fp = px.bar(
        fp_rating,
        x="Type",
        y="Avg Rating",
        color="Type",
        color_discrete_map={"Free": "#4C9BE8", "Paid": "#F4845F"},
        title="Avg Rating: Free vs Paid",
        text="Avg Rating",
    )
    fig_fp.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    fig_fp.update_layout(showlegend=False, yaxis_range=[0, 5.2])
    st.plotly_chart(fig_fp, use_container_width=True)

# ── Chart 9: Top-Grossing Categories (Paid, by revenue proxy) ────────────────
# Revenue proxy = Price × Installs_num; not real revenue (no refund/trial data)
# but a useful relative ranking of which paid categories earn the most.
paid_rev = dff[dff["Type"] == "Paid"].copy()
paid_rev["Revenue_proxy"] = paid_rev["Price_num"].fillna(0) * paid_rev["Installs_num"]
top_gross = (
    paid_rev.groupby("Category")["Revenue_proxy"]
    .sum()
    .sort_values(ascending=True)
    .reset_index()
)
top_gross.columns = ["Category", "Revenue Proxy (Price × Installs)"]
fig_gross = px.bar(
    top_gross,
    x="Revenue Proxy (Price × Installs)",
    y="Category",
    orientation="h",
    title="Top-Grossing Categories — Paid Apps (Price × Installs)",
    color="Revenue Proxy (Price × Installs)",
    color_continuous_scale="Oranges",
)
fig_gross.update_layout(coloraxis_showscale=False, yaxis_title="")
st.plotly_chart(fig_gross, use_container_width=True)

# ── Table: Top 20 Best Revenue Paid Apps ─────────────────────────────────────
# Uses the full unfiltered dataset so the ranking is stable regardless of
# sidebar year/genre selections; deduplicates on App name keeping the row with
# the highest revenue proxy.
st.subheader("Top 20 Best Revenue — Paid Apps (All Years)")
rev_df = df[df["Type"] == "Paid"].copy()
rev_df["Revenue Proxy"] = rev_df["Price_num"].fillna(0) * rev_df["Installs_num"]
top20_rev = (
    rev_df[["App", "Category", "Genres_1", "Revenue Proxy", "Installs_num", "Price_num"]]
    .sort_values("Revenue Proxy", ascending=False)
    .drop_duplicates("App")
    .head(20)
    .reset_index(drop=True)
)
top20_rev.index += 1
top20_rev = top20_rev.rename(columns={
    "App": "Name",
    "Genres_1": "Genre",
    "Revenue Proxy": "Paid App (Installs × Price)",
    "Installs_num": "Install Count",
    "Price_num": "Price (USD)",
})
st.dataframe(
    top20_rev.style.format({
        "Paid App (Installs × Price)": "{:,.0f}",
        "Install Count": "{:,}",
        "Price (USD)": "${:.2f}",
    }),
    use_container_width=True,
)

st.divider()

# ═══════════════════════════════════════════════════════════════════════════════
# TIER 4 – Trends & Audience
# ═══════════════════════════════════════════════════════════════════════════════
st.header("Tier 4 — Trends & Audience")

col7, col8 = st.columns(2)

# ── Chart 10: App Updates Over Time (by Year) ─────────────────────────────────
# Counts apps by the Year extracted from Last Updated, showing how developer
# activity shifted across the 2010–2018 span captured in the dataset.
with col7:
    updates_year = dff.groupby("Year").size().reset_index(name="App Updates")
    fig_trend = px.line(
        updates_year,
        x="Year",
        y="App Updates",
        markers=True,
        title="App Updates Over Time (by Year)",
        color_discrete_sequence=["#4C9BE8"],
    )
    fig_trend.update_layout(xaxis=dict(dtick=1))
    st.plotly_chart(fig_trend, use_container_width=True)

# ── Chart 11: Content Rating Breakdown ───────────────────────────────────────
# Donut pie of the six audience-age labels assigned by the Play Store;
# reveals how heavily family-friendly ("Everyone") the catalogue skews.
with col8:
    cr_counts = dff["Content Rating"].value_counts().reset_index()
    cr_counts.columns = ["Content Rating", "Count"]
    fig_cr = px.pie(
        cr_counts,
        names="Content Rating",
        values="Count",
        title="Content Rating Breakdown",
        hole=0.4,
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    fig_cr.update_traces(textinfo="percent+label")
    fig_cr.update_layout(showlegend=False)
    st.plotly_chart(fig_cr, use_container_width=True)

# ── Chart 12: App Updates by Month (heatmap across years) ────────────────────
# Pivots update counts into a Month × Year grid; month_order enforces
# calendar order because pivot() sorts alphabetically by default.
month_order = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
heat_df = (
    dff.groupby(["Year", "Month_name"])
    .size()
    .reset_index(name="Updates")
)
heat_pivot = heat_df.pivot(index="Month_name", columns="Year", values="Updates").fillna(0)
heat_pivot = heat_pivot.reindex([m for m in month_order if m in heat_pivot.index])

fig_heat = go.Figure(
    go.Heatmap(
        z=heat_pivot.values,
        x=heat_pivot.columns.astype(str),
        y=heat_pivot.index,
        colorscale="Blues",
        text=heat_pivot.values.astype(int),
        texttemplate="%{text}",
        showscale=True,
    )
)
fig_heat.update_layout(
    title="App Updates by Month & Year",
    xaxis_title="Year",
    yaxis_title="Month",
    height=420,
)
st.plotly_chart(fig_heat, use_container_width=True)

# ── Chart 13: App Size Distribution ──────────────────────────────────────────
# Drops rows where Size_bytes is NaN (apps that report "Varies with device"),
# converts from kilobytes to MB for a human-readable x-axis, then overlays
# Free and Paid distributions to show whether paid apps tend to be larger.
sized_df = dff[dff["Size_bytes"].notna()].copy()
sized_df["Size_MB"] = sized_df["Size_bytes"] / 1024  # kb → MB
fig_size = px.histogram(
    sized_df,
    x="Size_MB",
    nbins=60,
    color="Type",
    barmode="overlay",
    opacity=0.7,
    color_discrete_map={"Free": "#4C9BE8", "Paid": "#F4845F"},
    title="App Size Distribution (MB)",
    labels={"Size_MB": "Size (MB)"},
)
fig_size.update_layout(bargap=0.02, yaxis_title="App Count", legend_title_text="Type")
st.plotly_chart(fig_size, use_container_width=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.caption("Data: Google Play Store · 9,658 apps · Cleaned version 1")
