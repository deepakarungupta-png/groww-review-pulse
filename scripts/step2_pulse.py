"""Step 2 prototype: Weekly Product Pulse (<=250 words). Input: out/step1.json"""
import json, os, re, urllib.request
KEY = os.environ["GEMINI_API_KEY"]; MODEL = "gemini-3.5-flash-lite"
d = json.load(open("out/step1.json"))
def words(t): return len(re.findall(r"\S+", t))
def gemini(prompt):
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4000}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=120))["candidates"][0]["content"]["parts"][0]["text"].strip()
facts = {k: d[k] for k in ("themes", "top_themes", "quotes", "fee_issue")}
facts["fee_issue"] = {k: v for k, v in facts["fee_issue"].items() if k != "evidence_ids"}
PROMPT = """Write an internal Weekly Product Pulse for the Groww product team. Use ONLY the facts below. Plain, direct English. Markdown.
Structure, with exactly these headings:
# Weekly Product Pulse: Groww (30 Nov 2026)
_Source: 1,000 Play Store reviews, 7 Sep to 28 Nov 2026_
## Top themes   (3 short bullets, each with review count and average rating)
## What users say   (the 3 quotes, copied exactly, in quotation marks)
## Key observation   (2 sentences on what is going wrong or trending, including the fee confusion with its exact count and share)
## Action ideas   (exactly 3 numbered, concrete ideas for the product team)
HARD LIMIT: the whole note must be 230 words or fewer. Do not invent numbers.
FACTS: """ + json.dumps(facts, ensure_ascii=False)
txt = gemini(PROMPT)
for _ in range(3):
    if words(txt) <= 250: break
    txt = gemini("Shorten this note to 230 words or fewer. Keep the same headings, all 3 quotes exactly, and the numbers.\n\n" + txt)
checks = {"words": words(txt), "<=250": words(txt) <= 250, "quotes_exact": all(q["quote"] in txt for q in d["quotes"]),
          "3_actions": len(re.findall(r"^\s*[123]\.", txt, re.M)) == 3,
          "has_sections": all(h in txt for h in ["Top themes", "What users say", "Key observation", "Action ideas"])}
open("out/weekly_pulse.md", "w").write(txt + "\n"); print(txt); print(checks)
