# Evaluation, performance and cost

Every number below is labelled:
- **MEASURED**: produced by a run recorded in this repository (result file named);
- **ESTIMATED**: worked out from prices or assumptions, never run;
- **NOT AVAILABLE**: unknown.

## Why false-MATCH is the headline

A false `MATCH` (PASS) means a real problem was called fine: the wrong chiller gets installed, or a short delivery is signed off. A `CANNOT_MATCH` (REVIEW) costs a person a minute. So the metrics, in order of importance, are:

1. false-MATCH;
2. false-HOLD: a fine item stopped for no reason;
3. false-REVIEW: an item sent to a person that the rules could have decided;
4. exact-case accuracy.

## Datasets

| Set | What | How it was made | Held out? |
|---|---|---|---|
| Beta | 35 cases, Project Beta records | labels rendered from the CSVs in code, then degraded in code (tilt ±8°, blur ≤1.5 px, brightness 0.6–1.2×, JPEG quality 40–70): `eval/build_beta.py` | yes: never used while tuning |
| Gamma | 14 cases, 13 real photos, Project Gamma records | openly licensed Wikimedia Commons nameplate photos (`eval/real_photos/credits.json`); orders written around the products visible in them | yes |

Neither set was edited after a run to change its score. Expected answers live in `eval/cases_*.jsonl`. The code under test never reads them.

## Results

### Gamma: real photographs (MEASURED, 2026-11-29)

`eval/results_gamma_gpt-4.1-mini_2026-11-29.json`, AI Pipe `gpt-4.1-mini`, no fallback (every case answered by `gpt-4.1-mini`).

| Metric | Value |
|---|---|
| Cases exactly right | **14 / 14** |
| False-MATCH | **0** |
| False-HOLD | 0 |
| False-REVIEW | 0 |
| Errors | 0 |
| `CANNOT_MATCH` share | 57% (8 of 14 cases are expected to be: unreadable plate, no model number, or not on any order) |
| Latency per case | mean 8.14 s, p90 11.45 s |
| Cost per case | $0.0026 (total $0.0361) |
| Tokens per case | mean 4,623 input, 455 output (max 6,927 input) |

Per code (precision / recall): MATCH 1.00 / 1.00 (4), WRONG_LOCATION 1.00 / 1.00 (1), NOT_APPROVED 1.00 / 1.00 (1), CANNOT_MATCH 1.00 / 1.00 (8).

Caveat: 14 cases is a small sample. A single miss would move accuracy by 7 points.

An earlier `gpt-4.1-mini` run on Gamma (2026-11-28, before two matching fixes for label words and part numbers) scored 12/14 with both misses safe `CANNOT_MATCH`. Its result file was not kept, so it is not counted here.

### Gamma with the fallback model (MEASURED, 2026-11-28)

`eval/results_gamma_qwen_qwen3.8-27b.json`, Groq free tier `qwen/qwen3.8-27b`.

