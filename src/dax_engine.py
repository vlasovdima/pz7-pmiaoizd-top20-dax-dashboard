"""
Движок расчёта 20 ключевых функций DAX (по статье finalytics.pro/inform/top20-dax/)
на данных Superstore, RFM (ЛР3) и складских остатков.
"""

import pandas as pd


class DaxModel:
    """Аналитическая модель данных и реализация 20 формул DAX."""

    def __init__(self, orders_df, rfm_df, balances_df):
        self.orders = orders_df
        self.rfm = rfm_df
        self.balances = balances_df

    # 7. CALENDAR: формирование непрерывного справочника дат
    def dax_calendar(self, start_date=None, end_date=None):
        """Аналог CALENDAR(DATE(start), DATE(end)) с расчётом атрибутов через FORMAT."""
        s_dt = pd.to_datetime(start_date) if start_date else self.orders["Order Date"].min()
        e_dt = pd.to_datetime(end_date) if end_date else self.orders["Order Date"].max()
        dates = pd.date_range(start=s_dt, end=e_dt, freq="D")
        cal = pd.DataFrame({"Date": dates})
        cal["Year"] = cal["Date"].dt.year
        cal["Quarter"] = "Q" + cal["Date"].dt.quarter.astype(str)
        cal["MonthNum"] = cal["Date"].dt.month
        # 8. FORMAT: форматирование даты (аналог FORMAT([Date], "MMM", "ru-RU") и "DDD")
        cal["MonthName"] = cal["Date"].apply(lambda d: self.dax_format_date(d, "MMM", "ru-RU"))
        cal["Weekday"] = cal["Date"].apply(lambda d: self.dax_format_date(d, "DDD", "ru-RU"))
        return cal

    # 8. FORMAT: текстовое форматирование чисел и дат с локалью
    @staticmethod
    def dax_format_number(value, fmt="#,0.00", locale="ru-RU"):
        """Форматирует число в строку по шаблону DAX FORMAT."""
        if value is None or pd.isna(value):
            return "-"
        val = float(value)
        if fmt == "#,0,,.00M":
            scaled = val / 1_000_000.0
            s = f"{scaled:,.2f}M"
        elif fmt == "#,0":
            s = f"{val:,.0f}"
        else:
            s = f"{val:,.2f}"

        if locale == "ru-RU":
            # В русской локали разделитель тысяч — пробел, десятичный — запятая
            s = s.replace(",", " ").replace(".", ",")
        return s

    @staticmethod
    def dax_format_date(dt, fmt="DDD", locale="ru-RU"):
        """Форматирует дату: сокращённый день недели или месяц."""
        ts = pd.Timestamp(dt)
        days_ru = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
        days_en = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        months_ru = [
            "янв", "фев", "мар", "апр", "май", "июн",
            "июл", "авг", "сен", "окт", "ноя", "дек",
        ]
        months_en = [
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        ]
        if fmt == "DDD":
            return days_ru[ts.weekday()] if locale == "ru-RU" else days_en[ts.weekday()]
        if fmt == "MMM":
            return months_ru[ts.month - 1] if locale == "ru-RU" else months_en[ts.month - 1]
        if fmt == "YYYY-MM":
            return ts.strftime("%Y-%m")
        return ts.strftime("%d.%m.%Y")

    def _apply_context(self, df, year=None, region=None, category=None, date_col="Order Date"):
        """Вспомогательная фильтрация таблицы по текущему контексту отчёта."""
        res = df
        if year is not None and year != "All":
            res = res[res[date_col].dt.year == int(year)]
        if region is not None and region != "All":
            res = res[res["Region"] == region]
        if category is not None and category != "All":
            res = res[res["Category"] == category]
        return res

    # 6. SUMX: построчный итератор выручки с учётом скидки
    @staticmethod
    def dax_sumx_net_sales(df):
        """SUMX(Orders, Orders[Sales] * (1 - Orders[Discount])) — построчный расчёт чистой выручки."""
        if df.empty:
            return 0.0
        return float((df["Sales"] * (1.0 - df["Discount"])).sum())

    # 1. CALCULATE: вычисление меры с переопределением контекста фильтра
    def dax_calculate_category(self, target_category="Technology", year=None, region=None, date_col="Order Date"):
        """
        CALCULATE([Net Sales], Orders[Category] = "Technology").
        Особенность CALCULATE без KEEPFILTERS: он перезаписывает фильтр по Category,
        поэтому даже если в таблице выбрана другая категория, покажет выручку Technology.
        """
        ctx = self._apply_context(self.orders, year=year, region=region, category=None, date_col=date_col)
        filtered = ctx[ctx["Category"] == target_category]
        return self.dax_sumx_net_sales(filtered)

    # 2. KEEPFILTERS: сохранение существующих фильтров без перезаписи
    def dax_keepfilters_category(self, target_category="Technology", year=None, region=None, current_category="All", date_col="Order Date"):
        """
        CALCULATE([Net Sales], KEEPFILTERS(Orders[Category] = "Technology")).
        В отличие от чистого CALCULATE, если строка/срез уже отфильтрован на Furniture,
        пересечение с Technology даст пустой результат (0.0), а не перезапишет строку.
        """
        ctx = self._apply_context(self.orders, year=year, region=region, category=current_category, date_col=date_col)
        filtered = ctx[ctx["Category"] == target_category]
        return self.dax_sumx_net_sales(filtered)

    # 3. FILTER: табличный итератор с произвольным условием
    def dax_filter_high_value(self, min_sales=500.0, year=None, region=None, category=None, date_col="Order Date"):
        """
        CALCULATE([Net Sales], FILTER(Orders, Orders[Sales] >= 500 && Orders[Profit] > 0)).
        Отбирает только прибыльные крупные заказы.
        """
        ctx = self._apply_context(self.orders, year=year, region=region, category=category, date_col=date_col)
        iterated = ctx[(ctx["Sales"] >= float(min_sales)) & (ctx["Profit"] > 0)]
        return self.dax_sumx_net_sales(iterated)

    # 4. ALL / ALLSELECTED и 5. REMOVEFILTERS: расчёт доли региона от итога
    def dax_region_shares(self, year=None, category=None, selected_regions=None, date_col="Order Date"):
        """
        Считает долю каждого региона:
        - Share_ALL: DIVIDE([Net Sales], CALCULATE([Net Sales], ALL(Orders[Region])))
        - Share_REMOVEFILTERS: то же самое через REMOVEFILTERS(Orders[Region])
        - Share_ALLSELECTED: доля от суммы только выбранных в срезе регионов.
        """
        base = self._apply_context(self.orders, year=year, region=None, category=category, date_col=date_col)
        total_all = self.dax_sumx_net_sales(base)

        active_regions = selected_regions if selected_regions else sorted(self.orders["Region"].unique().tolist())
        selected_df = base[base["Region"].isin(active_regions)]
        total_selected = self.dax_sumx_net_sales(selected_df)

        rows = []
        for reg in active_regions:
            reg_val = self.dax_sumx_net_sales(selected_df[selected_df["Region"] == reg])
            rows.append({
                "region": reg,
                "net_sales": round(reg_val, 2),
                "share_all_pct": round((reg_val / total_all * 100.0) if total_all else 0.0, 2),
                "share_removefilters_pct": round((reg_val / total_all * 100.0) if total_all else 0.0, 2),
                "share_allselected_pct": round((reg_val / total_selected * 100.0) if total_selected else 0.0, 2),
            })
        return rows

    # 9. DATEADD и 10. TOTALYTD: временная аналитика по месяцам
    def dax_time_intelligence(self, year=2018, region=None, category=None, date_col="Order Date"):
        """
        Возвращает помесячную динамику за выбранный год:
        - monthly_sales: продажи месяца
        - total_ytd: TOTALYTD([Net Sales], Calendar[Date]) — нарастающий итог с начала года
        - prev_year_sales: CALCULATE([Net Sales], DATEADD(Calendar[Date], -1, YEAR))
        """
        yr = int(year) if (year is not None and year != "All") else int(self.orders[date_col].dt.year.max())
        cur_df = self._apply_context(self.orders, year=yr, region=region, category=category, date_col=date_col)
        prev_df = self._apply_context(self.orders, year=yr - 1, region=region, category=category, date_col=date_col)

        result = []
        ytd_acc = 0.0
        for m in range(1, 13):
            m_cur = cur_df[cur_df[date_col].dt.month == m]
            m_prev = prev_df[prev_df[date_col].dt.month == m]
            val_cur = self.dax_sumx_net_sales(m_cur)
            val_prev = self.dax_sumx_net_sales(m_prev)
            ytd_acc += val_cur
            result.append({
                "month": m,
                "month_name": self.dax_format_date(pd.Timestamp(yr, m, 1), "MMM", "ru-RU"),
                "monthly_sales": round(val_cur, 2),
                "total_ytd": round(ytd_acc, 2),
                "prev_year_sales": round(val_prev, 2),
            })
        return yr, result

    # 11. LASTNONBLANK и 12. CLOSINGBALANCEYEAR: полуаддитивные остатки
    def dax_balances_comparison(self, year=2018, category=None):
        """
        Сравнивает LASTNONBLANK и CLOSINGBALANCEYEAR на таблице складских остатков.
        В декабре 2018 года запись есть только на 20 декабря, а на 31 декабря — пусто.
        Поэтому CLOSINGBALANCEYEAR вернёт None/0, а LASTNONBLANK найдёт последний непустой остаток.
        """
        yr = int(year) if (year is not None and year != "All") else int(self.balances["Date"].dt.year.max())
        df = self.balances[self.balances["Date"].dt.year == yr]
        if category and category != "All":
            df = df[df["Category"] == category]

        if df.empty:
            return {"year": yr, "lastnonblank": 0.0, "lastnonblank_date": None, "closingbalanceyear": 0.0}

        # LASTNONBLANK: берём максимальную дату, на которую есть непустой остаток
        last_date = df["Date"].max()
        last_non_blank_val = float(df[df["Date"] == last_date]["StockBalance"].sum())

        # CLOSINGBALANCEYEAR: ищем строго на 31 декабря выбранного года
        year_end = pd.Timestamp(year=yr, month=12, day=31)
        exact_end_df = df[df["Date"] == year_end]
        closing_val = float(exact_end_df["StockBalance"].sum()) if not exact_end_df.empty else 0.0

        return {
            "year": yr,
            "lastnonblank": round(last_non_blank_val, 2),
            "lastnonblank_date": last_date.strftime("%Y-%m-%d"),
            "closingbalanceyear": round(closing_val, 2),
        }

    # 13. TREATAS: виртуальный фильтр по несвязанному списку городов
    def dax_treatas_cities(self, cities=None, year=None, category=None, date_col="Order Date"):
        """
        CALCULATE([Net Sales], TREATAS({"New York City", "Los Angeles", "Seattle"}, Orders[City])).
        Применяет таблицу значений как фильтр без физической связи в модели.
        """
        target_cities = cities or ["New York City", "Los Angeles", "Seattle"]
        ctx = self._apply_context(self.orders, year=year, region=None, category=category, date_col=date_col)
        filtered = ctx[ctx["City"].isin(target_cities)]
        return {
            "cities": target_cities,
            "net_sales": round(self.dax_sumx_net_sales(filtered), 2),
            "orders_count": int(filtered["Order ID"].nunique()),
        }

    # 14. VALUES: уникальные значения в текущем контексте фильтра
    def dax_values_customers_count(self, year=None, region=None, category=None, date_col="Order Date"):
        """COUNTROWS(VALUES(Orders[Customer ID])) — число уникальных клиентов в контексте."""
        ctx = self._apply_context(self.orders, year=year, region=region, category=category, date_col=date_col)
        unique_customers = ctx["Customer ID"].dropna().unique()
        return int(len(unique_customers))

    # 15. SELECTEDVALUE и 16. HASONEVALUE: динамический заголовок отчёта
    @staticmethod
    def dax_dynamic_title(region="All", category="All", total_sales=0.0):
        """
        Имитирует:
        IF(HASONEVALUE(Orders[Region]), SELECTEDVALUE(Orders[Region]), "Все регионы")
        """
        has_one_reg = region is not None and region != "All"
        has_one_cat = category is not None and category != "All"
        reg_label = region if has_one_reg else "Все регионы"
        cat_label = category if has_one_cat else "Все категории"
        formatted_sales = DaxModel.dax_format_number(total_sales, "#,0.00", "ru-RU")
        return {
            "has_one_region": has_one_reg,
            "selected_region": reg_label,
            "has_one_category": has_one_cat,
            "selected_category": cat_label,
            "title": f"Продажи ({reg_label} / {cat_label}): {formatted_sales} $",
        }

    # 17. ISINSCOPE: управление расчётами на уровнях иерархии
    def dax_isinscope_hierarchy(self, year=None, region=None, category=None, date_col="Order Date"):
        """
        SWITCH(TRUE(),
            ISINSCOPE(Orders[Sub-Category]), [Net Sales],
            ISINSCOPE(Orders[Category]), [Net Sales] (итог по категории),
            "Итог по всем категориям"
        )
        """
        ctx = self._apply_context(self.orders, year=year, region=region, category=category, date_col=date_col)
        total = self.dax_sumx_net_sales(ctx)
        tree = []
        for cat, cat_grp in ctx.groupby("Category"):
            cat_sales = self.dax_sumx_net_sales(cat_grp)
            subs = []
            for sub, sub_grp in cat_grp.groupby("Sub-Category"):
                subs.append({
                    "scope": "Sub-Category",
                    "name": sub,
                    "net_sales": round(self.dax_sumx_net_sales(sub_grp), 2),
                    "profit": round(float(sub_grp["Profit"].sum()), 2),
                })
            subs.sort(key=lambda x: x["net_sales"], reverse=True)
            tree.append({
                "scope": "Category",
                "name": cat,
                "net_sales": round(cat_sales, 2),
                "share_pct": round((cat_sales / total * 100.0) if total else 0.0, 2),
                "children": subs[:5],
            })
        tree.sort(key=lambda x: x["net_sales"], reverse=True)
        return tree

    # 18. USERELATIONSHIP: сравнение расчёта по дате заказа и дате отгрузки
    def dax_userelationship_comparison(self, year=2018, region=None, category=None):
        """
        Сравнивает активную связь (Order Date) и неактивную связь (Ship Date),
        активируемую через USERELATIONSHIP(Orders[Ship Date], Calendar[Date]).
        """
        yr = int(year) if (year is not None and year != "All") else int(self.orders["Order Date"].dt.year.max())
        by_order = self._apply_context(self.orders, year=yr, region=region, category=category, date_col="Order Date")
        by_ship = self._apply_context(self.orders, year=yr, region=region, category=category, date_col="Ship Date")
        return {
            "year": yr,
            "by_order_date": round(self.dax_sumx_net_sales(by_order), 2),
            "by_ship_date": round(self.dax_sumx_net_sales(by_ship), 2),
            "orders_count_order_date": int(by_order["Order ID"].nunique()),
            "orders_count_ship_date": int(by_ship["Order ID"].nunique()),
        }

    # 19. ADDCOLUMNS и 20. SUMMARIZE: сводная таблица по RFM-датасету из ЛР3
    def dax_summarize_addcolumns_rfm(self, top_n=10):
        """
        ADDCOLUMNS(
            SUMMARIZE(RFM, RFM[ID клиента], "Frequency", COUNTROWS(RFM), "Monetary", SUM(RFM[Сумма покупки])),
            "AvgCheck", DIVIDE([Monetary], [Frequency]),
            "Segment", IF([Monetary] >= 25000 && [Frequency] >= 8, "VIP", "Стандарт")
        )
        """
        if self.rfm.empty:
            return []
        summary = (
            self.rfm.groupby("ID клиента", as_index=False)
            .agg(
                Frequency=("Сумма покупки", "count"),
                Monetary=("Сумма покупки", "sum"),
                LastDate=("Дата покупки", "max"),
            )
        )
        # ADDCOLUMNS: добавляем вычисляемые столбцы поверх сгруппированной таблицы
        summary["AvgCheck"] = (summary["Monetary"] / summary["Frequency"]).round(2)
        summary["Segment"] = summary.apply(
            lambda r: "VIP" if (r["Monetary"] >= 25000 and r["Frequency"] >= 8) else (
                "Лояльный" if r["Frequency"] >= 6 else "Стандарт"
            ),
            axis=1,
        )
        summary = summary.sort_values("Monetary", ascending=False).head(top_n)
        records = []
        for _, r in summary.iterrows():
            records.append({
                "client_id": r["ID клиента"],
                "frequency": int(r["Frequency"]),
                "monetary": round(float(r["Monetary"]), 2),
                "avg_check": float(r["AvgCheck"]),
                "last_date": r["LastDate"].strftime("%Y-%m-%d"),
                "segment": r["Segment"],
            })
        return records

    def build_20_functions_catalog(self, year=2018, region="All", category="All", date_basis="Order Date"):
        """Собирает единый справочник всех 20 функций DAX с формулами и живыми результатами."""
        date_col = "Ship Date" if date_basis == "Ship Date" else "Order Date"
        ctx = self._apply_context(self.orders, year=year, region=region, category=category, date_col=date_col)
        net_sales = self.dax_sumx_net_sales(ctx)
        yr, time_series = self.dax_time_intelligence(year=year, region=region, category=category, date_col=date_col)
        shares = self.dax_region_shares(year=year, category=category, date_col=date_col)
        bal = self.dax_balances_comparison(year=yr, category=category)
        treatas = self.dax_treatas_cities(year=year, category=category, date_col=date_col)
        cust_cnt = self.dax_values_customers_count(year=year, region=region, category=category, date_col=date_col)
        title_info = self.dax_dynamic_title(region=region, category=category, total_sales=net_sales)
        hierarchy = self.dax_isinscope_hierarchy(year=year, region=region, category=category, date_col=date_col)
        userel = self.dax_userelationship_comparison(year=yr, region=region, category=category)
        rfm_top = self.dax_summarize_addcolumns_rfm(top_n=5)
        cal = self.dax_calendar()

        calc_tech = self.dax_calculate_category("Technology", year=year, region=region, date_col=date_col)
        keep_tech = self.dax_keepfilters_category("Technology", year=year, region=region, current_category=category, date_col=date_col)
        high_val = self.dax_filter_high_value(500.0, year=year, region=region, category=category, date_col=date_col)

        ytd_end = time_series[-1]["total_ytd"] if time_series else 0.0
        prev_yr_total = sum(x["prev_year_sales"] for x in time_series)
        first_share = shares[0] if shares else {"region": "-", "share_all_pct": 0.0, "share_removefilters_pct": 0.0}

        return [
            {
                "num": 1, "name": "CALCULATE", "group": "Часто применяемые (1–10)",
                "desc": "Вычисляет выражение в изменённом контексте фильтра (перезаписывает текущий фильтр по категории).",
                "dax": 'Выручка Tech = CALCULATE([Чистая выручка], Orders[Category] = "Technology")',
                "result": f"{self.dax_format_number(calc_tech)} $",
            },
            {
                "num": 2, "name": "KEEPFILTERS", "group": "Часто применяемые (1–10)",
                "desc": "Модификатор CALCULATE: сохраняет внешний фильтр вместо перезаписи (при выборе Furniture вернёт 0).",
                "dax": 'Выручка Tech KF = CALCULATE([Чистая выручка], KEEPFILTERS(Orders[Category] = "Technology"))',
                "result": f"{self.dax_format_number(keep_tech)} $",
            },
            {
                "num": 3, "name": "FILTER", "group": "Часто применяемые (1–10)",
                "desc": "Табличный итератор для сложного отбора строк (крупные прибыльные заказы от 500 $).",
                "dax": "Крупные заказы = CALCULATE([Чистая выручка], FILTER(Orders, Orders[Sales] >= 500 && Orders[Profit] > 0))",
                "result": f"{self.dax_format_number(high_val)} $",
            },
            {
                "num": 4, "name": "ALL", "group": "Часто применяемые (1–10)",
                "desc": "Снимает фильтры со столбца/таблицы для расчёта доли от общего итога.",
                "dax": "Доля, % = DIVIDE([Чистая выручка], CALCULATE([Чистая выручка], ALL(Orders[Region])))",
                "result": f"{first_share['region']}: {first_share['share_all_pct']}%",
            },
            {
                "num": 5, "name": "REMOVEFILTERS", "group": "Часто применяемые (1–10)",
                "desc": "Явно удаляет фильтры в CALCULATE (современный читаемый аналог ALL внутри CALCULATE).",
                "dax": "Доля RF, % = DIVIDE([Чистая выручка], CALCULATE([Чистая выручка], REMOVEFILTERS(Orders[Region])))",
                "result": f"{first_share['region']}: {first_share['share_removefilters_pct']}%",
            },
            {
                "num": 6, "name": "SUMX", "group": "Часто применяемые (1–10)",
                "desc": "Построчный итератор: вычисляет чистую выручку с учётом скидки по каждой строке и суммирует.",
                "dax": "Чистая выручка = SUMX(Orders, Orders[Sales] * (1 - Orders[Discount]))",
                "result": f"{self.dax_format_number(net_sales)} $",
            },
            {
                "num": 7, "name": "CALENDAR", "group": "Часто применяемые (1–10)",
                "desc": "Генерирует непрерывный справочник дат для функций временной аналитики.",
                "dax": "Календарь = CALENDAR(MIN(Orders[Order Date]), MAX(Orders[Order Date]))",
                "result": f"{len(cal)} дней ({cal['Date'].min().strftime('%Y-%m-%d')} .. {cal['Date'].max().strftime('%Y-%m-%d')})",
            },
            {
                "num": 8, "name": "FORMAT", "group": "Часто применяемые (1–10)",
                "desc": "Преобразует числа и даты в отформатированный текст с нужной локалью (ru-RU).",
                "dax": 'Формат суммы = FORMAT([Чистая выручка], "#,0,,.00M", "ru-RU")',
                "result": self.dax_format_number(net_sales, "#,0,,.00M", "ru-RU"),
            },
            {
                "num": 9, "name": "DATEADD", "group": "Часто применяемые (1–10)",
                "desc": "Смещает даты на заданный интервал (сравнение с аналогичным периодом прошлого года).",
                "dax": "Продажи ПГ = CALCULATE([Чистая выручка], DATEADD('Календарь'[Date], -1, YEAR))",
                "result": f"{yr - 1} г.: {self.dax_format_number(prev_yr_total)} $",
            },
            {
                "num": 10, "name": "TOTALYTD", "group": "Часто применяемые (1–10)",
                "desc": "Вычисляет нарастающий итог показателя с начала года.",
                "dax": "Выручка YTD = TOTALYTD([Чистая выручка], 'Календарь'[Date])",
                "result": f"{yr} YTD: {self.dax_format_number(ytd_end)} $",
            },
            {
                "num": 11, "name": "LASTNONBLANK", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Находит последнее непустое значение остатка на складе (работает даже при пропусках на 31 декабря).",
                "dax": "Остаток LNB = CALCULATE(SUM(Balances[StockBalance]), LASTNONBLANK('Календарь'[Date], CALCULATE(SUM(Balances[StockBalance]))))",
                "result": f"{self.dax_format_number(bal['lastnonblank'])} $ (на {bal['lastnonblank_date']})",
            },
            {
                "num": 12, "name": "CLOSINGBALANCEYEAR", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Возвращает остаток строго на последнюю дату года (31 декабря). При отсутствии записи вернёт 0.",
                "dax": "Остаток на конец года = CLOSINGBALANCEYEAR(SUM(Balances[StockBalance]), 'Календарь'[Date])",
                "result": f"{self.dax_format_number(bal['closingbalanceyear'])} $",
            },
            {
                "num": 13, "name": "TREATAS", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Применяет виртуальную таблицу значений как фильтр к несвязанному столбцу (топ-3 города).",
                "dax": 'Топ-города = CALCULATE([Чистая выручка], TREATAS({"New York City", "Los Angeles", "Seattle"}, Orders[City]))',
                "result": f"{self.dax_format_number(treatas['net_sales'])} $ ({treatas['orders_count']} зак.)",
            },
            {
                "num": 14, "name": "VALUES", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Возвращает таблицу уникальных значений столбца с учётом текущих фильтров.",
                "dax": "Уникальных клиентов = COUNTROWS(VALUES(Orders[Customer ID]))",
                "result": f"{cust_cnt} клиентов",
            },
            {
                "num": 15, "name": "SELECTEDVALUE", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Возвращает выбранное значение среза или запасной текст, если выбрано несколько значений.",
                "dax": 'Регион = SELECTEDVALUE(Orders[Region], "Все регионы")',
                "result": title_info["selected_region"],
            },
            {
                "num": 16, "name": "HASONEVALUE", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Проверяет, отфильтрован ли столбец до одного значения, для формирования заголовков.",
                "dax": 'Заголовок = IF(HASONEVALUE(Orders[Region]), SELECTEDVALUE(Orders[Region]), "Все регионы")',
                "result": f"{'TRUE' if title_info['has_one_region'] else 'FALSE'} ({title_info['selected_region']})",
            },
            {
                "num": 17, "name": "ISINSCOPE", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Определяет текущий уровень иерархии (Категория → Подкатегория) для управления итогами.",
                "dax": 'Уровень = SWITCH(TRUE(), ISINSCOPE(Orders[Sub-Category]), [Чистая выручка], ISINSCOPE(Orders[Category]), "Категория", "Итог")',
                "result": f"Лидер: {hierarchy[0]['name']} ({self.dax_format_number(hierarchy[0]['net_sales'])} $)" if hierarchy else "-",
            },
            {
                "num": 18, "name": "USERELATIONSHIP", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Активирует неактивную связь (расчёт выручки по дате отгрузки вместо даты заказа).",
                "dax": "Выручка по отгрузке = CALCULATE([Чистая выручка], USERELATIONSHIP(Orders[Ship Date], 'Календарь'[Date]))",
                "result": f"Заказ: {self.dax_format_number(userel['by_order_date'])} $ / Отгрузка: {self.dax_format_number(userel['by_ship_date'])} $",
            },
            {
                "num": 19, "name": "ADDCOLUMNS", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Добавляет вычисляемые столбцы (средний чек, сегмент) к таблице RFM-клиентов.",
                "dax": 'ADDCOLUMNS(SUMMARIZE(RFM, RFM[ID клиента], ...), "Средний чек", DIVIDE([Monetary], [Frequency]))',
                "result": f"Топ-1: {rfm_top[0]['client_id']} (чек {rfm_top[0]['avg_check']} ₽)" if rfm_top else "-",
            },
            {
                "num": 20, "name": "SUMMARIZE", "group": "Развёрнутая аналитика (11–20)",
                "desc": "Группирует таблицу транзакций RFM по ID клиента с подсчётом частоты и суммы покупок.",
                "dax": 'SUMMARIZE(RFM, RFM[ID клиента], "Frequency", COUNTROWS(RFM), "Monetary", SUM(RFM[Сумма покупки]))',
                "result": f"{self.rfm['ID клиента'].nunique()} клиентов сгруппировано",
            },
        ]
