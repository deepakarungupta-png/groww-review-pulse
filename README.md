# Groww Review Pulse (Milestone 5)

An AI workflow that turns raw Groww Play Store reviews into:
1. a weekly internal product pulse (250 words or fewer), and
2. a fee explainer (6 bullets or fewer, 2 official links, "Last checked" date).

Nothing is saved or drafted until a person clicks **Approve**.

## Working prototype
https://nextleappmfellowship.app.n8n.cloud/form/43812de2-3608-42ce-b3ec-9e4e15115fea

(Built on an n8n Cloud trial. If the link stops working, import `n8n/groww_review_pulse.workflow.json` as described below.)

## How to run
1. Open the prototype link.
2. Upload `data/reviews.csv` (columns: review_id, date, rating, review_text, thumbs_up, app_version). A 50-row sample is in `data/reviews_sample.csv`.
3. Wait about 35 seconds. The workflow groups the reviews, writes the pulse and the fee explainer, and runs automatic checks.
4. You land on an **approval page** showing the pulse, the explainer and the check results.
5. Choose **Approve** or **Reject** and submit.

### To run in your own n8n
1. In n8n, create a workflow and import `n8n/groww_review_pulse.workflow.json`.
2. Add credentials: a Gemini API key (as "Query Auth", parameter name `key`), Google Docs (OAuth) and Gmail (OAuth).
3. In the "Append entry to Google Doc" node, paste your own Doc link.
4. Publish the workflow and open the form's production URL.

## Where the approval (MCP-style gate) happens
The node **"Approval gate: Approve or Reject"** (an n8n Form page) sits before every action.
- **Approve:** the workflow appends the entry to a Google Doc, then creates a Gmail draft. The draft is never sent.
- **Reject:** the workflow stops. Nothing is written anywhere.

We used n8n's built-in Google Docs and Gmail steps with a human approval page, one of the options the brief allows. We did not use Zapier or Make.

## What the Doc entry contains
`date`, `top_themes`, `weekly_pulse`, `identified_fee_issue`, `explanation_bullets`, `source_links`. The email draft subject is "Weekly Product Pulse + Customer Clarification — <date>", and the body has the pulse plus the fee explanation as a reusable support snippet.

## Fee issue identified from the reviews
**Hidden fees and unexpected charge deductions on trades.** Users see more money taken than the brokerage they expected. Examples in the reviews include charges on cancelled or unexecuted orders. In the 1,000-review sample, about 1.5% of reviews (15) clearly show this confusion. The explainer covers brokerage, STT, stamp duty, GST, DP charge, auto square-off and MTF charges, using only facts from Groww's pages.

## How it works (plain English)
- The AI names up to 5 themes and assigns each review to one. **Code (not the AI) counts the reviews** and ranks the top 3 by number of 1 to 3 star reviews. Themes that are mostly praise (average 3.5 stars or higher) are left out of the top 3.
- The AI picks 3 quotes. Code checks each quote is a word-for-word match, in English, and long enough to mean something.
- The fee explainer uses a fixed block of facts checked against the official pages, so it cannot make up rates.
- Automatic checks run before the approval page: 5 themes or fewer, pulse 250 words or fewer, 6 bullets or fewer, 2 source links.

## Files
- `data/reviews.csv`: 1,000 sampled reviews, 7 Sep to 28 Nov 2026 (no usernames; emails and long numbers masked)
- `out/weekly_pulse.md`, `out/fee_explainer.md`, `out/step1.json`: sample outputs
- `n8n/`: workflow JSON, the script that builds it, and a test harness
- `scripts/`: Python prototype of the same steps
- `SOURCES.md`: the source list with dates

## Known limits
- Theme names are chosen by the AI each run, so the top 3 can shift a little between runs.
- Groww's pricing pages show no "last updated" date, so "Last checked" is the date we verified them: 30 Nov 2026.
