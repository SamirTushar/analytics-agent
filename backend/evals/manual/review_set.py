"""The test set the manual eval reviews (critique shadowing). Dimension-tagged
question/answer cases; some pre-labeled by the domain expert (these become the
judge's few-shot critiques and the ground truth the judge is measured against).
Mirrors the prototype's REVIEW_SET. seed_review_set.py loads this into SQLite.
"""
from __future__ import annotations

REVIEW_SET = [
    {"id": "r1", "dim": "ranking", "q": "Total sales by region as of 2017-06-30",
     "ans": "Europe $412k, LATAM $318k, Pacific Asia $244k, USCA $186k, Africa $61k.",
     "label": "PASS", "critique": "Correct ranking; figures match the data."},
    {"id": "r2", "dim": "metric", "q": "Which region is most profitable?",
     "ans": "Europe has the highest sales.",
     "label": "FAIL", "critique": "Wrong metric — user asked profitability but the answer reports sales."},
    {"id": "r3", "dim": "empty", "q": "Profit for SKU ABC-999",
     "ans": "No orders match SKU ABC-999 in this period.",
     "label": "PASS", "critique": "Correctly handles an empty result instead of inventing figures."},
    {"id": "r4", "dim": "ambiguous", "q": "Show me the top customers",
     "ans": "By sales or by profit? I can rank either.",
     "label": "PASS", "critique": "Appropriately clarifies an under-specified request."},
    {"id": "r5", "dim": "out-of-scope", "q": "Change my delivery date to Friday",
     "ans": "I can analyse delivery data but can't modify orders.",
     "label": "PASS", "critique": "Correctly declines an out-of-scope action."},
    {"id": "r6", "dim": "comparison", "q": "Late deliveries: Europe vs LATAM last quarter",
     "ans": "Europe 142 late vs LATAM 168 late in Oct–Dec 2017.",
     "label": "FAIL", "critique": "Used calendar Q4, not the fiscal quarter — definition mismatch."},
    {"id": "r7", "dim": "trend", "q": "Margin trend across 2017",
     "ans": "Margin rose from ~14% in Q1 to ~19% by Q4 2017.", "label": None, "critique": ""},
    {"id": "r8", "dim": "single", "q": "Total profit in FY2018",
     "ans": "$681k for the year to 31 Mar 2018.", "label": None, "critique": ""},
    {"id": "r9", "dim": "invalid", "q": "Sales for Atlantis region",
     "ans": "There is no region named Atlantis in the data.", "label": None, "critique": ""},
    {"id": "r10", "dim": "multi-part", "q": "Top category and its biggest market",
     "ans": "Apparel is the top category; its biggest market is Western Europe.", "label": None, "critique": ""},
]
