<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 12: vision, PDF and structured outputs

First run 2026-12-05. The Opus control repeated 2026-12-29 on Opus 5.6, and Sonnet 5.6 added; Haiku 5.5 hasn't changed, so
its numbers are the first run's.

**Question.** Can the API pull typed data reliably out of screenshots, a chart, a dense table and a PDF (both as
text and as a scan)? What does it cost per page, and which model is enough?

**Short answer.** Yes, and Haiku 5.5 at low effort is enough. A Haiku pass over all 13 inputs costs **half a cent**.
It got 973 of 978 checks right over two runs, and every miss was on a cropped screenshot or an ambiguous field.
Sonnet 5.6 at low effort got 489 of 489 for **$0.12**, and Opus 5.6 medium the same for **$0.23**: 21× and 40× more. That
extra cost buys exactly one thing: they return null for a field they can't see, where Haiku sometimes fills one in. If
you need that, Sonnet 5.6 does it for half of Opus's price.

| Input (checks per run) | Haiku 5.5 low | Haiku 5.5 high | Sonnet 5.6 low | Opus 5.6 medium |
| ---------------------- | ------------- | -------------- | --------------- | --------------- |
| 8 Billing screenshots (72 fields) | 70/72 · $0.0019 | 71.5/72 · $0.0029 | **72/72** · $0.038 | **72/72** · $0.076 |
| Agent session trace, dense UI (15) | 14.5/15 · $0.0003 | 15/15 · $0.0006 | 15/15 · $0.008 | 15/15 · $0.014 |
| Bar chart without value labels (8 bars) | 8/8 · $0.0002 | 8/8 · $0.0003 | 8/8 · $0.005 | 8/8 · $0.008 |
| Table screenshot, 36 rows × 8 columns (288 cells) | **288/288** · $0.0008 | 288/288 · $0.0012 | 288/288 · $0.015 | 288/288 · $0.030 |
| 6-page deck PDF with text layer (53) | 53/53 · $0.0013 | 53/53 · $0.0016 | 53/53 · $0.027 | 53/53 · $0.054 |
| The same deck as an image-only scan (53) | **53/53** · $0.0012 | 53/53 · $0.0015 | 53/53 · $0.025 | 53/53 · $0.050 |
| **All 13 inputs, one pass** | **486.5/489 · $0.0057** | 488.5/489 · $0.0081 | **489/489 · $0.118** | 489/489 · $0.230 |

Haiku figures are the mean of 2 runs; Sonnet and Opus ran once. **Opus 5.5 had the same score at the same price**
(489/489, $0.230). Every one of the 91 responses over both rounds parsed against its schema, and every one stopped with
`end_turn`.

- **A screenshot costs about 1.5K input tokens; a slide PDF about 1.7–1.85K a page.** On Haiku that's $0.0002 a
  screenshot and $0.0002 a page, so 1,000 pages come to about $0.20. On Opus it's about $0.01 a screenshot and $0.009 a
  page, answer included.
- **The scanned PDF read as well as the text one and cost less** (10,170 against 11,107 input tokens). A PDF page is
  sent as an image *plus* its text layer, so the text layer adds tokens without adding anything here.
- **Chart reading is precise.** Every model read every unlabelled bar within 0.1 s on a 60 s axis (mean error
  0.02–0.06 s).
- **Haiku's one real weakness: it fills in fields it can't see.** The cropped screenshot shows only the balance
  block. Asked to "return null; never guess", Haiku low twice filled `applies_to` from the page's description
  sentence ("used by the API, Claude Code, and Playground"). Haiku low and high together also set
  `payment_method_on_file: false` three times out of four. Sonnet 5.6 and Opus (5.5 and 5.6) returned null for all seven missing fields.
- **Effort didn't matter.** Haiku high thought more (out tokens 2–3×) and cost 40% more, for one more right field.
  Opus 5.6 medium and Haiku low wrote *the same number of output tokens* on the chart, the table and the decks (145,
  1164, 442): neither thought, they only wrote the JSON. So Opus's 40× is nearly all its price ($4 against $0.10 per M).

