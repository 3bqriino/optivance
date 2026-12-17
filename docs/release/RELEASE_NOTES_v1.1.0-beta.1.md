# Optivance v1.1.0-beta.1 (Beta)

PEP 440: `1.1.0b1` · Python 3.11+ · zero mandatory dependencies

Optivance is now labelled **beta**: everything here is implemented and tested locally
(196/196 strict tests, 16/16 F01–F16 benchmarks), but commands and report formats may still
change before 1.1.0.

## New

| Area | Command |
|---|---|
| Arabic query intelligence (spelling variants, سيو = SEO, dialects, information/product/service need, meaning groups) | `keywords arabic` |
| Deep competitor analysis (topics, page types, structure, internal-link hubs, content opportunities; rankings only from a source-attributed file) | `competitors deep` |
| AI answer-engine readiness per engine and per page | `geo discoverability` |
| AI Tracker: documented tests of real AI citations, kept separate from readiness | `geo tracker …`, `geo visibility` |
| Scheduled change monitoring with alerts | `monitor watch` |
| Multi-site client reports, month-over-month, white-label HTML/PDF | `clients init`, `clients run` |
| Local graphical interface | `gui` |

## AI Tracker observation format

```json
{
  "prompt": "أفضل شركة تصميم مواقع في مصر",
  "platform": "chatgpt",
  "mode": "chatgpt.com, logged out, web search on",
  "locale": "ar-EG",
  "observed_at": "2026-12-17T10:30:00Z",
  "answer_text": "…the full answer text…",
  "cited_urls": ["https://example.com/services/", "https://rival.com/"],
  "evidence": {"type": "screenshot", "reference": "evidence/p001-chatgpt-2026-12-17.png"},
  "source_type": "manual_observation"
}
```

`platform`: chatgpt, gemini, google_ai_overviews, google_ai_mode, claude, perplexity, copilot, other.
`evidence.type`: screenshot, share_link, api_response_sha256, screen_recording, export_file.
Records without evidence, with a future date, or with `source_type` other than
`manual_observation` / `user_export` / `authorized_provider` are rejected.

Automated runs (`geo tracker run --provider openai|gemini --model <id>`) need
`OPTIVANCE_OPENAI_API_KEY` or `OPTIVANCE_GEMINI_API_KEY` in the environment. API answers can
differ from what chatgpt.com or gemini.google.com show a signed-in user; those runs are labelled
`api:` in `mode`. They are mock-tested only in this beta.

## Rankings file for `competitors deep --rankings`

CSV or JSON with `keyword`, `domain` or `url`, `position`, `source`, and optional
`search_volume`, `observed_at`, `locale`. Examples of `source`: `gsc_export`, `semrush_export`,
`manual_serp_check`. Rows without a source are rejected and listed in the report.

## Scheduling `monitor watch`

Windows (daily at 08:00):

```powershell
schtasks /Create /SC DAILY /ST 08:00 /TN "Optivance watch" /TR "python -m optivance monitor watch https://example.com --store C:\optivance\watch --fail-on critical --output C:\optivance\watch\last.md"
```

Linux/macOS cron: `0 8 * * * cd /opt/optivance && python -m optivance monitor watch https://example.com --store ./watch`

## Known limits in this beta

- Arabic lexicon is hand-curated (v1.0.0); unknown words fall back to light stems.
- Client reports keep finding text in English; labels and layout are Arabic or English.
- PDF export needs Microsoft Edge, Google Chrome or Chromium installed; otherwise print the HTML.
- Live OpenAI/Gemini tracker runs are mock-tested only.
