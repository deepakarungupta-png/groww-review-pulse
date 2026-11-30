"""Step 1 prototype: Review Intelligence (3 Gemini calls + code). Mirrors the n8n workflow."""
import csv, json, os, urllib.request, collections
KEY = os.environ["GEMINI_API_KEY"]; MODEL = "gemini-3.5-flash-lite"
rows = list(csv.DictReader(open("data/reviews.csv")))
by = {r["review_id"][:8]: r["review_text"] for r in rows}
rate = {r["review_id"][:8]: int(r["rating"]) for r in rows}
revs = [{"id": i, "rating": rate[i], "text": by[i]} for i in by]

def gemini(prompt):
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2, "maxOutputTokens": 32000, "responseMimeType": "application/json"}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=170))
    return json.loads(r["candidates"][0]["content"]["parts"][0]["text"])

# CALL 1: define up to 5 themes
t = gemini("""You are a product analyst for Groww (Indian investing app). Read these Play Store reviews (JSON: id, rating, text).
Define AT MOST 5 distinct themes that cover most reviews. Return ONLY JSON: {"themes":[{"name":str,"summary":str}]}.
REVIEWS:\n""" + json.dumps(revs, ensure_ascii=False))["themes"][:5]
names = [x["name"] for x in t]

# CALL 2 (x4 batches): assign each review to one theme (index) or -1
assign = {}
for b in range(0, len(revs), 250):
    chunk = revs[b:b+250]
    res = gemini("Assign each review to the single best theme, or -1 if none fit.\nTHEMES: " + json.dumps(list(enumerate(names))) +
                 '\nReturn ONLY JSON: {"assignments":[{"id":str,"theme":int}]} with one entry per review.\nREVIEWS:\n' + json.dumps(chunk, ensure_ascii=False))
    for a in res["assignments"]:
        if a["id"] in by and isinstance(a["theme"], int): assign[a["id"]] = a["theme"]
for i, x in enumerate(t):
    ids = [k for k, v in assign.items() if v == i]
    x["review_count"] = len(ids); x["avg_rating"] = round(sum(rate[k] for k in ids)/len(ids), 2) if ids else None
    x["share_pct"] = round(100*len(ids)/len(rows), 1); x["_ids"] = ids
# top 3 = most negative weight: reviews rated 1-3 per theme (code, not model); praise themes drop out
for x in t: x["low_rated_count"] = sum(rate[k] <= 3 for k in x["_ids"])
ranked = sorted(t, key=lambda x: -x["low_rated_count"]); top = ranked[:3]

# CALL 3: quotes (from each top theme's low-rated reviews) + fee issue
good = lambda k: by[k].isascii() and len(by[k].split()) >= 12
cand = {x["name"]: [{"id": k, "text": by[k]} for k in x["_ids"] if rate[k] <= 3 and good(k)][:60] for x in top}
fee_pool = [{"id": k, "rating": rate[k], "text": by[k]} for k in by if rate[k] <= 3 and any(w in by[k].lower() for w in ["charge","brokerage","brokrage","fee","deduct","hidden","tax","interest","penalty"])]
out3 = gemini("""For each theme pick ONE real review quote (the most specific and vivid one, at least 8 words, copied EXACTLY from the review text, from a different review each time).
Then, from FEE REVIEWS, describe ONE recurring confusion about brokerage and extra charges on trades, only from what reviews say, and list ids of FEE REVIEWS that show it (comma-separated string).
Return ONLY JSON: {"quotes":[{"theme":str,"review_id":str,"quote":str}],"fee_issue":{"title":str,"what_users_are_confused_about":str,"evidence_ids":str}}
THEME REVIEWS: """ + json.dumps(cand, ensure_ascii=False) + "\nFEE REVIEWS: " + json.dumps(fee_pool, ensure_ascii=False))
import re
fi = out3["fee_issue"]; fi.pop("evidence_ids", None)
CONF = r"hidden|unexpected|deduct|without (prior|inform|notice|my|btaye)|not transparent|poorly explained|surprise|extra charge|cut kr|cut hote|neglects to show|scam|cheat"
fi["evidence_ids"] = [k for k in by if rate[k] <= 3 and re.search(r"charge|brokerage|brokrage|fee|tax|penalty", by[k], re.I) and re.search(CONF, by[k], re.I)]
fi["evidence_count"] = len(fi["evidence_ids"]); fi["share_of_reviews_pct"] = round(100*fi["evidence_count"]/len(rows), 1)
quotes = out3["quotes"]
# LLM-as-judge: does each quote clearly show its theme? re-pick the failures (max 2 rounds)
for _ in range(2):
    j = gemini('Judge each quote: does it CLEARLY complain about its theme (not just touch it)? Return ONLY JSON {"verdicts":[{"review_id":str,"ok":bool}]}.\n' + json.dumps(quotes, ensure_ascii=False))
    bad = {v["review_id"] for v in j["verdicts"] if not v["ok"]}
    if not bad: break
    for q in [q for q in quotes if q["review_id"] in bad]:
        pool = [c for c in cand[q["theme"]] if c["id"] not in {x["review_id"] for x in quotes}]
        r = gemini('Pick ONE review from the list that most clearly shows this theme and copy a quote of at least 8 words EXACTLY. Return ONLY JSON {"theme":str,"review_id":str,"quote":str}. THEME: ' + q["theme"] + "\nREVIEWS: " + json.dumps(pool, ensure_ascii=False))
        q.update(r)
checks = {"themes<=5": len(t) <= 5, "top3": len(top) == 3, "quotes==3": len(quotes) == 3,
          "quotes_verbatim": all(q["quote"] in by.get(q["review_id"], "") for q in quotes),
          "quotes_english_8plus_words": all(q["quote"].isascii() and len(q["quote"].split()) >= 8 for q in quotes),
          "quotes_distinct": len({q["review_id"] for q in quotes}) == 3, "fee_evidence_found": fi["evidence_count"] > 0,
          "reviews_classified_pct": round(100*len(assign)/len(rows))}
for x in t: x.pop("_ids")
out = {"themes": t, "top_themes": [x["name"] for x in top], "quotes": quotes, "fee_issue": fi, "_checks": checks}
json.dump(out, open("out/step1.json", "w"), indent=2, ensure_ascii=False); print(json.dumps(out, indent=2, ensure_ascii=False))