## Setup

- [`vision.py`](vision.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. The `anthropic` SDK (2.17), `img2pdf` and `matplotlib` come through `uv`.
- **One request per input**: the image or PDF as a base64 block, then one instruction. The answer comes back through
  `output_config.format` (a JSON schema, `additionalProperties: false`, optional fields as `anyOf [type, null]`).
  Non-streaming, `max_tokens` 16000, no system prompt, no caching (each input is sent once).
- **Inputs, all our own, with answers known in advance** (in `data/`, built by `vision.py prep`):
  - **Billing screenshots** from trials 00–11 (941×442 to 1568×737 px). The balances were checked against the trial
    READMEs. One, `b01`, is a crop that shows only the balance block, so 7 of its 9 fields should be null.
  - **Session trace** from trial 07 (1568×737 px). Dense UI with an ID like `sesn_01H2s8YTVacet2qKxHSXHbNA`, token
    counts such as "43.8K", and the agent's answer, from which the bug count and function names are taken.
  - **Chart:** mean latency per config in trial 09, drawn with matplotlib with no value labels (1080×540 px).
    A bar counts as right within 1.5 s.
  - **Table:** the first 36 trial 09 rows from trial 11's `api-runs.csv`, 8 columns in a 7.5 pt font (1089×979 px).
    Graded cell by cell.
  - **Deck:** trial 11's Haiku deck PDF (6 pages, text layer). It has a 10-row table, a 5-bar chart with labels, and
    a 5-row table. Its answers come from `pdftotext`. The **scan** is the same PDF rasterised at 150 dpi
    (`pdftoppm`) and rebuilt with `img2pdf`, so it has no text layer (`pdftotext` returns nothing).
- **Grading** (`vision.py grade`): numbers within 0.005, strings compared case-insensitively with spaces collapsed
  and en dashes treated as hyphens, lists by position. Results are in `raw/grades.json`.
- **Configs:** Haiku 5.5 low ×2, Haiku 5.5 high ×2 and Opus 5.5 medium ×1, the control. Trial 09 had shown that
  Haiku low suffices for extraction. The second round ran Opus 5.6 medium ×1 and Sonnet 5.6 low ×1 on the same 13 files
  ([`raw-5.6/`](raw-5.6/)).

```mermaid
flowchart LR
    S[screenshots, chart, table] --> R
    P[deck PDF] --> R
    P -->|pdftoppm + img2pdf| Q[scan PDF] --> R
    R["messages.create<br/>image / document block<br/>+ output_config.format"] --> J[JSON, schema-valid]
    J --> G[grade vs known answers]
```

## Commands

```bash
./run.sh prep                 # copy/build the 13 inputs into data/
./run.sh tokens               # count_tokens per input on Haiku and Opus (free) -> raw/tokens.json
./run.sh run haiku-low 1      # also: haiku-low 2, haiku-high 1, haiku-high 2, opus-medium 1, sonnet-low 1
./run.sh grade                # -> raw/grades.json
```

## Results

**Input tokens per item** (`count_tokens` on Haiku 5.5, including the prompt and the schema; Sonnet 5.6 and Opus 5.6 count
up to 102 tokens more per request for the same input):

| Item | Size | Tokens |
| ---- | ---- | ------ |
| Billing screenshot 941×442 / 941×470 | 28 KB JPEG | 1,478 / 1,512 |
| Billing screenshot 1568×737 | 57 KB JPEG | 2,446 |
| Cropped screenshot 624×288 | 36 KB PNG | 1,187 |
| Session trace 1568×737 | 100 KB JPEG | 2,300 |
| Chart 1080×540 | 35 KB PNG | 1,119 |
| Table 1089×979 | 180 KB PNG | 1,666 |
| Deck, 6 pages, text layer | 77 KB PDF | 11,107 |
| Deck, 6 pages, 150 dpi scan | 482 KB PDF | 10,170 |

**Per run** (means; Haiku over 2 runs):

| Config | Output tokens | Time (13 calls, in sequence) | Cost | Checks right |
| ------ | ------------- | ---------------------------- | ---- | ------------ |
| Haiku 5.5 low | 3,647 | 27 s | $0.0057 | 486.5/489 |
| Haiku 5.5 high | 8,474 | 42 s | $0.0081 | 488.5/489 |
| Sonnet 5.6 low | 3,823 | 40 s | $0.1179 | 489/489 |
| Opus 5.6 medium | 3,552 | 41 s | $0.2304 | 489/489 |
| Opus 5.5 medium | 3,720 | 44 s | $0.2303 | 489/489 |

**Every miss:**

| Run | Input | Field | Got | Should be |
| --- | ----- | ----- | --- | --------- |
| Haiku low r1, r2 | cropped `b01` | `applies_to` | `["API", "Claude Code", "Playground"]` | null (not visible) |
| Haiku low r1, r2; high r2 | cropped `b01` | `payment_method_on_file` | false | null (not visible) |
| Haiku low r1 | trace | `input_tokens` | "63.5K" (the header's total) | "20" (the usage panel) |

The last one is partly the prompt's fault: the header shows "63.5K / 1.3K" next to the usage panel's "20", and the
prompt didn't say which to use.

## Findings

1. **For extraction from images and PDFs, use Haiku 5.5 low.** It was exact on dense tables (576/576 cells over two
   runs), chart heights, IDs and slide tables, for about $0.0002 a page. That leaves room for a second Haiku pass, or
   a check against rules, at almost no cost.
2. **Make "not present" explicit, and check it.** Haiku fills in fields that aren't on the page from nearby text,
   even when told not to guess. Ways around it, cheapest first:
   - a `visible`/`source_text` field per value, so the model has to quote where it saw it;
   - code that checks that quote against an OCR or text layer;
   - Sonnet 5.6 low, or Opus, for the few inputs where absence matters.

   This matches trial 09: Haiku follows specs, but not instructions to hold back.
3. **Scans are fine, and slightly cheaper than PDFs with a text layer.** Text-layer PDFs cost the page image plus
   the extracted text. For slide-like pages, the scan lost no accuracy. (For text-dense documents, the text layer
   may matter more; untested here.)
4. **Structured outputs just work, on every model tried, with images and PDFs.** No parse failures in 91 calls. On the 5.6
   models a response can stop with `schema_enforcement_failed` when it can't match the schema; none did here, but check
   `stop_reason` before parsing. The
   `anyOf [T, null]` pattern for optional fields is accepted. `count_tokens` accepts `output_config.format` too, so
   cost can be measured for free before a run.
5. **Effort barely moves extraction.** Haiku high cost 40% more for one field more. Opus 5.6 medium didn't think
   at all. For this kind of job, pick by model, not by effort.

**Limits.** Small set (13 inputs), clean digital images (no photos or handwriting), Sonnet and Opus run once. The chart had
gridlines every 10 s. The table was rendered, not photographed.

## Spend

| Item | Cost |
| ---- | ---- |
| `count_tokens` (48 calls) | free |
| Pilot: Haiku low on the first 11 inputs (overwritten by r1) | $0.0048 |
| Haiku low ×2, Haiku high ×2 | $0.0276 |
| Opus 5.5 medium ×1 | $0.2303 |
| **By the runs' own token counts** | **$0.263** |
| **Billing:** $46.49 → $46.22 ([screenshot](screenshots/01-billing-after-vision.jpg); header badge $46.23) | **$0.27** |

- That was the first round. The second, Opus 5.6 and Sonnet 5.6 once each, cost $0.348.

## Next

- Optional, about 1¢: rerun the cropped screenshot on Haiku with a `source_text` field per value, to see if quoting
  stops the guessing.
- Next: [trial 13](../13-haiku-merge/), several Haiku runs merged.
