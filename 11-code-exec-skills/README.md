<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 11: code execution, the Files API and Agent Skills

First run 2026-12-05 on Haiku 5.5 and Opus 5.5; the Opus jobs repeated 2026-12-29 on Opus 5.6. **The second round also corrects
the first one's explanation of what makes a slide deck expensive.**

**Question.** What do Anthropic's sandbox jobs cost on the credit? The three are data analysis with the code
execution tool, an Excel workbook from the `xlsx` skill, and a PowerPoint deck from the `pptx` skill. Are the files
right, and which model is worth it?

**Short answer.** Everything worked and every result was correct. Haiku 5.5 was enough. A deck is expensive on Opus because
of how the model looks at its own slides, and one paragraph in the prompt halves that.

| Job | Haiku 5.5 high | Opus 5.6 medium | Opus 5.5 medium | Result |
| --- | -------------- | --------------- | --------------- | ------ |
| Analysis of a 156-row CSV (5 exact questions) | **$0.0034** | $0.047 | $0.057 | all 5/5 |
| Workbook (3 sheets, formulas, chart) | **$0.019** | $0.31 | $0.37 | all 40 checked values right in each, 72–90 formulas, no errors |
| 6-slide deck, rendered and self-checked | **$0.071** | **$3.16** | **$3.12** | all clean; Opus's are more polished |
| The same deck, viewing only small files | — | **$1.55** | — | as clean and as polished |

- **The sandbox is free for us.** Execution time is billed only beyond 1,550 free hours a month (then $0.05 an
  hour). Uploading, listing and downloading files is free too. What you pay for is tokens.
- **Looking at an image in the sandbox costs about one token per base64 character of the file.** A 60 KB picture is ~78K
  tokens. Sent to the API as an ordinary image block, a picture that size is ~1.2K ([trial 12](../12-vision-pdf/)). So the
  *file size* of the renders sets the price of a deck, not how many times the model looks: Opus 5.6 looked **once**, at one
  383 KB montage of all six slides, and paid as much as Opus 5.5 did for six separate looks.
- **Tell the model to shrink before it looks.** With "view only a JPEG at most 1000 px wide, under 40 KB" added to the prompt,
  the deck cost $1.55 instead of $3.16.
- **Files come back only from `$OUTPUT_DIR`.** The prompt named another folder, and Opus 5.5 obeyed it, so no file came
  back until a Haiku call in the same container copied it over for $0.002. Opus 5.6 and Haiku used `$OUTPUT_DIR` by
  themselves.
- **In the first round Billing dropped $3.80, against $3.64 by the runs' own token counts.** The likely reason for the 16¢ gap
  is Haiku 5.5's price above 100K tokens of context ($0.50/$2.50, 5×), which the deck job's later steps passed. The
  response doesn't report this, and the Cost page can't confirm it: it has no long-context line, and its context-window
  grouping splits at 200K, not 100K. It stays the likely cause, unconfirmed.

## Setup

