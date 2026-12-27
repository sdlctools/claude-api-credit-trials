<!-- date: 2026-12-05 -->
# Trial 11: code execution, the Files API and Agent Skills

**Question.** What do Anthropic's sandbox jobs cost on the credit? The three are data analysis with the code
execution tool, an Excel workbook from the `xlsx` skill, and a PowerPoint deck from the `pptx` skill. Are the files
right, and which model is worth it?

**Short answer.** Everything worked and every result was correct. Haiku 5.5 was enough, and Opus 5.5 on a deck was
the expensive mistake.

| Job | Haiku 5.5 high | Opus 5.5 medium | Result |
| --- | -------------- | --------------- | ------ |
| Analysis of a 156-row CSV (5 exact questions) | **$0.0034** | $0.057 | both 5/5 |
| Workbook (3 sheets, formulas, chart) | **$0.019** | $0.37 | both: all 40 checked values right, ~90 formulas, no errors |
| 6-slide deck, rendered and self-checked | **$0.071** | **$3.12** | both clean; Opus's is more polished |

- **The sandbox is free for us.** Execution time is billed only beyond 1,550 free hours a month (then $0.05 an
  hour). Uploading, listing and downloading files is free too. What you pay for is tokens.
- **Looking at images makes a turn expensive.** The deck job renders slides and reads them back, so each step rereads
  a growing context of images. Opus wrote 431K tokens to cache and read 2.6M: $3.12 for a deck that Haiku made, just
  as clean, for 7¢.
- **Files come back only from `$OUTPUT_DIR`.** My prompt named another folder, and Opus obeyed it, so no file came
  back. One Haiku call in the same container copied the file over for $0.002. Haiku had noticed `$OUTPUT_DIR` by
  itself.
- **Billing dropped $3.80, against $3.64 by the runs' own token counts.** The likely reason for the 16¢ gap is
  Haiku 5.5's price above 100K tokens of context ($0.50/$2.50, 5×), which the deck job's later steps passed. The
  response doesn't report this. The Cost page can't confirm it (checked 2026-12-05, trial 15): its token types
  are input, cache writes (5 min, 1 h), cache reads and output, with no long-context line; its context-window
  grouping splits at 200K, not 100K; and Haiku for Dec 5 is one cent-rounded figure ($0.70) shared by six trials
  (`screenshots/cost-haiku-by-token-type-2026-12-05.jpg`). It stays the likely cause, unconfirmed.

## Setup

