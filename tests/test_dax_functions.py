"""
Автотесты для проверки всех 20 функций DAX и веб-дашборда ПЗ №7.
"""

import os
import sys

import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from app import app
from dax_engine import DaxModel
from prepare_data import generate_balances, load_balances, load_rfm, load_superstore


@pytest.fixture(scope="module")
def model():
    orders = load_superstore()
    rfm = load_rfm()
    generate_balances()
    balances = load_balances()
    return DaxModel(orders, rfm, balances)


def test_data_cleaning_and_loading(model):
    # В исходном superstore.csv были пустые строки, после очистки должно остаться 9994 заказа
    assert len(model.orders) == 9994
    assert len(model.rfm) == 1000
    assert not model.balances.empty


def test_calculate_vs_keepfilters(model):
    # CALCULATE перезаписывает фильтр Category, поэтому результат > 0
    calc_val = model.dax_calculate_category("Technology", year=2018)
    # Если внешний фильтр = Furniture, KEEPFILTERS должен дать 0.0 (пересечение пустое)
    keep_conflict = model.dax_keepfilters_category("Technology", year=2018, current_category="Furniture")
    keep_match = model.dax_keepfilters_category("Technology", year=2018, current_category="Technology")
    assert calc_val > 0
    assert keep_conflict == 0.0
    assert keep_match == pytest.approx(calc_val, rel=1e-6)


def test_filter_and_sumx(model):
    total = model.dax_sumx_net_sales(model.orders)
    high_val = model.dax_filter_high_value(min_sales=500.0)
    assert 0 < high_val < total


def test_all_removefilters_allselected(model):
    shares_all = model.dax_region_shares(year=2018)
    assert len(shares_all) == 4
    # Сумма долей по ALL и REMOVEFILTERS совпадает и равна 100%
    assert sum(s["share_all_pct"] for s in shares_all) == pytest.approx(100.0, abs=0.1)
    assert sum(s["share_removefilters_pct"] for s in shares_all) == pytest.approx(100.0, abs=0.1)

    # Если выбран только один регион, ALLSELECTED даёт 100%, а ALL сохраняет реальную долю от всех регионов
    shares_one = model.dax_region_shares(year=2018, selected_regions=["West"])
    assert len(shares_one) == 1
    assert shares_one[0]["share_allselected_pct"] == 100.0
    assert shares_one[0]["share_all_pct"] < 100.0


def test_calendar_and_format(model):
    cal = model.dax_calendar()
    assert len(cal) >= 1450
    assert "Weekday" in cal.columns
    assert model.dax_format_number(1234567.89, "#,0.00", "ru-RU") == "1 234 567,89"
    assert model.dax_format_number(None) == "-"


def test_time_intelligence_dateadd_totalytd(model):
    yr, ts = model.dax_time_intelligence(year=2018)
    assert yr == 2018
    assert len(ts) == 12
    # Нарастающий итог должен монотонно не убывать
    for i in range(1, len(ts)):
        assert ts[i]["total_ytd"] >= ts[i - 1]["total_ytd"]
    assert sum(x["prev_year_sales"] for x in ts) > 0


def test_lastnonblank_vs_closingbalanceyear(model):
    # Для 2018 года последняя дата в balances — 20 декабря, поэтому CLOSINGBALANCEYEAR = 0, а LASTNONBLANK > 0
    res_2018 = model.dax_balances_comparison(year=2018)
    assert res_2018["lastnonblank"] > 0
    assert res_2018["lastnonblank_date"] == "2018-12-20"
    assert res_2018["closingbalanceyear"] == 0.0

    # Для 2017 года запись на 31 декабря есть, оба показателя совпадают
    res_2017 = model.dax_balances_comparison(year=2017)
    assert res_2017["closingbalanceyear"] == res_2017["lastnonblank"]


def test_treatas_values_selectedvalue_hasonevalue(model):
    tr = model.dax_treatas_cities(["New York City", "Seattle"], year=2018)
    assert tr["net_sales"] > 0
    assert tr["orders_count"] > 0

    cust_cnt = model.dax_values_customers_count(year=2018)
    assert cust_cnt > 100

    t_all = model.dax_dynamic_title(region="All", category="All", total_sales=1000.0)
    assert t_all["has_one_region"] is False
    assert "Все регионы" in t_all["title"]

    t_one = model.dax_dynamic_title(region="West", category="Technology", total_sales=500.0)
    assert t_one["has_one_region"] is True
    assert "West" in t_one["title"]


def test_isinscope_userelationship_summarize_addcolumns(model):
    tree = model.dax_isinscope_hierarchy(year=2018)
    assert len(tree) == 3
    assert all(len(c["children"]) > 0 for c in tree)

    ur = model.dax_userelationship_comparison(year=2018)
    assert ur["by_order_date"] != ur["by_ship_date"]

    rfm_rows = model.dax_summarize_addcolumns_rfm(top_n=5)
    assert len(rfm_rows) == 5
    assert all(r["avg_check"] > 0 for r in rfm_rows)

    catalog = model.build_20_functions_catalog(year=2018)
    assert len(catalog) == 20


def test_flask_dashboard_endpoints():
    client = app.test_client()
    r1 = client.get("/")
    assert r1.status_code == 200
    r2 = client.get("/api/dashboard?year=2018&region=West&category=All&date_basis=Ship%20Date")
    assert r2.status_code == 200
    data = r2.get_json()
    assert len(data["catalog"]) == 20
    assert data["title_info"]["selected_region"] == "West"
