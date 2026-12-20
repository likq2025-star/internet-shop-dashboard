import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

st.set_page_config(page_title="Аналитика интернет-магазина", layout="wide")
st.title("📊 Аналитика интернет-магазина")


def _find(name: str) -> Path:
    candidates = [
        Path("/content/data") / name,
        Path("/content/sample_data") / name,
        Path("data") / name,
        Path("sample_data") / name,
        Path("/content") / name,
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError(f"Не найден {name}")


@st.cache_data
def load_data():
    orders = pd.read_csv(_find("orders.csv"), parse_dates=["order_date"])
    items = pd.read_csv(_find("items.csv"))
    users = pd.read_csv(_find("users.csv"), parse_dates=["registration_date"])
    return orders, items, users


orders, items, users = load_data()

merged = orders.merge(users, on="user_id", how="left").merge(items, on="item_id", how="left")

# ---------- Очистка ----------
missing = merged.isnull().sum()
missing = missing[missing > 0]
if len(missing) > 0:
    merged["category"] = merged["category"].fillna("Unknown")
    merged["supplier"] = merged["supplier"].fillna("Unknown")
    merged["user_segment"] = merged["user_segment"].fillna("Unknown")
    merged["city"] = merged["city"].fillna("Unknown")

merged["order_date"] = pd.to_datetime(merged["order_date"])
merged["registration_date"] = pd.to_datetime(merged["registration_date"])
merged["quantity"] = pd.to_numeric(merged["quantity"], errors="coerce").fillna(0).astype(int)
merged["price_per_unit"] = pd.to_numeric(merged["price_per_unit"], errors="coerce").fillna(0.0)

# ---------- Выручка (ИСПРАВЛЕНО) ----------
merged["revenue"] = merged["quantity"] * merged["price_per_unit"]

# ---------- Вкладки ----------
tab_raw, tab_kpi, tab_viz, tab_conclusions = st.tabs(
    ["📋 Сырые данные", "📈 Ключевые показатели", "📊 Визуализация", "💡 Аналитические выводы"]
)

with tab_raw:
    st.subheader("Итоговый DataFrame")
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        categories = ["Все"] + sorted(merged["category"].dropna().unique().tolist())
        selected_category = st.selectbox("Фильтр по категории", categories)
    with col_f2:
        min_date = merged["order_date"].min().date()
        max_date = merged["order_date"].max().date()
        date_range = st.date_input(
            "Фильтр по дате заказа", value=(min_date, max_date),
            min_value=min_date, max_value=max_date,
        )
    filtered = merged.copy()
    if selected_category != "Все":
        filtered = filtered[filtered["category"] == selected_category]
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = date_range
        filtered = filtered[
            (filtered["order_date"].dt.date >= start_date)
            & (filtered["order_date"].dt.date <= end_date)
        ]
    st.caption(f"Показано строк: {len(filtered)} из {len(merged)}")
    st.dataframe(filtered, use_container_width=True)

with tab_kpi:
    st.subheader("Ключевые показатели")
    total_orders = merged["order_id"].nunique()
    total_revenue = merged["revenue"].sum()
    unique_users = merged["user_id"].nunique()
    avg_check = total_revenue / total_orders if total_orders > 0 else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Общее количество заказов", f"{total_orders:,}")
    c2.metric("Общая выручка", f"{total_revenue:,.2f} ₽")
    c3.metric("Уникальных пользователей", f"{unique_users:,}")
    c4.metric("Средний чек", f"{avg_check:,.2f} ₽")

with tab_viz:
    st.subheader("Визуализация")
    st.markdown("### Топ-10 товаров по выручке")
    top_items = (
        merged.groupby("item_name", as_index=False)["revenue"]
        .sum().sort_values("revenue", ascending=False).head(10)
    )
    fig1, ax1 = plt.subplots(figsize=(10, 6))
    ax1.barh(top_items["item_name"][::-1], top_items["revenue"][::-1], color="#4C72B0")
    ax1.set_xlabel("Выручка, ₽")
    ax1.set_title("Топ-10 товаров по выручке")
    ax1.grid(axis="x", linestyle="--", alpha=0.5)
    st.pyplot(fig1)
    plt.close(fig1)

    st.markdown("### Выручка по категориям товаров")
    cat_revenue = (
        merged.groupby("category", as_index=False)["revenue"]
        .sum().sort_values("revenue", ascending=False)
    )
    TOP_N = 5
    if len(cat_revenue) > TOP_N:
        top_cats = cat_revenue.head(TOP_N).copy()
        other_sum = cat_revenue.iloc[TOP_N:]["revenue"].sum()
        other_row = pd.DataFrame({"category": ["Прочее"], "revenue": [other_sum]})
        cat_revenue_plot = pd.concat([top_cats, other_row], ignore_index=True)
    else:
        cat_revenue_plot = cat_revenue
    fig2, ax2 = plt.subplots(figsize=(10, 6))
    ax2.barh(cat_revenue_plot["category"][::-1], cat_revenue_plot["revenue"][::-1], color="#DD8452")
    ax2.set_xlabel("Выручка, ₽")
    ax2.set_title("Выручка по категориям (топ-5 + Прочее)")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)
    st.pyplot(fig2)
    plt.close(fig2)

    st.markdown("### Количество заказов по дням недели")
    day_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    day_names_ru = {"Monday":"Пн","Tuesday":"Вт","Wednesday":"Ср",
                    "Thursday":"Чт","Friday":"Пт","Saturday":"Сб","Sunday":"Вс"}
    merged["weekday"] = merged["order_date"].dt.day_name()
    weekday_orders = (
        merged.groupby("weekday")["order_id"].nunique().reindex(day_order).fillna(0).astype(int)
    )
    weekday_labels = [day_names_ru[d] for d in weekday_orders.index]
    fig3, ax3 = plt.subplots(figsize=(10, 5))
    ax3.bar(weekday_labels, weekday_orders.values, color="#55A868")
    ax3.set_xlabel("День недели"); ax3.set_ylabel("Количество заказов")
    ax3.set_title("Количество заказов по дням недели")
    ax3.grid(axis="y", linestyle="--", alpha=0.5)
    st.pyplot(fig3)
    plt.close(fig3)

