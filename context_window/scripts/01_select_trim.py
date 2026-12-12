#!/usr/bin/env python3
"""
Step 1: pick N AnnoMI conversations and trim them down for the agents.

What it does
  * keeps only high-quality conversations (change with --quality)
  * scores every conversation (length, client words, topic, rough token count)
  * picks N of them, preferring different topics and a manageable length
  * writes each one as a compact text file:   [utterance_id] T|C: text
      T = therapist, C = client. No timestamps, no URLs, no annotation columns.
  * moves everything the agents must NOT see (expert labels, video info) to a
    separate folder OUTSIDE the project (default ../held_out)

Usage
  python scripts/01_select_trim.py --csv data/AnnoMI-simple.csv
  python scripts/01_select_trim.py --csv data/AnnoMI-simple.csv --pick 3 17 42 60 88
"""
import argparse
from pathlib import Path

import pandas as pd

ROLE = {"therapist": "T", "client": "C"}
NEEDED = ["transcript_id", "utterance_id", "interlocutor", "utterance_text"]


def clean(text: str) -> str:
    return " ".join(str(text).split())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default="data/AnnoMI-simple.csv")
    ap.add_argument("--n", type=int, default=5, help="how many conversations to pick")
    ap.add_argument("--quality", default="high", help="mi_quality to keep (high/low/any)")
    ap.add_argument("--min-client-words", type=int, default=150)
    ap.add_argument("--max-total-words", type=int, default=2500)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pick", nargs="*", type=int, help="choose transcript ids yourself")
    ap.add_argument("--out", default="data/working", help="where trimmed files go")
    ap.add_argument("--held-out", default="../held_out", help="where hidden columns go (outside project)")
    ap.add_argument("--stats", default="../held_out/candidates.csv")
    args = ap.parse_args()

    df = pd.read_csv(args.csv, keep_default_na=False)  # keep "n/a" as text, not NaN
    missing = [c for c in NEEDED if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns {missing}. Found: {list(df.columns)}")

    df["interlocutor"] = df["interlocutor"].str.strip().str.lower()
    df["utterance_text"] = df["utterance_text"].map(clean)
    df = df.sort_values(["transcript_id", "utterance_id"])
    if args.quality != "any" and "mi_quality" in df.columns:
        df = df[df["mi_quality"].str.lower() == args.quality]

    # ---- score every conversation -------------------------------------------------
    rows = []
    for tid, g in df.groupby("transcript_id"):
        words = g["utterance_text"].str.split().str.len()
        chars = (g["utterance_text"].str.len() + 12).sum()  # +12 for the "[id] C: " prefix
        topic = g["topic"].iloc[0] if "topic" in g.columns else ""
        rows.append({
            "transcript_id": tid,
            "topic": topic,
            "turns": len(g),
            "client_turns": int((g["interlocutor"] == "client").sum()),
            "client_words": int(words[g["interlocutor"] == "client"].sum()),
            "total_words": int(words.sum()),
            "est_tokens": int(chars / 4),
        })
    stats = pd.DataFrame(rows)
    Path(args.stats).parent.mkdir(parents=True, exist_ok=True)
    stats.to_csv(args.stats, index=False)

    # ---- choose -------------------------------------------------------------------
    if args.pick:
        chosen = args.pick
        unknown = [t for t in chosen if t not in set(stats["transcript_id"])]
        if unknown:
            raise SystemExit(f"Not found (or filtered out by --quality): {unknown}")
    else:
        ok = stats[(stats["client_words"] >= args.min_client_words) &
                   (stats["total_words"] <= args.max_total_words)]
        if len(ok) < args.n:
            raise SystemExit(f"Only {len(ok)} conversations fit the limits; relax --min-client-words / --max-total-words.")
        ok = ok.sample(frac=1, random_state=args.seed)  # seeded shuffle = reproducible
        chosen, seen_topics = [], set()
        for _, r in ok.iterrows():            # first pass: one per topic
            if r["topic"] not in seen_topics and len(chosen) < args.n:
                chosen.append(int(r["transcript_id"])); seen_topics.add(r["topic"])
        for _, r in ok.iterrows():            # second pass: fill up
            if int(r["transcript_id"]) not in chosen and len(chosen) < args.n:
                chosen.append(int(r["transcript_id"]))
        chosen.sort()

    # ---- write trimmed files + held-out files ----------------------------------------
    out, held = Path(args.out), Path(args.held_out)
    out.mkdir(parents=True, exist_ok=True)
    held.mkdir(parents=True, exist_ok=True)
    sub = df[df["transcript_id"].isin(chosen)]

    for tid, g in sub.groupby("transcript_id"):
        lines = [f"[{int(r.utterance_id)}] {ROLE.get(r.interlocutor, '?')}: {r.utterance_text}"
                 for r in g.itertuples()]
        (out / f"t{int(tid)}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    hidden_cols = [c for c in ["transcript_id", "utterance_id", "timestamp",
                               "main_therapist_behaviour", "client_talk_type"] if c in sub.columns]
    sub[hidden_cols].to_csv(held / "labels.csv", index=False)
    meta_cols = [c for c in ["transcript_id", "mi_quality", "topic", "video_title", "video_url"] if c in sub.columns]
    sub[meta_cols].drop_duplicates("transcript_id").to_csv(held / "meta.csv", index=False)

    # ---- report ---------------------------------------------------------------------
    picked = stats[stats["transcript_id"].isin(chosen)]
    print(f"Chosen conversations: {chosen}")
    print(picked.to_string(index=False))
    print(f"\nEstimated tokens for the agent to read once: ~{int(picked['est_tokens'].sum()):,}")
    print(f"Trimmed files:  {out}/")
    print(f"Hidden files:   {held}/  (labels.csv, meta.csv) - agents must not open these")
    print(f"All candidates: {args.stats}")


if __name__ == "__main__":
    main()
