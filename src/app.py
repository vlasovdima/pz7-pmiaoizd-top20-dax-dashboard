"""
Веб-приложение дашборда для ПЗ №7 (ПМИАОИЗД).
Отображает интерактивную аналитику Superstore + RFM и каталог всех 20 функций DAX.
"""

from flask import Flask, jsonify, render_template, request

from dax_engine import DaxModel
from prepare_data import generate_balances, load_balances, load_rfm, load_superstore

app = Flask(__name__)

# Загружаем датасеты один раз при старте сервера
orders_df = load_superstore()
rfm_df = load_rfm()
generate_balances()
balances_df = load_balances()
dax_model = DaxModel(orders_df, rfm_df, balances_df)


def _parse_filters(args):
    year = args.get("year", "2018")
    region = args.get("region", "All")
    category = args.get("category", "All")
    date_basis = args.get("date_basis", "Order Date")
    return year, region, category, date_basis


@app.route("/")
def index():
    """Главная страница дашборда."""
    years = sorted(orders_df["Year"].unique().tolist(), reverse=True)
    regions = sorted(orders_df["Region"].unique().tolist())
    categories = sorted(orders_df["Category"].unique().tolist())
    return render_template(
        "dashboard.html",
        years=years,
        regions=regions,
        categories=categories,
    )


@app.route("/api/dashboard")
def api_dashboard():
    """Возвращает рассчитанные DAX-показатели под выбранные срезы."""
    year, region, category, date_basis = _parse_filters(request.args)
    date_col = "Ship Date" if date_basis == "Ship Date" else "Order Date"

    ctx = dax_model._apply_context(orders_df, year=year, region=region, category=category, date_col=date_col)
    net_sales = dax_model.dax_sumx_net_sales(ctx)
    yr, time_series = dax_model.dax_time_intelligence(year=year, region=region, category=category, date_col=date_col)

    selected_regs = [region] if (region and region != "All") else None
    shares = dax_model.dax_region_shares(year=year, category=category, selected_regions=selected_regs, date_col=date_col)
    balances = dax_model.dax_balances_comparison(year=yr, category=category)
    hierarchy = dax_model.dax_isinscope_hierarchy(year=year, region=region, category=category, date_col=date_col)
    userel = dax_model.dax_userelationship_comparison(year=yr, region=region, category=category)
    title_info = dax_model.dax_dynamic_title(region=region, category=category, total_sales=net_sales)
    cust_count = dax_model.dax_values_customers_count(year=year, region=region, category=category, date_col=date_col)
    treatas = dax_model.dax_treatas_cities(year=year, category=category, date_col=date_col)
    rfm_top = dax_model.dax_summarize_addcolumns_rfm(top_n=8)
    catalog = dax_model.build_20_functions_catalog(year=year, region=region, category=category, date_basis=date_basis)

    ytd_total = time_series[-1]["total_ytd"] if time_series else 0.0
    prev_yr_total = sum(x["prev_year_sales"] for x in time_series)
    yoy_diff_pct = round(((net_sales - prev_yr_total) / prev_yr_total * 100.0) if prev_yr_total else 0.0, 1)

    return jsonify({
        "title_info": title_info,
        "kpis": {
            "net_sales_fmt": dax_model.dax_format_number(net_sales, "#,0.00", "ru-RU"),
            "net_sales_short": dax_model.dax_format_number(net_sales, "#,0,,.00M", "ru-RU"),
            "ytd_fmt": dax_model.dax_format_number(ytd_total, "#,0.00", "ru-RU"),
            "prev_yr_fmt": dax_model.dax_format_number(prev_yr_total, "#,0.00", "ru-RU"),
            "yoy_diff_pct": yoy_diff_pct,
            "customers_count": cust_count,
            "orders_count": int(ctx["Order ID"].nunique()),
            "lastnonblank_fmt": dax_model.dax_format_number(balances["lastnonblank"], "#,0.00", "ru-RU"),
            "lastnonblank_date": balances["lastnonblank_date"],
            "closingbalance_fmt": dax_model.dax_format_number(balances["closingbalanceyear"], "#,0.00", "ru-RU"),
        },
        "time_series": time_series,
        "shares": shares,
        "hierarchy": hierarchy,
        "userelationship": userel,
        "treatas": treatas,
        "rfm_top": rfm_top,
        "catalog": catalog,
        "year": yr,
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055, debug=False)
