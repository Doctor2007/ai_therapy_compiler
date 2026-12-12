#!/usr/bin/env python3
"""
Step 3: check the agent's files. No AI involved. Prints problems on screen (writes no files).

Checks each file only if it exists:
  out/facts.csv      columns; theme exists for that client; cited turns exist and are CLIENT turns;
                     every quote is an exact substring of a cited turn; label length; facts per client
  out/themes.csv     columns; every theme is used; at most 8 themes per client (8 colours)
  out/edges.csv      columns; both ends exist and belong to ONE client; relation allowed;
                     the quote showing the link is verbatim; no duplicates; every fact has at least one link
  out/speaker_overrides.csv (optional)  corrections of wrong speaker labels in the source data

Usage (from context_window/):   python scripts/03_validate.py
"""
import argparse
import re
from pathlib import Path

import pandas as pd

LINE = re.compile(r"^\[(\d+)\]\s+([TC]):\s(.*)$")
RELATIONS = {"client_stated_cause", "followed_by", "conflicts_with", "co_occurs_with", "supports", "relates_to"}
COLS = {
    "facts.csv": ["fact_id", "transcript_id", "theme", "fact", "turn_ids", "quote", "context_turn"],
    "themes.csv": ["transcript_id", "theme_name", "definition"],
    "edges.csv": ["source", "relation", "target", "turn_ids", "quote"],
}
MAX_WORDS, MAX_FACTS, MAX_THEMES = 12, 30, 8


def norm(s):
    return " ".join(str(s).split())