- [`skills.py`](skills.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. The `anthropic` SDK comes through `uv`.
- **Inputs, our own data**, uploaded once with `client.files.upload` (IDs in `raw/files.json`; the second round used the same files):
  - [`data/api-runs.csv`](data/api-runs.csv): every API run of trials 09–10, 156 rows (tokens, latency, cost,
    score).
  - [`data/trials.md`](data/trials.md): the trial index and the recommendations so far.
- **Requests:**
  - Messages API with `code_execution_20260521` and the file attached as a `container_upload` block.
  - Top-level `cache_control`, streaming, `pause_turn` handled (none happened).
  - Skills: `container={"skills": [{"type": "anthropic", "skill_id": "xlsx" | "pptx", "version": "latest"}]}`, with
    no beta header.
- **Output files:** every `file_id` found inside a code execution result block is downloaded with
  `client.files.download` into `out/<job>-<config>/` (second round: `out-5.6/`). The name is cut to its basename.
- **Jobs:**
  - **analyze:** 5 questions over the CSV, each exact: cost per model, best review config and its cost, a
    correlation, the web trial's share, cheapest config per point. Ground truth is [`truth.py`](truth.py).
  - **xlsx:**
    - `Runs` as an Excel table.
    - `By config`, with counts, sums and means as `COUNTIFS`/`SUMIFS`/`AVERAGEIFS` formulas and a chart.
    - `Web`.
    - Recalculated, with no formula errors.

    [`check_xlsx.py`](check_xlsx.py) compares every cached value in `By config` with values computed from the CSV.
  - **pptx:** a 6-slide deck for a manager from `trials.md`, rendered to PNG and PDF in the sandbox, checked by the
    model and fixed. [`sheet.py`](sheet.py) makes a contact sheet that I looked at.
  - **pptxsmall:** the same deck, with one more paragraph: *"Before you view any image, make a small copy of it and view only
    that: a JPEG at most 1000 px wide, under 40 KB (check the size with stat). Never view a PNG. The final renders you save
    can stay full size."*
- **Configs:** Haiku 5.5 high, and Opus medium as the quality check (5.5 in the first round, 5.6 in the second).
- [`viewcost.py`](viewcost.py) measures what a look costs: three pictures of the same 1000 × 700 px but of different file
  sizes, each viewed once by Haiku 5.5.

```mermaid
flowchart LR
    D[data/*.csv, *.md] -->|files.upload, free| F[(Files API)]
    F -->|container_upload| R[Messages request<br/>code_execution + skills]
    R --> C[Sandbox container<br/>Python 3.11, no network<br/>skill files in /skills]
    C -->|saved in $OUTPUT_DIR| O[file_ids in result blocks]
    O -->|files.download, free| L[out/job-config/]
```

## Commands

```bash
./run.sh upload
./run.sh run analyze haiku-high;  ./run.sh run analyze opus-medium
for j in xlsx pptx; do for c in haiku-high opus-medium; do ./run.sh run $j $c & done; done; wait
./run.sh recover xlsx opus-medium /mnt/user-data/outputs/credit-runs.xlsx   # copy into $OUTPUT_DIR, same container
python3 truth.py
# second round
for j in analyze xlsx pptx pptxsmall; do ./run.sh run $j opus-medium; done    # Opus 5.6, into raw-5.6/ and out-5.6/
env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits uv run -q --no-project --with anthropic python viewcost.py
uv run -q --no-project --with openpyxl python check_xlsx.py out/xlsx-*/credit-runs.xlsx
uv run -q --no-project --with pillow python sheet.py pptx-haiku-high pptx-opus-medium
```

## Results

| Run | Code calls | Cache write | Cache read | Output (thinking) | Time | Cost | Files |
| --- | ---------- | ----------- | ---------- | ----------------- | ---- | ---- | ----- |
| analyze Haiku high | 4 | 15.3K | 35.0K | 2,320 (595) | 14 s | $0.0034 | — |
| **analyze Opus 5.6** | 1 | 5.5K | 3.3K | 952 (73) | 9 s | $0.0475 | — |
| analyze Opus 5.5 | 2 | 5.8K | 7.6K | 1,313 (45) | 17 s | $0.0570 | — |
| xlsx Haiku high | 19 | 36.7K | 468K | 18,666 (6,735) | 90 s | $0.0186 | credit-runs.xlsx |
| **xlsx Opus 5.6** | 7 | 27.8K | 96K | 7,814 (1,225) | 111 s | $0.3148 | credit-runs.xlsx |
| xlsx Opus 5.5 | 9 | 41.6K | 118K | 6,975 (568) | 73 s | $0.3712 | (recovered, +$0.0022) |
| pptx Haiku high | 17 | 252K | 1,573K | 46,936 (33,041) | 240 s | $0.0707 | .pptx, .pdf, 6 PNG |
| **pptx Opus 5.6** | 6 | 527K | 1,083K | 15,592 (6,388) | 153 s | $3.1611 | .pptx, .pdf, 6 PNG |
| **pptxsmall Opus 5.6** | 10 | 233K | 501K | 14,436 (5,171) | 143 s | $1.5536 | .pptx, .pdf, 6 PNG |
| pptx Opus 5.5 | 18 | 431K | 2,636K | 21,827 (9,044) | 232 s | $3.1193 | .pptx, .pdf, 6 PNG |

**What a look costs.** Tokens written to the cache against the base64 size of the files viewed:

| Run | Images viewed | Base64 characters | Cache write, tokens |
| --- | ------------- | ----------------- | ------------------- |
| `viewcost.py`, flat PNG, 1000 × 700 px | 1 | 4,908 | 7,857 |
| `viewcost.py`, noisy JPEG, same size in pixels | 1 | 43,216 | 44,109 |
| `viewcost.py`, noisier JPEG, same size in pixels | 1 | 79,996 | 78,441 |
| pptx Opus 5.6 | 1 | 511,076 | 526,505 |
| pptx Opus 5.5 | 6 | 409,592 | 431,120 |
| pptxsmall Opus 5.6 | 6 | 208,324 | 232,920 |

```mermaid
xychart-beta
    title "Tokens written to the cache, by base64 characters viewed (thousands)"
    x-axis ["5", "43", "80", "208", "410", "511"]
    y-axis "tokens (thousands)" 0 --> 550
    bar [8, 44, 78, 233, 431, 527]
```

Every other token in the run (the skill's instructions, the code, the notes) is the small difference. The three controlled
pictures give 0.94 tokens per character.

**Checks:**
- **analyze:** all three returned exactly the ground truth. Cost by model: Fable $3.685, Haiku $0.3859, Opus $4.5015,
  Sonnet $1.3664. Best review config: opus-high, at $0.2045 mean. r = 0.854. Web share 0.2417. Cheapest per point:
  haiku-low.
- **xlsx** (`check_xlsx.py`):

  | Workbook | `By config` formulas | `Web` formulas | Chart | Frozen panes | Cached values vs truth |
  | -------- | -------------------- | -------------- | ----- | ------------ | ---------------------- |
  | Haiku | 47 | 38 | 1 | yes | **40/40** |
  | Opus 5.6 | 40 | 32 | 1 | yes | **40/40** |
  | Opus 5.5 | 45 | 45 | 1 | yes | **40/40** |

  All have the 3 sheets asked for, with `Runs` as an Excel table.
- **pptx:** all four decks have 6 slides, no overflow, and numbers from the source. Contact sheets:
  [Haiku 5.5](out/pptx-haiku-high/contact.png), [Opus 5.6](out-5.6/pptx-opus-medium/contact.png),
  [Opus 5.6, small views](out-5.6/pptxsmall-opus-medium/contact.png), [Opus 5.5](out/pptx-opus-medium/contact.png).
  - **Opus 5.6:** the best looking of the four, with titles that state the finding ("Half the credit is left, until December
    23"). It pointed out the one figure it had worked out itself. Viewing small files cost nothing in quality.
  - **Opus 5.5:** icons, a stacked bar of where the $100 went (its "8 other trials $2.58" is right), and a "~37× less"
    callout. One figure is off: `claude -p` on Opus shows 6¢, the midpoint of the source's "$0.05–0.07", where
    trial 02 measured 7.15¢.
  - **Haiku:** plainer, with stat cards, a progress bar and tables. One next-step slide drifts from the findings: it
    suggests Haiku for the remaining code fixes, where we chose Opus 5.5 high.

## Findings

1. **Use Haiku 5.5 for sandbox work with a clear spec.** On analysis, a workbook and a deck it matched Opus on
   correctness at 2–7% of the cost. Opus's deck was better designed, but not worth 44×.
2. **Keep the files the model looks at small.** The sandbox's `view` returns the picture as base64 text, and that text is what
   you pay for: about 1 token a character, at the cache write price once and the cache read price on every later step.
   - Ask for a JPEG under 40 KB, or smaller. Six such looks still wrote 208K of the 233K tokens in the $1.55 run.
   - A montage doesn't help by itself: one 383 KB montage cost as much as six separate slides.
   - Or don't look in the sandbox: get the PDF back, turn the pages into images here, and send them as ordinary image blocks
     at ~1.2–2.5K tokens each.
   - **The first round blamed the number of looks** ("each step rereads every image seen so far"). Rereading does cost, at 5%
     of the input price on Opus, but it was $0.53 of that $3.12; writing the files to the cache once was $2.16.
3. **Save outputs to `$OUTPUT_DIR` and don't name another folder.** Only files there come back as `file_id`s. The
   skill's instructions use it, and a prompt that names another path overrides them. A file left elsewhere can be
   recovered for pennies by reusing the container. Containers are kept 30 days, checkpointed after 5 minutes idle.
4. **Haiku 5.5 has a long-context price, and it shows up in tool loops.** Above 100K tokens of context Haiku costs
   5× ($0.50/$2.50), which `usage` doesn't flag. This is the likely cause of Billing's extra 16¢ (the Cost page
   has no line that could confirm it; see the summary). Haiku stays
   cheap; just budget it at 5× for loops that grow past 100K.
5. **The usage object doesn't count code execution here.** It had only `web_search_requests` and
   `web_fetch_requests`, both 0, so code calls were counted from the `server_tool_use` blocks. Container time isn't
   reported either. It's free within the monthly hours.
6. **The Files API works with an `ant` profile**, with no key and no beta header: `client.files.upload / download /
   retrieve_metadata`. Downloads work only for files the sandbox created. The two inputs and 18 output files stay
   on the org, which costs nothing; they can be deleted with `client.files.delete`.

**Limits.** One run per job and model. The xlsx and analysis tasks were small (156 rows). The token-per-character rate was
measured on Haiku 5.5 and matches what Opus paid; it is what we saw, not something the docs state.

## Spend

| Item | Cost |
| ---- | ---- |
| First round, by the runs' own token counts: 3 jobs × 2 models + a recovery | $3.64 |
| First round, by **Billing** ([screenshot](screenshots/01-billing-after-skills.jpg)) | **$3.80** |
| Second round: analyze $0.047, xlsx $0.315, pptx $3.161, pptxsmall $1.554 | $5.08 |
| Second round: `viewcost.py`, on Haiku | $0.02 |

## Next

- Budget long Haiku loops at the over-100K price.
- [Trial 12](../12-vision-pdf/): vision, PDF and structured outputs. Keep it on Haiku, plus one Opus control without a
  render-and-look loop.
