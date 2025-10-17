import csv
import json
import os
from collections import defaultdict, Counter

DATA_REVIEWS = "sde2_reviews.csv"
DATA_RETURNS = "sde2_returns.csv"
DATA_SALES = "sde2_sales.csv"
DATA_JSON = "sde2_merchtech_dataset.txt"
OUT_DIR = "output"

NEGATIVE_WORDS = {
    "defective": "Improve QC and testing",
    "damaged": "Fix packaging/handling",
    "late": "Work with courier on SLA",
    "wrong": "Check listing mapping and picking",
    "mismatch": "Improve size/color info",
    "size": "Improve size chart",
    "color": "Update photos and color options",
    "not as described": "Rewrite product description",
    "uncomfortable": "Review product design",
}


def load_product_names(path):
    names = {}
    if not os.path.exists(path):
        return names
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
        data = None
        try:
            data = json.loads(text)
        except Exception:
            # If missing leading '{', try to add it
            stripped = text.lstrip()
            if stripped and stripped[0] != '{':
                try:
                    data = json.loads("{" + text)
                except Exception:
                    data = None
        if data is None:
            return names
    products = data.get("products", [])
    for p in products:
        asin = p.get("asin")
        name = p.get("product")
        if asin and name:
            names[asin] = name
    return names


def load_reviews(path):
    by_asin = defaultdict(list)
    if not os.path.exists(path):
        return by_asin
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            asin = row.get("asin")
            txt = (row.get("review_text") or "").strip()
            try:
                rating = float(row.get("rating"))
            except Exception:
                rating = None
            if asin:
                by_asin[asin].append({"text": txt, "rating": rating})
    return by_asin


def load_returns(path):
    by_asin = defaultdict(Counter)
    if not os.path.exists(path):
        return by_asin
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            asin = row.get("asin")
            reason = (row.get("return_reason") or "").strip()
            try:
                c = int(row.get("count") or 0)
            except Exception:
                c = 0
            if asin and reason:
                by_asin[asin][reason] += c
    return by_asin


def load_sales(path):
    by_asin = defaultdict(list)
    if not os.path.exists(path):
        return by_asin
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            asin = row.get("asin")
            try:
                week = int(row.get("week") or 0)
            except Exception:
                week = 0
            try:
                units = int(row.get("units_sold") or 0)
            except Exception:
                units = 0
            try:
                gmv = float(row.get("gmv") or 0)
            except Exception:
                gmv = 0.0
            try:
                refunds = int(row.get("refunds") or 0)
            except Exception:
                refunds = 0
            if asin:
                by_asin[asin].append({
                    "week": week,
                    "units": units,
                    "gmv": gmv,
                    "refunds": refunds,
                })
    for asin in by_asin:
        by_asin[asin].sort(key=lambda x: x["week"])
    return by_asin


def review_signals(rev_list):
    ratings = [r["rating"] for r in rev_list if isinstance(r["rating"], (int, float))]
    avg = sum(ratings) / len(ratings) if ratings else 0.0
    low_cnt = sum(1 for v in ratings if v is not None and v <= 2)
    texts = [r["text"].lower() for r in rev_list]
    kw = Counter()
    for t in texts:
        for k in NEGATIVE_WORDS.keys():
            if k in t:
                kw[k] += 1
    top_kw = [k for k, _ in kw.most_common(3)]
    return avg, low_cnt, top_kw, kw


def returns_top_reason(ret_map):
    if not ret_map:
        return None, 0
    reason, cnt = max(ret_map.items(), key=lambda x: x[1])
    return reason, cnt


def sales_metrics(sales_list):
    total_units = sum(s["units"] for s in sales_list)
    total_gmv = sum(s["gmv"] for s in sales_list)
    total_refunds = sum(s["refunds"] for s in sales_list)
    refund_rate = (total_refunds / total_units) if total_units else 0.0
    gmv_trend = 0.0
    if len(sales_list) >= 2:
        gmv_trend = sales_list[-1]["gmv"] - sales_list[-2]["gmv"]
    return total_units, total_gmv, total_refunds, refund_rate, gmv_trend


def suggest_actions(top_kw, ret_reason, refund_rate, avg_rating):
    actions = []
    for k in top_kw:
        act = NEGATIVE_WORDS.get(k)
        if act and act not in actions:
            actions.append(act)
    if ret_reason:
        rk = ret_reason.lower()
        for k, act in NEGATIVE_WORDS.items():
            if k in rk and act not in actions:
                actions.append(act)
    if refund_rate > 0.1 and "Review refund policy" not in actions:
        actions.append("Review refund policy")
    if avg_rating and avg_rating < 3 and "Address low ratings root-cause" not in actions:
        actions.append("Address low ratings root-cause")
    return actions[:5]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    names = load_product_names(DATA_JSON)
    reviews = load_reviews(DATA_REVIEWS)
    returns = load_returns(DATA_RETURNS)
    sales = load_sales(DATA_SALES)

    rows = []
    for asin in sorted(set(list(reviews.keys()) + list(returns.keys()) + list(sales.keys()))):
        avg, low_cnt, top_kw, kw_counts = review_signals(reviews.get(asin, []))
        ret_reason, ret_cnt = returns_top_reason(returns.get(asin, {}))
        total_units, total_gmv, total_refunds, refund_rate, gmv_trend = sales_metrics(sales.get(asin, []))
        actions = suggest_actions(top_kw, ret_reason, refund_rate, avg)
        product = names.get(asin, "")

        rows.append({
            "asin": asin,
            "product": product,
            "avg_rating": round(avg, 2),
            "low_rating_count": low_cnt,
            "top_review_issues": "; ".join(top_kw),
            "top_return_reason": ret_reason or "",
            "top_return_count": ret_cnt,
            "units_total": total_units,
            "gmv_total": round(total_gmv, 2),
            "refunds_total": total_refunds,
            "refund_rate": round(refund_rate, 4),
            "gmv_last_change": round(gmv_trend, 2),
            "suggested_actions": "; ".join(actions),
        })

    out_csv = os.path.join(OUT_DIR, "issues_summary.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        fieldnames = [
            "asin","product","avg_rating","low_rating_count","top_review_issues",
            "top_return_reason","top_return_count","units_total","gmv_total",
            "refunds_total","refund_rate","gmv_last_change","suggested_actions"
        ]
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    out_txt = os.path.join(OUT_DIR, "report.txt")
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write("Merch Tech GMV Diagnosis\n")
        f.write("\n")
        for r in rows:
            f.write(f"ASIN: {r['asin']}  Product: {r['product']}\n")
            f.write(f"Avg Rating: {r['avg_rating']}  Low Ratings: {r['low_rating_count']}  Refund Rate: {r['refund_rate']:.2%}\n")
            if r['top_review_issues']:
                f.write(f"Review Issues: {r['top_review_issues']}\n")
            if r['top_return_reason']:
                f.write(f"Top Return Reason: {r['top_return_reason']} ({r['top_return_count']})\n")
            f.write(f"Units: {r['units_total']}  GMV: {r['gmv_total']}  GMV Δ last wk: {r['gmv_last_change']}\n")
            if r['suggested_actions']:
                f.write(f"Actions: {r['suggested_actions']}\n")
            f.write("-"*60 + "\n")

    print(f"Wrote {out_csv} and {out_txt}")


if __name__ == "__main__":
    main()
