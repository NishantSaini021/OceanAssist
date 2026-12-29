"""Replay archived inputs, without refreshing data or shifting dates."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import pandas as pd
from forecast_stats import resolve,validate
from main import DISCLAIMER, MODEL, OUTPUT, generate, log_json, render

FIXTURES = Path(__file__).resolve().parent/"fixtures"


def replay(use_model=False, save=None):
    cases=json.loads((FIXTURES/"cases.json").read_text(encoding="utf-8"))
    if len(cases)!=25 or len({c["test_id"] for c in cases})!=25:
        raise ValueError("Expected 25 distinct test IDs")
    for c in cases:
        df=pd.read_csv(FIXTURES/"forecasts"/c["forecast"])
        validate(df)
        reply=resolve(c["question"],c["location"],df,datetime.fromisoformat(c["timestamp"]))
        result=render(reply, generate if use_model else None)
        row={**c,**result, "version_after":"2.0", "model_requested":MODEL if use_model else None}
        if save:
            log_json(save,row)
        yield row


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--gemini",action="store_true",help="Send computed facts to Gemini. Consumes quota.")
    opts=parser.parse_args()
    if opts.gemini:
        from dotenv import load_dotenv
        import os
        load_dotenv()
        if not os.getenv("GEMINI_API_KEY"):
            parser.error("Configure GEMINI_API_KEY locally before a Gemini replay.")
    filename=datetime.now(timezone.utc).strftime("replay_%Y%m%d_%H%M%S_%f.jsonl")
    counts=Counter()
    for row in replay(opts.gemini,OUTPUT/filename):
        counts[row["mode"]]+=1
        print(row["id"], row["kind"], row["mode"], row["attempts"], flush=True)
    print(dict(counts))
    print("Review answers in",OUTPUT/filename)
