# ПЗ №7: ТОП-20 функций DAX и аналитический дашборд

- **Дисциплина:** Прикладные методы и алгоритмы обработки и защиты данных
- **Выполнил:** Власов Дмитрий (гр. М3О-236БВ-25)

## Описание проекта
Реализована аналитическая модель и интерактивный веб-дашборд на основе 20 ключевых функций языка DAX по материалам статьи `finalytics.pro/inform/top20-dax/`.

Используемые наборы данных:
- `data/superstore.csv` — транзакции продаж Sample Superstore (9 994 валидных заказа, 2015–2018 гг.).
- `data/rfm_5.csv` — датасет клиентских покупок из ЛР №3 по RFM-анализу (1 000 записей, 150 клиентов).
- `data/balances.csv` — периодические складские остатки с пропуском на 31.12.2018 для демонстрации `LASTNONBLANK` и `CLOSINGBALANCEYEAR`.

## Структура проекта
- `src/prepare_data.py` — загрузка, очистка данных и генерация остатков
- `src/dax_engine.py` — реализация логики всех 20 функций DAX
- `src/app.py` и `src/templates/dashboard.html` — интерактивный веб-дашборд (Flask + Chart.js)
- `docs/dax_measures.dax` — формулы DAX для Power BI Desktop / Power Pivot
- `docs/Отчет_ПЗ7_ПМИАОИЗД_Власов_Дмитрий.docx` — отчёт по ГОСТ 7.32-2017
- `tests/test_dax_functions.py` — автотесты (`pytest`)
- `screenshots/` — скриншоты работающего дашборда

## Быстрый запуск
```bash
pip install -r requirements.txt
python src/app.py
```
После запуска откройте в браузере: `http://127.0.0.1:5055/`

Для запуска тестов:
```bash
pytest tests/test_dax_functions.py -v
```

## Репозиторий
Исходный код проекта доступен на GitHub: https://github.com/vlasovdima/pz7-pmiaoizd-top20-dax-dashboard