| Metric | Value |
|---|---|
| Cases exactly right | 8 / 14 |
| False-MATCH | 0 |
| Errors | 3 (rate limits or request errors) |
| Latency per case | mean 44.5 s, p90 58.2 s |
| Cost | NOT AVAILABLE (Groq's free tier reports no cost) |

The fallback is slower and reads fewer model codes. It never produced a wrong `MATCH`.

### Beta: synthetic held-out set, after the fix (MEASURED, 2026-12-02)

`eval/results_beta_gpt-4.1-mini_2026-12-02.json`, AI Pipe `gpt-4.1-mini`, no fallback (every case answered by `gpt-4.1-mini`; 0 fallback cases).

| Metric | Value |
|---|---|
| Cases exactly right | **34 / 35** |
| False-MATCH | **0** |
| False-HOLD | 0 |
| False-REVIEW | 0 |
| Errors | 1 (`xfmr2_wrong_room_degraded`: provider read timeout after 120 s) |
| `CANNOT_MATCH` share | 12% (all 5 expected: unknown model ×2, ambiguous duplicate ×2, photo of nothing) |
| Latency per case | all 35: mean 11.9 s, p90 14.1 s · the 34 answered: mean 8.7 s, p90 13.8 s (the timeout alone took 121 s) |
| Cost | $0.0445 total, $0.0013 per case |
| Tokens per case | mean 1,834 input, 335 output |

Per code (precision / recall):

| Code | Precision | Recall | Cases |
|---|---|---|---|
| MATCH | 1.00 | 1.00 | 16 |
| NOT_APPROVED | 1.00 | 1.00 | 10 |
| CANNOT_MATCH | 1.00 | 1.00 | 5 |
| SPEC_DEVIATION | 1.00 | 1.00 | 4 |
| SHORT | 1.00 | 1.00 | 2 |
| WRONG_LOCATION | 1.00 | 0.83 | 5 of 6; the 6th is the timeout |

**The error.** One request timed out at the provider; no verdict was produced, so it is counted as wrong. Re-run alone the same day, the case returned the expected `WRONG_LOCATION` in 7.3 s (`eval/results_beta_retry_timeout_gpt-4.1-mini_2026-12-02.json`, case file `eval/cases_beta_retry_timeout.jsonl`). The retry is reported separately; the official Beta result stays 34/35.

**Cache:** none by design. Each case runs on a fresh ledger, so every photo is a real model call.

### Beta: synthetic held-out set (MEASURED, 2026-11-27, before a fix)

`eval/results_beta_gpt-4.1-mini.json`, AI Pipe `gpt-4.1-mini`.

| Metric | Value |
|---|---|
| Cases exactly right | 34 / 35 |
| False-MATCH | 1 |
| `CANNOT_MATCH` share | 12% |
| Latency per case | mean 6.4 s, p90 8.4 s |
| Cost per case | $0.0013 |

**What went wrong.** In the degraded "room sign sets the room" case, the model read the sign's name ("WHITE SPACE A") instead of its code ("GF-WH-A"). The room stayed unknown, the location check never ran, and a transformer in the wrong room came back `MATCH`.

**How it was fixed** (`core.py`, with tests):
- signs now match on code *or* name;
- if a sign was sent but matched no room, no nameplate in that check can be `MATCH`.

Both room-sign cases returned `WRONG_LOCATION` when re-run after the fix.

The full re-run after the fix is the 2026-12-02 result above. To run Beta again:

```bash
uv run --env-file .env python eval/run.py
```

## Performance and cost report

### Per inspection

| Item | Value | Label |
|---|---|---|
| Model calls | 1 per photo not seen before; 0 for a photo already in the ledger; at most 6 per check | MEASURED (code + `calls[]` in each result) |
| Extra calls on failure | 1 more per photo when Groq fallback is configured; up to 4 tries per provider on HTTP 429 | MEASURED (code + tests) |
| Latency, real photo, `gpt-4.1-mini` | mean 8.1 s, p90 11.5 s | MEASURED (Gamma) |
| Latency, synthetic label, `gpt-4.1-mini` | mean 8.7 s, p90 13.8 s for answered cases (2026-12-02); mean 6.4 s, p90 8.4 s on 2026-11-27 | MEASURED (Beta) |
| Latency, single check through MCP stdio | 5.0 s | MEASURED (2026-11-29 probe, one VFD-1 plate) |
| Latency, single check through the web app | 6.6 s | MEASURED (2026-11-29, one photo) |
| Cost, real photo, `gpt-4.1-mini` | $0.0026 | MEASURED (Gamma) |
| Cost, synthetic label, `gpt-4.1-mini` | $0.0013 (both Beta runs) | MEASURED (Beta) |
| Tokens, synthetic label | ~1,830 in, ~340 out | MEASURED (Beta, 2026-12-02) |
| Tokens, real photo | ~4,600 in, ~460 out | MEASURED (Gamma) |
| Latency and cost, Groq `qwen/qwen3.8-27b` | 44.5 s; cost unknown | MEASURED latency; cost NOT AVAILABLE |
| Latency and cost, Anthropic `claude-opus-5-5` | about $0.01–0.03 per photo | ESTIMATED from the price table in `extract.py`; never run |
| Matcher, ledger, draft actions | milliseconds, no cost | MEASURED (test suite timings) |

### How the pipeline saves time and money

- **Photo compression:** the web app shrinks photos to 1600 px on the long side, JPEG 0.85, before upload. MCP callers send whatever they send (≤ 10 MB).
- **Cache:** the transcription of each photo is stored by SHA-256. Sending the same photo again costs nothing, and its receipts are never counted twice.
  - Refusals are not cached.
  - The cache key does not include the model, so after a model switch an old reading is reused.
- **Fallback:** a network/HTTP error or an unusable reply moves to the next provider: AI Pipe account 1, then account 2 (`AIPIPE_API_KEY_SECONDARY`, if set), then Groq (if `GROQ_API_KEY` is set). The result records this in `calls[].account`, `calls[].fallback_from` and `calls[].fallback_reasons` (for example `HTTP 429` or `timeout`; never the provider's response body). A malformed-request error (HTTP 400, 413, 415, 422) skips the other AI Pipe account, because it would refuse the same request.
- **Retries:** HTTP 429 is retried with a bounded wait: the provider's `retry-after` (max 60 s) or 15/30/45 s. The last provider in the chain tries up to 4 times; an AI Pipe account with a provider after it tries twice, then hands off.
- **Measurements:** all results in this document were measured before the second AI Pipe account was added (2026-12-06), with one account and Groq.
- **Errors:** other errors fall through to the fallback or come back as a clear error (web: HTTP 502; MCP: tool error).

### What each result records

Each `CheckResult.calls[]` entry records:
- provider;
- requested and answering model;
- fallback;
- input/output tokens;
- cost;
- duration;
- cached or not.

A value the provider did not report is `null`, never 0. Eval result files add per-case latency, tokens and the answering model.
