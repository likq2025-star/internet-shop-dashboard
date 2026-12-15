import os
import streamlit as st
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --- Пути к CSV рядом с app.py ---
try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

ITEMS_PATH  = os.path.join(BASE_DIR, "items.csv")
ORDERS_PATH = os.path.join(BASE_DIR, "orders.csv")
USERS_PATH  = os.path.join(BASE_DIR, "users.csv")

st.set_page_config(page_title="Анализ интернет-магазина", layout="wide")


@st.cache_data
def load_data():
    items  = pd.read_csv(ITEMS_PATH,  encoding="utf-8")
    orders = pd.read_csv(ORDERS_PATH, encoding="utf-8")
    users  = pd.read_csv(USERS_PATH,  encoding="utf-8")
    return items, orders, users


items_df, orders_df, users_df = load_data()

st.title("📊 Анализ эффективности работы интернет-магазина")
st.markdown("Дашборд по данным заказов, пользователей и товаров за февраль 2024 года.")

# --- Объединение ---
merged = orders_df.merge(users_df, on="user_id", how="left")
merged = merged.merge(items_df, on="item_id", how="left")
merged["revenue"] = merged["quantity"] * merged["base_price"]

# --- Очистка ---
missing_before = merged.isnull().sum()
for col in ["category", "user_segment", "city", "supplier"]:
    merged[col] = merged[col].fillna("Unknown")
merged = merged.dropna(subset=["order_id", "user_id", "item_id",
                                "quantity", "price_per_unit"])
merged["order_date"]        = pd.to_datetime(merged["order_date"], errors="coerce")
merged["registration_date"] = pd.to_datetime(merged["registration_date"], errors="coerce")
merged["quantity"]          = merged["quantity"].astype(int)
merged["price_per_unit"]    = merged["price_per_unit"].astype(float)
merged["base_price"]        = merged["base_price"].astype(float)
merged["revenue"]           = merged["revenue"].astype(float)
merged["order_day"]         = merged["order_date"].dt.date
merged["weekday"]           = merged["order_date"].dt.day_name()
merged["weekday_num"]       = merged["order_date"].dt.weekday

# --- Фильтры в сайдбаре ---
st.sidebar.header("🔎 Фильтры")
min_date = merged["order_date"].min().date()
max_date = merged["order_date"].max().date()
date_range = st.sidebar.date_input("Диапазон дат",
                                    value=(min_date, max_date),
                                    min_value=min_date, max_value=max_date)
categories = ["Все"] + sorted(merged["category"].unique().tolist())
selected_category = st.sidebar.selectbox("Категория товара", categories)

filtered = merged.copy()
if len(date_range) == 2:
    start, end = date_range
    filtered = filtered[(filtered["order_date"].dt.date >= start) &
                        (filtered["order_date"].dt.date <= end)]
if selected_category != "Все":
    filtered = filtered[filtered["category"] == selected_category]

# --- Вкладки ---
tab_raw, tab_kpi, tab_viz, tab_conclusions = st.tabs(
    ["📋 Сырые данные", "📈 Ключевые показатели",
     "📊 Визуализация", "💡 Аналитические выводы"]
)

with tab_raw:
    st.subheader("Итоговый DataFrame (orders + users + items)")
    st.caption(f"Строк после фильтрации: {len(filtered)}")
    st.dataframe(filtered, use_container_width=True)
    with st.expander("Проверка пропусков"):
        st.write(missing_before[missing_before > 0]
                 if (missing_before > 0).any() else "Пропусков не обнаружено ✅")
    with st.expander("Типы данных"):
        st.write(filtered.dtypes)

with tab_kpi:
    st.subheader("Ключевые показатели эффективности")
    total_orders  = filtered["order_id"].nunique()
    total_revenue = filtered["revenue"].sum()
    unique_users  = filtered["user_id"].nunique()
    avg_check     = total_revenue / total_orders if total_orders > 0 else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🧾 Общее количество заказов", f"{total_orders:,}".replace(",", " "))
    c2.metric("💰 Общая выручка, ₽",          f"{total_revenue:,.2f}".replace(",", " "))
    c3.metric("👥 Уникальных пользователей", f"{unique_users:,}".replace(",", " "))
    c4.metric("🧮 Средний чек, ₽",            f"{avg_check:,.2f}".replace(",", " "))