with tab_conclusions:
    st.subheader("Аналитические выводы")
    top_cat = merged.groupby("category")["revenue"].sum().sort_values(ascending=False).index[0]
    top_cat_revenue = merged.groupby("category")["revenue"].sum().max()
    top_cat_share = top_cat_revenue / merged["revenue"].sum() * 100
    top_item = merged.groupby("item_name")["revenue"].sum().sort_values(ascending=False).index[0]
    top_item_revenue = merged.groupby("item_name")["revenue"].sum().max()
    peak_day_en = weekday_orders.idxmax()
    peak_day_ru = day_names_ru[peak_day_en]
    peak_day_count = int(weekday_orders.max())
    weekend_orders = weekday_orders.get("Saturday", 0) + weekday_orders.get("Sunday", 0)
    weekend_share = weekend_orders / weekday_orders.sum() * 100 if weekday_orders.sum() else 0
    avg_check_val = merged["revenue"].sum() / merged["order_id"].nunique()
    conclusions = [
        f"**Основная выручка приходится на категорию «{top_cat}»** — {top_cat_revenue:,.2f} ₽ ({top_cat_share:.1f}%).",
        f"**Лидер продаж по выручке — «{top_item}»** — {top_item_revenue:,.2f} ₽.",
        f"**Пик заказов — в {peak_day_ru}** ({peak_day_count} заказов).",
        f"**Доля выходных (Сб+Вс) — {weekend_share:.1f}%** ({weekend_orders} из {weekday_orders.sum()}).",
        f"**Средний чек** — {avg_check_val:,.2f} ₽.",
        f"**Общая выручка** — {merged['revenue'].sum():,.2f} ₽ при {merged['order_id'].nunique()} заказах и {merged['user_id'].nunique()} пользователях.",
    ]
    for c in conclusions:
        st.markdown(f"- {c}")
