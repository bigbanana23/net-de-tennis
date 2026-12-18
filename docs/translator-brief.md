# Translator brief — Net de Tennis (Dreamcast, Capcom 2000)

A cute arcade tennis game with up to 4 players, an original-character editor, memory-card
save/load and a dial-up Network Battle mode (Capcom server, rooms, rankings, Capcom IDs,
tournaments). Players carry speech-balloon quips ("balloons") that pop up during matches;
each quip set has a voice type (boy, girl, Kansai male/female, rich girl, foreigner, gal,
baby, grandpa, grandma).

## Read first
1. `glossary.md` (policy, terms, names, allowed full-width glyphs) — follow it exactly.

## Input
`text/batches/bNNN.tsv`: `id <TAB> width <TAB> group <TAB> jp`. Rows are in memory order, so
neighbouring rows are usually the same screen or the pieces of one sentence.
`width` = the Japanese display width in cells (full-width char = 2 cells, ASCII = 1). Your
English must not exceed it (hard cap = width, or width+2 when width > 8). The game uses a
fixed-width font: every ASCII char, including spaces, is 1 cell.

## Output
Write `text/batches/bNNN.out.tsv` with your file-write tool (never a shell heredoc):
`id <TAB> English`, one line per input id, same ids, no header needed. Plain ASCII plus the
allowed full-width glyphs from the glossary. No tabs or backslashes inside the English.
If a row is junk / not real text (binary noise, a lone symbol used as a table entry), output it
unchanged (copy the jp) — but say so in the report.

## Validate
Run `python -X utf8 tools/batches.py check bNNN` and fix until it prints `OK`.
Check a width with `python -X utf8 tools/batches.py fit "text"`.

## Quality bar (mistakes caught in earlier projects)
- A row that is half of a sentence must read correctly next to its other half; do not translate it as if it stood alone.
- Do not glue "st/nd/rd/th" to a number placeholder ("%dth"); rephrase ("Round %d").
- Keep placeholders (%d, %4d, %2d, %s, ＃) and their order.
- Keep jokes and attitude in the balloon quips: they are short exclamations, keep them punchy and in the voice of their set (the "group"/neighbouring rows tell the set). Kansai voice: brash folksy slang ("Ain't no way!"), rich girl: haughty, gal: trendy slang, baby: baby talk, grandpa/grandma: old-folks speech.
- Names must match the glossary spelling exactly.
- Don't leave Japanese punctuation (、。「」！？) — use ASCII equivalents ("..." for ・・・ / …).
- Short width rows (2-6 cells) are menu labels or units: use the shortest natural English ("Yes", "No", "OK!", "Wins").
- Units around numbers: "%4d戦%4d勝%4d敗" → "%4dG%4dW%4dL" style when the width is tight.

## Report (final message, short)
`NEW TERM: jp → en` for recurring terms you had to decide; `UNSURE: id — note`; `JUNK: id`.
