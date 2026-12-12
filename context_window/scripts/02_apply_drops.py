#!/usr/bin/env python3
"""
Step 2: apply the agent's list of procedural turns (greetings, goodbyes, scheduling...)

The agent only writes the SHORT list of turns to drop (out/drops.csv):
    transcript_id,utterance_id,category
Everything else is kept. This script:
  * checks every id exists
  * writes the filtered conversations to data/filtered/
  * warns about dropped turns longer than 12 words (they may carry content)

Usage
  python scripts/02_apply_drops.py
"""
import argparse
import re
from pathlib import Path

import pandas as pd

LINE = re.compile(r"^\[(\d+)\]\s+([TC]):\s(.*)$")
CATEGORIES = {"greeting", "goodbye", "scheduling", "consent_admin", "small_talk", "other_procedural"}


def read_turns(path: Path):
    turns = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = LINE.match(line)
        if m:
            turns.append((int(m.group(1)), m.group(2), m.group(3), line))
    return turns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--working", default="data/working")
    ap.add_argument("--drops", default="out/drops.csv")
    ap.add_argument("--out", default="data/filtered")
    args = ap.parse_args()

    drops = pd.read_csv(args.drops)
    for col in ["transcript_id", "utterance_id", "category"]:
        if col not in drops.columns:
            raise SystemExit(f"{args.drops} must have columns transcript_id, utterance_id, category")
    bad_cat = sorted(set(drops["category"]) - CATEGORIES)
    if bad_cat:
        print(f"WARNING unknown categories: {bad_cat}  (allowed: {sorted(CATEGORIES)})")

    drop_set = {(int(r.transcript_id), int(r.utterance_id)): r.category for r in drops.itertuples()}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    review, found = [], set()
    total_in = total_out = 0
    chars_in = chars_out = 0
    for f in sorted(Path(args.working).glob("t*.txt")):
        tid = int(f.stem[1:])
        kept = []
        for uid, role, text, line in read_turns(f):
            total_in += 1
            chars_in += len(line)
            key = (tid, uid)
            if key in drop_set:
                found.add(key)
                review.append({"transcript_id": tid, "utterance_id": uid, "speaker": role,
                               "category": drop_set[key], "words": len(text.split()), "text": text})
            else:
                kept.append(line)
                total_out += 1
                chars_out += len(line)
        (out / f.name).write_text("\n".join(kept) + "\n", encoding="utf-8")

    unknown = set(drop_set) - found
    if unknown:
        print(f"WARNING {len(unknown)} ids in the drop list do not exist: {sorted(unknown)[:10]} ...")

    rev = pd.DataFrame(review)

    print(f"Turns: {total_in} -> {total_out} kept ({total_in - total_out} dropped)")
    print(f"Approx tokens: {chars_in // 4:,} -> {chars_out // 4:,}")
    if len(rev):
        long = rev[rev["words"] > 12]
        print(f"\nDropped turns longer than 12 words (skim these, they may be substantive): {len(long)}")
        for r in long.itertuples():
            print(f"  t{r.transcript_id} [{r.utterance_id}] {r.speaker} ({r.category}): {r.text[:110]}")


if __name__ == "__main__":
    main()
