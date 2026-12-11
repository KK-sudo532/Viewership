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
    return out

# ---------------------------------------------------------------- 5. RUN FOR EVERY SLICER COMBINATION
payins  = sorted(paid.PayInCountry.unique())
payouts = sorted(paid.PayOutCountry.unique())
rows = []
for pin, pout in itertools.product(["All"] + payins, ["All"] + payouts):
    d = paid
    if pin  != "All": d = d[d.PayInCountry  == pin]
    if pout != "All": d = d[d.PayOutCountry == pout]
    if d.empty: continue
    m = metrics(d).reset_index()
    m.insert(0, "PayOutCountry", pout); m.insert(0, "PayInCountry", pin)
    rows.append(m)
res = pd.concat(rows, ignore_index=True)
res["Month"] = res.Month.astype(str)
res.to_csv(f"{OUT}/results_all_slicer_combinations.csv", index=False)

# like-for-like check for the partial last month (1st..same day-of-month in prior year)
# extract is complete only up to the last OrderCreated date (paid dates trail off after it: 12-Apr=295, 13-Apr=21, 14-Apr=2)
cut = orders.OrderCreated.max().normalize()
ly_cut = cut - pd.DateOffset(years=1)
lfl = {"cutoff": str(cut.date()),
       "this_year_MTD": int(((paid.Month == last_month) & (paid.OrderPaid <= cut)).sum()),
       "last_year_same_days": int(((paid.Month == last_month - 12) & (paid.OrderPaid <= ly_cut)).sum())}
lfl["LFL_YoY_pct"] = round((lfl["this_year_MTD"] / lfl["last_year_same_days"] - 1) * 100, 1)

json.dump({"data_quality": dq, "partial_month_like_for_like": lfl,
           "window": [str(window[0]), str(window[-1])]}, open(f"{OUT}/data_quality_log.json", "w"), indent=2)

# ---------------------------------------------------------------- 6. HEADLINE OUTPUT
head = res[(res.PayInCountry == "All") & (res.PayOutCountry == "All")]
pd.set_option("display.width", 250)
print(json.dumps(dq, indent=1)); print(lfl)
print(head.drop(columns=["PayInCountry", "PayOutCountry"]).round(1).to_string(index=False))
