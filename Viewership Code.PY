"""
BrightLight Consulting - Remittance case study
Q1: Paid Orders (count, MoM %, YoY %)   Q2: Active Customers, Monthly Repeat Senders, Repeat Rate
Run:  python brightlight_analysis.py  [data_dir] [out_dir]
"""
import sys, itertools, json
import pandas as pd, numpy as np

DATA = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads"
OUT  = sys.argv[2] if len(sys.argv) > 2 else "/mnt/user-data/outputs"
SENTINEL = "1970/01/01 00:00"          # source system's "no date" value

# ---------------------------------------------------------------- 1. LOAD
orders = pd.read_csv(f"{DATA}/Orders.csv")
orders = orders.loc[:, ~orders.columns.str.startswith("Unnamed")]       # 4 empty trailing columns
country = pd.read_csv(f"{DATA}/Country.csv")[["CountryKey", "Country"]]

# ---------------------------------------------------------------- 2. CLEAN
date_cols = ["OrderCreated", "OrderPaid", "OrderCompleted", "OrderCancelled"]
for c in date_cols:
    orders[c] = pd.to_datetime(orders[c].replace(SENTINEL, np.nan), format="%Y/%m/%d %H:%M")

orders = (orders
    .merge(country.rename(columns={"CountryKey": "PayinCountryKey",  "Country": "PayInCountry"}),  on="PayinCountryKey",  how="left")
    .merge(country.rename(columns={"CountryKey": "PayoutCountryKey", "Country": "PayOutCountry"}), on="PayoutCountryKey", how="left"))

# ---------------------------------------------------------------- 3. DATA QUALITY LOG
dq = {
    "rows": len(orders),
    "duplicate_OrderID": int(orders.OrderID.duplicated().sum()),
    "paid": int(orders.OrderPaid.notna().sum()),
    "never_paid": int(orders.OrderPaid.isna().sum()),
    "never_paid_and_cancelled": int((orders.OrderPaid.isna() & orders.OrderCancelled.notna()).sum()),
    "never_paid_not_cancelled": int((orders.OrderPaid.isna() & orders.OrderCancelled.isna()).sum()),
    "paid_and_cancelled": int((orders.OrderPaid.notna() & orders.OrderCancelled.notna()).sum()),
    "paid_not_yet_completed": int((orders.OrderPaid.notna() & orders.OrderCompleted.isna()).sum()),
    "unmapped_country": int(orders.PayInCountry.isna().sum() + orders.PayOutCountry.isna().sum()),
    "min_paid": str(orders.OrderPaid.min()), "max_paid": str(orders.OrderPaid.max()),
}

# ---------------------------------------------------------------- 4. DEFINITIONS (glossary was not supplied - see assumptions)
paid = orders[orders.OrderPaid.notna()].copy()                 # Paid Order  = has an OrderPaid date
paid["Month"] = paid.OrderPaid.dt.to_period("M")
paid["m"] = paid.Month.dt.year * 12 + paid.Month.dt.month      # month ordinal for rolling windows

last_month = paid.Month.max()                                  # anchor = latest month in data
window = pd.period_range(end=last_month, periods=13, freq="M")  # last 13 months
all_months = pd.period_range(paid.Month.min(), last_month, freq="M")

def metrics(df):
    """Monthly metrics for one filter selection (needs full history for MoM / YoY / rolling-12m)."""
    cnt = df.groupby("Month").size().reindex(all_months, fill_value=0)
    out = pd.DataFrame({"PaidOrders": cnt})
    out["PaidOrders_PrevMonth"] = cnt.shift(1)
    out["PaidOrders_PrevYear"]  = cnt.shift(12)
    out["MoM_pct"] = (cnt / cnt.shift(1) - 1) * 100
    out["YoY_pct"] = (cnt / cnt.shift(12) - 1) * 100
    # per-sender orders in month -> transacting & repeat senders
    sm = df.groupby(["Month", "SenderKey"]).size()
    out["TransactingSenders"] = sm.groupby("Month").size().reindex(all_months, fill_value=0)
    out["MonthlyRepeatSenders"] = (sm >= 2).groupby("Month").sum().reindex(all_months, fill_value=0)
    out["RepeatRate_pct"] = out.MonthlyRepeatSenders / out.TransactingSenders * 100
    # Active customers = distinct senders with >=1 paid order in trailing 12 months (incl. current)
    pres = df[["SenderKey", "m"]].drop_duplicates()
    act = []
    for p in all_months:
        mo = p.year * 12 + p.month
        act.append(pres[(pres.m > mo - 12) & (pres.m <= mo)].SenderKey.nunique())
    out["ActiveCustomers"] = act
    out = out.loc[window]
    out.index.name = "Month"
