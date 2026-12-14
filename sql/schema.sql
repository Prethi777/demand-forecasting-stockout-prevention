-- SQLite relational schema for M5 Store CA_1 Top-100 Items

PRAGMA foreign_keys = OFF;

DROP TABLE IF EXISTS daily_sales;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS calendar;

CREATE TABLE calendar (
    d TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    wm_yr_wk INTEGER NOT NULL,
    weekday TEXT NOT NULL,
    wday INTEGER NOT NULL,
    month INTEGER NOT NULL,
    year INTEGER NOT NULL,
    event_name_1 TEXT,
    event_type_1 TEXT,
    event_name_2 TEXT,
    event_type_2 TEXT,
    snap_ca INTEGER NOT NULL,
    snap_tx INTEGER NOT NULL,
    snap_wi INTEGER NOT NULL
);

CREATE TABLE items (
    item_id TEXT PRIMARY KEY,
    dept_id TEXT NOT NULL,
    cat_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    state_id TEXT NOT NULL,
    total_units_sold INTEGER NOT NULL,
    zero_sales_days INTEGER NOT NULL,
    pct_zero_days REAL NOT NULL
);

CREATE TABLE daily_sales (
    item_id TEXT NOT NULL,
    d TEXT NOT NULL,
    date TEXT NOT NULL,
    sales INTEGER NOT NULL,
    sell_price REAL,
    PRIMARY KEY (item_id, d)
);

CREATE INDEX idx_daily_sales_date ON daily_sales(date);
CREATE INDEX idx_daily_sales_item ON daily_sales(item_id);
CREATE INDEX idx_calendar_wk ON calendar(wm_yr_wk);
CREATE INDEX idx_calendar_wday ON calendar(wday);
