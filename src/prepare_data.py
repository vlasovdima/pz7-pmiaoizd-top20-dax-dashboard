"""
Подготовка и очистка данных для аналитической модели ПЗ №7.
Загружает Superstore, RFM-датасет из ЛР3 и формирует таблицу остатков на складе
с намеренными пропусками дат для корректной проверки LASTNONBLANK и CLOSINGBALANCEYEAR.
"""

import os
import numpy as np
import pandas as pd


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")


def load_superstore(path=None):
    """Загружает и очищает датасет Superstore от пустых строк и битых дат."""
    csv_path = path or os.path.join(DATA_DIR, "superstore.csv")
    df = pd.read_csv(csv_path)

    # В исходном файле в конце присутствуют пустые строки без даты и категории
    df = df.dropna(subset=["Order Date", "Ship Date", "Sales", "Category", "Region"]).copy()

    df["Order Date"] = pd.to_datetime(df["Order Date"], format="mixed")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"], format="mixed")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(1).astype(int)
    df["Sales"] = pd.to_numeric(df["Sales"], errors="coerce").fillna(0.0)
    df["Discount"] = pd.to_numeric(df["Discount"], errors="coerce").fillna(0.0)
    df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce").fillna(0.0)
    df["Year"] = df["Order Date"].dt.year
    df["Ship Year"] = df["Ship Date"].dt.year
    return df


def load_rfm(path=None):
    """Загружает датасет RFM-анализа из ЛР3."""
    csv_path = path or os.path.join(DATA_DIR, "rfm_5.csv")
    df = pd.read_csv(csv_path)
    df = df.dropna(subset=["Дата покупки", "ID клиента", "Сумма покупки"]).copy()
    df["Дата покупки"] = pd.to_datetime(df["Дата покупки"])
    df["Сумма покупки"] = pd.to_numeric(df["Сумма покупки"], errors="coerce").fillna(0.0)
    df["Год"] = df["Дата покупки"].dt.year
    return df


def generate_balances(output_path=None):
    """
    Формирует таблицу складских остатков (balances.csv) по категориям и месяцам 2015-2018.
    В декабре 2018 года последняя запись намеренно ставится на 20 декабря, а не 31-е,
    чтобы наглядно показать разницу между LASTNONBLANK и CLOSINGBALANCEYEAR.
    """
    out = output_path or os.path.join(DATA_DIR, "balances.csv")
    rng = np.random.default_rng(42)

    categories = ["Furniture", "Office Supplies", "Technology"]
    base_stock = {"Furniture": 185000.0, "Office Supplies": 95000.0, "Technology": 240000.0}
    rows = []

    for year in range(2015, 2019):
        for month in range(1, 13):
            # В декабре 2018 остаток зафиксирован 20-го числа (не на конец года),
            # а в остальные месяцы — на последнее число месяца
            if year == 2018 and month == 12:
                dt = pd.Timestamp(year=2018, month=12, day=20)
            else:
                dt = pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)

            for cat in categories:
                # Имитируем сезонные колебания складского остатка
                seasonal = 1.0 + 0.12 * np.sin((month / 12.0) * 2 * np.pi)
                noise = rng.normal(0, 4500)
                val = round(max(15000.0, base_stock[cat] * seasonal + noise + (year - 2015) * 6000), 2)
                rows.append({
                    "Date": dt.strftime("%Y-%m-%d"),
                    "Category": cat,
                    "StockBalance": val,
                })

    bal_df = pd.DataFrame(rows)
    bal_df.to_csv(out, index=False, encoding="utf-8")
    return bal_df


def load_balances(path=None):
    """Загружает таблицу остатков; если файла нет — генерирует автоматически."""
    csv_path = path or os.path.join(DATA_DIR, "balances.csv")
    if not os.path.exists(csv_path):
        generate_balances(csv_path)
    df = pd.read_csv(csv_path)
    df["Date"] = pd.to_datetime(df["Date"])
    df["StockBalance"] = pd.to_numeric(df["StockBalance"], errors="coerce").fillna(0.0)
    return df


if __name__ == "__main__":
    s_df = load_superstore()
    r_df = load_rfm()
    b_df = generate_balances()
    print(f"Superstore: {len(s_df)} строк, годы {sorted(s_df['Year'].unique().tolist())}")
    print(f"RFM: {len(r_df)} строк, клиентов {r_df['ID клиента'].nunique()}")
    print(f"Balances: {len(b_df)} строк")