def ids(cell):
    return [x.strip() for x in str(cell).replace(",", ";").split(";") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--working", default="data/working", help="ORIGINAL trimmed transcripts")
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    out = Path(args.out)
    flags = []

    def flag(file, row, issue, detail=""):
        flags.append((file, row, issue, str(detail)[:160]))

    turns = {}
    for f in sorted(Path(args.working).glob("t*.txt")):
        tid = int(f.stem[1:])
        for line in f.read_text(encoding="utf-8").splitlines():
            m = LINE.match(line)
            if m:
                turns[(tid, int(m.group(1)))] = (m.group(2), norm(m.group(3)))
    if not turns:
        raise SystemExit(f"No turns found in {args.working}. Run scripts/01_select_trim.py first.")

    def load(name):
        p = out / name
        if not p.exists():
            return None
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
        miss = [c for c in COLS[name] if c not in df.columns]
        if miss:
            flag(name, "-", "missing columns", miss)
            return None
        return df

    override = {}
    p = out / "speaker_overrides.csv"
    if p.exists():
        ov = pd.read_csv(p, dtype=str, keep_default_na=False)
        if not {"transcript_id", "utterance_id", "corrected_speaker", "reason"} <= set(ov.columns):
            flag(p.name, "-", "needs columns transcript_id,utterance_id,corrected_speaker,reason")
        else:
            for i, r in ov.iterrows():
                try:
                    key = (int(r["transcript_id"]), int(r["utterance_id"]))
                except ValueError:
                    flag(p.name, i + 2, "ids not numeric"); continue
                if key not in turns:
                    flag(p.name, i + 2, "turn does not exist", key)
                elif r["corrected_speaker"] not in {"C", "T"} or not r["reason"].strip():
                    flag(p.name, i + 2, "needs corrected_speaker C or T and a reason")
                else:
                    override[key] = r["corrected_speaker"]

    def speaker(tid, uid):
        t = turns.get((tid, uid))
        return None if t is None else override.get((tid, uid), t[0])

    def check_quote(file, row, tid, turn_ids, quote, tag):
        try:
            uids = [int(x) for x in ids(turn_ids)]
        except ValueError:
            flag(file, row, "turn_ids not numeric", tag); return
        cited = []
        for u in uids:
            if (tid, u) not in turns:
                flag(file, row, "cited turn does not exist", f"t{tid} [{u}]")
            elif speaker(tid, u) != "C":
                flag(file, row, "cited turn is not a client turn", f"t{tid} [{u}]")
            else:
                cited.append(turns[(tid, u)][1])
        parts = [norm(x) for x in str(quote).split("||") if norm(x)]
        if not parts:
            flag(file, row, "empty quote", tag)
        for part in parts:
            if not any(part in c for c in cited):
                flag(file, row, f"QUOTE NOT FOUND ({tag})", part)

    T = load("themes.csv")
    theme_set = set()
    if T is not None:
        theme_set = {(r["transcript_id"], r["theme_name"]) for _, r in T.iterrows()}
        for i, r in T.iterrows():
            if not r["definition"].strip():
                flag("themes.csv", i + 2, "theme without definition", r["theme_name"])
        for tid, g in T.groupby("transcript_id"):
            if len(g) > MAX_THEMES:
                flag("themes.csv", "-", f"client {tid} has {len(g)} themes (max {MAX_THEMES})")

    F = load("facts.csv")
    fact_tid, used_themes = {}, set()
    if F is not None:
        if F["fact_id"].duplicated().any():
            flag("facts.csv", "-", "duplicate fact_id", F.loc[F["fact_id"].duplicated(), "fact_id"].tolist())
        for i, r in F.iterrows():
            row = i + 2
            fact_tid[r["fact_id"]] = r["transcript_id"]
            if T is not None:
                if (r["transcript_id"], r["theme"]) not in theme_set:
                    flag("facts.csv", row, "theme not in themes.csv for this client", f"{r['fact_id']}: {r['theme']}")
                used_themes.add((r["transcript_id"], r["theme"]))
            if len(r["fact"].split()) > MAX_WORDS:
                flag("facts.csv", row, f"fact label longer than {MAX_WORDS} words", r["fact_id"])
            try:
                tid = int(r["transcript_id"])
            except ValueError:
                flag("facts.csv", row, "transcript_id not numeric", r["fact_id"]); continue
            check_quote("facts.csv", row, tid, r["turn_ids"], r["quote"], r["fact_id"])
            c = r["context_turn"].strip()
            if c:
                if not c.isdigit() or (tid, int(c)) not in turns:
                    flag("facts.csv", row, "context_turn must be ONE existing turn id", c)
                elif speaker(tid, int(c)) == "C":
                    flag("facts.csv", row, "context_turn should be a therapist turn", c)
        for tid, g in F.groupby("transcript_id"):
            if len(g) > MAX_FACTS:
                flag("facts.csv", "-", f"client {tid} has {len(g)} facts (aim for 15 to 25; drop the least useful)")
        if T is not None:
            for key in sorted(theme_set - used_themes):
                flag("themes.csv", "-", "theme has no facts", f"client {key[0]}: {key[1]}")

    E = load("edges.csv")
    if E is not None and F is not None:
        seen, linked = set(), set()
        for i, r in E.iterrows():
            row = i + 2
            s, t = r["source"], r["target"]
            for end in (s, t):
                if end not in fact_tid:
                    flag("edges.csv", row, "not a fact id", end)
            if r["relation"] not in RELATIONS:
                flag("edges.csv", row, "relation not allowed", r["relation"])
            if s == t:
                flag("edges.csv", row, "link from a fact to itself", s)
            if (s, r["relation"], t) in seen:
                flag("edges.csv", row, "duplicate link", f"{s} {r['relation']} {t}")
            seen.add((s, r["relation"], t))
            linked.update([s, t])
            if s in fact_tid and t in fact_tid:
                if fact_tid[s] != fact_tid[t]:
                    flag("edges.csv", row, "link mixes clients", f"{s} / {t}")
                else:
                    check_quote("edges.csv", row, int(fact_tid[s]) if fact_tid[s].isdigit() else -1,
                                r["turn_ids"], r["quote"], f"{s}->{t}")
        for f in sorted(set(fact_tid) - linked):
            flag("edges.csv", "-", "fact has no link (link it to a related fact or leave it out)", f)

    print("== Validation ==")
    if F is not None:
        per = F.groupby("transcript_id").size()
        print("facts per client: " + ", ".join(f"{k}={v}" for k, v in per.items()))
    if E is not None:
        print(f"links: {len(E)}")
    if override:
        print(f"speaker overrides in use: {len(override)}")
    if not flags:
        print("No problems found.")
        return
    print(f"{len(flags)} problem(s):")
    for file, row, issue, detail in flags[:60]:
        print(f"  {file} row {row}: {issue}" + (f"  [{detail}]" if detail else ""))
    if len(flags) > 60:
        print(f"  ... and {len(flags) - 60} more")


if __name__ == "__main__":
    main()
