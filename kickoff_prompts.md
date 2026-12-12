# Kickoff prompts (opencode)

Do these yourself first (no AI):
```
cd context_window
python scripts/01_select_trim.py --csv ../raw/AnnoMI-simple.csv
```
Read out/candidates.csv if you want to choose the conversations yourself (--pick 3 17 42 60 88). Note the printed token estimate. Start opencode in context_window/.

## 1. Plan mode (read-only) sanity check
> Read AGENTS.md and the files in data/working/. Tell me how many conversations and client turns there are, which
> stages you will run in which order, and anything in AGENTS.md that is unclear or contradictory. Change nothing.

This is the one place questions are welcome: it is a spec review. If it finds a real gap, fix AGENTS.md (and bump
the spec version) before the run, then restart the session.

## 2. Build mode: the run
> Follow AGENTS.md, stages A to F, in order, without asking me any questions: apply the written rules and log
> anything unclear under ASSUMPTIONS. Run the scripts where AGENTS.md says to, fix what they flag, and keep
> out/run_log.md up to date (start it with the spec version, your model name and the date). Stop after F and give me
> the short report AGENTS.md asks for. Do not audit your own work.

## 3. Fresh session, stronger model: independent audit
> You are auditing someone else's thematic analysis. Read AGENTS.md, data/working/ and out/. Do not open
> out/run_log.md until you have finished checks 1 to 3. Do not edit anything in out/. Write findings to audit/audit.md,
> starting with your model name. The scripts already check quote matches and ids, so focus on judgement:
> 1. Sample 25 random rows of 02_codes.csv: does the quote actually support the fact? supported / overstated / unsupported.
> 2. For every edge with basis client_stated: did the client really link the two things? Same for merged nodes: are
>    they truly the same entity?
> 3. Read out/01_drop_review.csv: list dropped turns that carried content. Check every row of out/speaker_overrides.csv
>    (if present) against data/working/: is the correction right? Also read the Check these in the log last.
> 4. Report exceptions, not confirmations: write only the fact ids and edges that fail, one line each with the reason, plus final counts and a three-line verdict. Do not list items that are correct..
> End with counts and a plain verdict on which parts you would not trust.

## 4. Optional: compare with the dataset's expert labels
> You may now read ../held_out/labels.csv. Without looking at the labels first, classify every kept client turn in
> data/filtered/ as change / neutral / sustain talk, then compare. Report agreement, a confusion table, and five
> disagreements with your view on who is right. Do not modify anything in out/.

## 5. Optional: stability
> Repeat stages B and C into out_run2/ without reading out/. Then compare the two runs: which themes (by meaning)
> appear in both, which in only one.

## Your manual work (about an hour)
Skim out/01_drop_review.csv, spot-check 15 to 20 facts against the transcript, read the audit and the graph,
note what you disagree with.