- [`skills.py`](skills.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. The `anthropic` SDK comes through `uv`.
- **Inputs, our own data**, uploaded once with `client.files.upload` (IDs in `raw/files.json`):
  - [`data/api-runs.csv`](data/api-runs.csv): every API run of trials 09–10, 156 rows (tokens, latency, cost,
    score).
  - [`data/trials.md`](data/trials.md): the trial index and the recommendations so far.
- **Requests:**
  - Messages API with `code_execution_20260521` and the file attached as a `container_upload` block.
  - Top-level `cache_control`, streaming, `pause_turn` handled (none happened).
  - Skills: `container={"skills": [{"type": "anthropic", "skill_id": "xlsx" | "pptx", "version": "latest"}]}`, with
    no beta header.
- **Output files:** every `file_id` found inside a code execution result block is downloaded with
  `client.files.download` into `out/<job>-<config>/`. The name is cut to its basename.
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
- **Configs:** Haiku 5.5 high and Opus 5.5 medium, per trial 09: Haiku for specified work, Opus as the quality
  check.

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
uv run -q --no-project --with openpyxl python check_xlsx.py out/xlsx-*/credit-runs.xlsx
uv run -q --no-project --with pillow python sheet.py pptx-haiku-high pptx-opus-medium
```

## Results

| Run | Code calls | Cache write | Cache read | Output (thinking) | Time | Cost | Files |
| --- | ---------- | ----------- | ---------- | ----------------- | ---- | ---- | ----- |
| analyze Haiku high | 4 | 15.3K | 35.0K | 2,320 (595) | 14 s | $0.0034 | — |
| analyze Opus medium | 2 | 5.8K | 7.6K | 1,313 (45) | 17 s | $0.0570 | — |
| xlsx Haiku high | 19 | 36.7K | 468K | 18,666 (6,735) | 90 s | $0.0186 | credit-runs.xlsx |
| xlsx Opus medium | 9 | 41.6K | 118K | 6,975 (568) | 73 s | $0.3712 | (recovered, +$0.0022) |
| pptx Haiku high | 17 | 252K | 1,573K | 46,936 (33,041) | 240 s | $0.0707 | .pptx, .pdf, 6 PNG |
| pptx Opus medium | 18 | 431K | 2,636K | 21,827 (9,044) | 232 s | $3.1193 | .pptx, .pdf, 6 PNG |

**Checks:**
- **analyze:** both returned exactly the ground truth. Cost by model: Fable $3.685, Haiku $0.3859, Opus $4.5015,
  Sonnet $1.3664. Best review config: opus-high, at $0.2045 mean. r = 0.854. Web share 0.2417. Cheapest per point:
  haiku-low.
- **xlsx** (`check_xlsx.py`):

  | Workbook | `By config` formulas | `Web` formulas | Chart | Frozen panes | Cached values vs truth |
  | -------- | -------------------- | -------------- | ----- | ------------ | ---------------------- |
  | Haiku | 47 | 38 | 1 | yes | **40/40** |
  | Opus | 45 | 45 | 1 | yes | **40/40** |

  Both have the 3 sheets asked for, with `Runs` as an Excel table.
- **pptx:** both decks have 6 slides, no overflow, and numbers from the source. Contact sheets:
  [`out/pptx-haiku-high/contact.png`](out/pptx-haiku-high/contact.png),
  [`out/pptx-opus-medium/contact.png`](out/pptx-opus-medium/contact.png).
  - **Opus:** icons, a stacked bar of where the $100 went (its "8 other trials $2.58" is right), and a "~37× less"
    callout. One figure is off: `claude -p` on Opus shows 6¢, the midpoint of the source's "$0.05–0.07", where
    trial 02 measured 7.15¢.
  - **Haiku:** plainer, with stat cards, a progress bar and tables. One next-step slide drifts from the findings: it
    suggests Haiku for the remaining code fixes, where we chose Opus 5.5 high.

## Findings

1. **Use Haiku 5.5 for sandbox work with a clear spec.** On analysis, a workbook and a deck it matched Opus on
   correctness at 2–6% of the cost. Opus's deck was better designed, but not worth 44×.
2. **Images make a skill turn expensive, more than anything else.** The pptx skill renders slides and looks at them,
   and each step of the loop rereads every image seen so far.
   - On Opus that came to 431K cache writes, which alone cost $2.16, and $3.12 in all.
   - Asking for a rendered self-check doubles as quality control, but on Opus that check costs more than the deck.
   - Cheaper ways: render only at the end; let Haiku do the visual check; or render locally. There's no LibreOffice
     on this machine; `pdftoppm` is enough once the sandbox returns the PDF.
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

**Limits.** One run per job and model. The xlsx and analysis tasks were small (156 rows). Opus's workbook run had my
wrong output path to deal with.

## Spend

| Item | Cost |
| ---- | ---- |
| analyze × 2 | $0.060 |
| xlsx × 2 + recovery | $0.392 |
| pptx × 2 | $3.190 |
| **By the runs' own token counts** | **$3.64** |
| **Billing:** $50.29 → $46.49 ([screenshot](screenshots/01-billing-after-skills.jpg)) | **$3.80** |

- The trial went **over its $1–3 estimate** because of the one Opus deck run ($3.12).
- Spent so far in the research: **$53.51**, with **$46.49** left.

## Next

- Budget long Haiku loops at the over-100K price.
- [Trial 12](../12-vision-pdf/): vision, PDF and structured outputs. Keep it on Haiku, plus one Opus control without a
  render-and-look loop.
