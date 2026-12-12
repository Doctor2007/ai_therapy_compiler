# AGENTS.md (spec version 4): the relevant facts about each client, as a coloured graph

## Goal
Read counselling conversations like a careful qualitative researcher. Drop procedural talk, pick the facts that help
a stranger understand THIS client, group them into themes, and link them into a graph. The graph is the end product:
one box per fact, one colour per theme, arrows for the links the client described. A human will check it against the
transcript, so every fact and link must be plain, short and backed by the client's exact words.

NOT the goal: judging the therapist, summarising sessions, diagnosing, or explaining therapy technique.
Therapist turns are only context for reading the client's answers.

**One transcript = one client = one analysis.** Facts, themes and links never mix clients.

## Do not ask questions
Work without stopping. When something is unclear: apply the rule below; if no rule fits, choose the most conservative
option (leave a doubtful fact out, keep a doubtful turn) and add one line to `Check these` in `out/log.md`.

## Files
- Read: `data/working/t*.txt` (format `[turn_id] T|C: text`; T = therapist, C = client), `data/filtered/t*.txt`
  (same, without procedural turns, made by script 02), and `out/`.
- Write: only inside `out/`. Never edit `data/` or `scripts/` by hand. If a script looks wrong, note it in `out/log.md`.
- Never open anything outside this folder. Never use outside knowledge about these conversations.

## Hard rules
1. **Client facts come only from client turns.** If the client answers "yes"/"right" to something the therapist said,
   it counts only if what is affirmed is clear: cite the client's turn in `turn_ids`, the therapist's in `context_turn`.
2. **Quotes are verbatim.** A contiguous piece of a cited client turn, copied exactly. No edits, no "...", no fixed
   grammar. For two pieces use two quotes separated by ` || `.
3. **Do not infer.** If the client did not say it, leave it out. No diagnoses, no hidden motives. Put hedging in the
   words of the fact ("Might start walking again", "Says she does not drink").
4. **Plain language.** Fact labels, theme names and definitions are read by a person who has not seen your files.
   Short, concrete phrases a stranger understands. No ids, codes, transcript numbers or brackets inside any text.
5. **Causes are the client's.** Use `client_stated_cause` only when the client says it ("because", "so", "since",
   "that's why", "made me"). Otherwise use another relation.
6. **Scripts do exact work** (quote matching, ids, counting, drawing). You do the judgement.

## Wrong speaker labels (known problem in the source data)
Trust the labels, except when a turn is evidently mislabelled (a lone "Mm-hmm." sitting inside the client's own
sentence; text that clearly continues the other person's words).
- Never take a client fact from a turn labelled C that is evidently the therapist's.
- A turn labelled T that is evidently the client's may be cited only after adding a row to `out/speaker_overrides.csv`
  (`transcript_id,utterance_id,corrected_speaker,reason`). When in doubt, do not use the turn.

## Stages (after B, C and D run `python scripts/03_validate.py` and fix every problem it prints)

### A. Procedural turns → `out/drops.csv`
Read `data/working/`. List ONLY the turns to drop, as `transcript_id,utterance_id,category`, category one of
`greeting, goodbye, scheduling, consent_admin, small_talk, other_procedural`. Keep anything that could carry content;
when unsure, keep. Then run `python scripts/02_apply_drops.py` and restore (delete the row) any long dropped turn that matters.

### B. Facts → `out/facts.csv`   (read `data/filtered/`)
Columns: `fact_id,transcript_id,theme,fact,turn_ids,quote,context_turn`
- Choose the facts that matter for understanding this client: their circumstances (age, school, work, family, health),
  what they struggle with, feelings, risky or protective behaviour, supports and strengths, relationships, beliefs and
  attitudes, goals and plans. **Aim for 15 to 25 per client** (fewer for a short conversation). Leave out trivia, scene-
  setting and anything that will not connect to other facts. Repeats of the same fact become one row (`;` between turn ids).
- `fact_id`: f1, f2, ... unique across the file. `fact`: the label shown in the graph: a short plain phrase of at most
  10 words ("Parents do not allow drinking", "Wants to go to college"). `quote`: the client's words showing it.
- `theme`: leave empty in this stage.
- `context_turn`: ONE therapist turn id, the turn right before the cited client turn, whenever the meaning depends on
  the question (always for short or bare answers). Otherwise empty.

### C. Themes → `out/themes.csv` and the `theme` column of `out/facts.csv`
Columns of themes.csv: `transcript_id,theme_name,definition`. **Themes are made separately for each client:
3 to 6 per client (never more than 8).** Each theme is one colour in the graph.
- `theme_name`: at most 4 plain words ("Future goals", "Family and belonging", "Risk awareness").
  `definition`: one plain sentence saying what the client is dealing with. The reader sees both as the client's summary.
- Give every fact exactly one theme (write its `theme_name` into `facts.csv`). Group by meaning, not wording. A fact
  that fits no theme is left out of facts.csv.

### D. Links → `out/edges.csv`
Columns: `source,relation,target,turn_ids,quote` (`source` and `target` are fact ids of the same client).
- `relation` is one of: `client_stated_cause` (client says source led to target), `followed_by` (source came
  before target), `conflicts_with`, `co_occurs_with`, `supports` (source helps or props up target),
  `relates_to` (they belong together, but none of the others fits; drawn as a plain line).
  Write `conflicts_with`, `co_occurs_with` and `relates_to` only ONCE per pair: they are drawn as two-way links.
- `turn_ids` and `quote`: the client's words that show the link (verbatim, from client turns). If two facts come from
  one sentence, quote that sentence part. No link without such words.
- **Every fact needs at least one link.** Link each fact to the one or two facts it relates to most directly, building
  chains (for example: age → school situation → good grades → wants to go to college) and hubs around important facts
  (for example: parents' attitude → drinking). Order source → target so the graph reads from context or cause (top) to
  consequence or goal (bottom). A fact that cannot be linked to anything sensible is left out of facts.csv instead.
  Do not link everything to everything: usually 1 to 3 links per fact.

## Log: `out/log.md` (the only log; short)
```
spec 4 | <your model name> | <date>
First-pass validator problems: <number printed the first time you ran 03_validate.py after D>
## Check these
- at most 10 one-line items: judgement calls a human should re-check (a fact resting on a bare "yes", a turn you did
  not trust, a link you were unsure about, a doubtful theme). Include ids.
```
Do not log setup, routine drops, rules you followed, or anything a script already prints.

## Stop
After D is clean, stop and reply in at most 10 lines: number of facts, themes and links per client, and `Check these`.
Do not review your own work and do not build reports; a separate reviewer session and the human do that.