with tab_viz:
    st.subheader("Визуализация данных")

    st.markdown("### 🏆 Топ-10 товаров по выручке")
    top10 = (filtered.groupby("item_name")["revenue"].sum()
             .sort_values(ascending=False).head(10).sort_values(ascending=True))
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(top10.index, top10.values, color="#4C72B0")
    ax.set_xlabel("Выручка, ₽"); ax.set_title("Топ-10 товаров по выручке")
    for i, v in enumerate(top10.values):
        ax.text(v, i, f" {v:,.0f} ₽".replace(",", " "), va="center", fontsize=9)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    plt.tight_layout(); st.pyplot(fig); plt.close(fig)

    st.markdown("### 🥧 Выручка по категориям товаров")
    cat_rev = filtered.groupby("category")["revenue"].sum().sort_values(ascending=False)
    fig2, ax2 = plt.subplots(figsize=(8, 8))
    ax2.pie(cat_rev.values, labels=cat_rev.index,
            autopct=lambda p: f"{p:.1f}%", startangle=90,
            colors=plt.cm.Set3.colors)
    ax2.set_title("Доля категорий в общей выручке")
    plt.tight_layout(); st.pyplot(fig2); plt.close(fig2)

    st.markdown("### 📅 Количество заказов по дням недели")
    weekday_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    by_weekday = (filtered.groupby("weekday_num")["order_id"].nunique()
                  .reindex(range(7), fill_value=0))
    fig3, ax3 = plt.subplots(figsize=(10, 5))
    ax3.bar(weekday_ru, by_weekday.values, color="#55A868")
    ax3.set_xlabel("День недели"); ax3.set_ylabel("Количество заказов")
    ax3.set_title("Количество заказов по дням недели")
    for i, v in enumerate(by_weekday.values):
        ax3.text(i, v, str(v), ha="center", va="bottom", fontsize=10)
    ax3.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout(); st.pyplot(fig3); plt.close(fig3)

with tab_conclusions:
    st.subheader("Аналитические выводы для руководства")
    if len(filtered) == 0:
        st.warning("Нет данных для выбранных фильтров.")
    else:
        top_cat        = cat_rev.idxmax()
        top_cat_share  = cat_rev.max() / cat_rev.sum() * 100
        top_item       = filtered.groupby("item_name")["revenue"].sum().idxmax()
        top_item_rev   = filtered.groupby("item_name")["revenue"].sum().max()
        peak_day_num   = by_weekday.idxmax()
        peak_day       = weekday_ru[peak_day_num]
        weekend_share  = by_weekday.loc[[5, 6]].sum() / by_weekday.sum() * 100
        avg_check_val  = total_revenue / total_orders

        conclusions_text = """
### 📌 Ключевые выводы

1. **Основная выручка приходится на категорию «{top_cat}»** —
   она формирует **{top_cat_share:.1f}%** общей выручки ({top_cat_rev:,.0f} ₽).

2. **Лидер продаж по выручке — «{top_item}»** с показателем **{top_item_rev:,.0f} ₽**.

3. **Пик заказов наблюдается в {peak_day}**. Доля заказов выходных (Сб–Вс) —
   **{weekend_share:.1f}%** от общего числа.

4. **Средний чек** — **{avg_check_val:,.2f} ₽**. Всего за период оформлено
   **{total_orders}** заказов от **{unique_users}** уникальных пользователей.

5. **Рекомендации:** усилить маркетинг в категории «{top_cat}»;
   стимулировать продажи в «слабые» дни недели; проработать ассортимент
   товаров-локомотивов для роста среднего чека.
""".format(
            top_cat=top_cat, top_cat_share=top_cat_share,
            top_cat_rev=cat_rev.max(), top_item=top_item,
            top_item_rev=top_item_rev, peak_day=peak_day,
            weekend_share=weekend_share, avg_check_val=avg_check_val,
            total_orders=total_orders, unique_users=unique_users,
        )
        st.markdown(conclusions_text)
