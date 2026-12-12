# Pipeline: counselling conversations → one short report per client

## Layout
```
root/
├── raw/AnnoMI-simple.csv      # the dataset (agents never see it)
├── held_out/                  # hidden labels, video info, candidate list (made by script 01)
├── reports/                   # FINAL PRODUCT: client_<id>.html, one per client (made by script 04)
├── individual_transcripts/    # full conversations, one plain-text file per selected client
├── requirements.txt           # pandas, networkx, matplotlib
├── README.md
└── context_window/            # open THIS folder in opencode; run every script from here
    ├── AGENTS.md
    ├── scripts/               # 01 to 04
    ├── data/                  # working/ (trimmed transcripts) and filtered/ appear
    └── out/                   # drops.csv, facts.csv, themes.csv, edges.csv, log.md
```

`individual_transcripts/client_<id>.txt` contains the full conversation for each client, including
therapist and client turns. These files are reference copies of the full transcripts. The
pipeline uses the trimmed working copies in `context_window/data/working/`; its final reports
are written to `reports/`.

## Steps
| # | Who | What |
|---|-----|------|
| 1 | you | `cd context_window` then `python scripts/01_select_trim.py --csv ../raw/AnnoMI-simple.csv` (add `--min-client-words 1000 --max-total-words 8000` or `--pick 3 17 42 60 88`). The candidate table is in `../held_out/candidates.csv`. |
| 2 | agent | Main run (prompt below). Writes the `out/` files and `out/log.md`. |
| 3 | reviewer | A NEW session, ideally a stronger model (prompt below). Fixes what it can, logs only what it cannot. |
| 4 | you | `python scripts/04_build_reports.py` → `../reports/client_<id>.html`. Open in a browser. |

Start every fresh run with empty `out/`, `data/working/` and `data/filtered/`, and keep the old `out/` under another name.

## Prompt 2: main run (opencode, Build mode, in context_window)
> Follow AGENTS.md, stages A to D, in order, and stop when it says to. Do not ask me questions.

## Prompt 3: reviewer (new session, stronger model)
> You are the reviewer of someone else's analysis. Read AGENTS.md, `data/working/` and `out/`.
> Check, using the transcripts: (1) every fact: does the quote support the label, without inference, and is it a
> fact worth having in the graph? (2) every link: did the client really say it, and in that direction? Is the
> relation right (especially `client_stated_cause`)? (3) themes: does each fact sit in a sensible theme, are the
> theme names and definitions plain and true to the transcript? (4) turns in `drops.csv`: did any carry content?
> (5) any turn treated as client speech that looks mislabelled. Then FIX what you find directly in the csv files in
> `out/` (add `speaker_overrides.csv` rows if needed); re-run `scripts/02_apply_drops.py` if you changed `drops.csv`,
> and `scripts/03_validate.py` after every change until it is clean. Do not touch `data/` or `scripts/`.
> Append to `out/log.md` a section `## Review` with one line: how many rows you changed. Under it add only the
> problems you could NOT resolve (at most 10 lines, with ids). Do not list things that are fine or that you fixed.
> Do not ask me questions.

## What a report contains
Client number and source video, a few stats (turns, procedural turns removed, facts, themes, links, quotes found
word for word), what the client is dealing with (one coloured theme each), and the graph: one box per fact in its
theme's colour, arrows with the kind of link, two-way arrows where a link goes both ways. A box with a red dashed
border has a quote that was not found in the transcript.
