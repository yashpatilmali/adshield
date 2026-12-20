# AdShield AI: Your Smart Advertisement Truth Detector

**Don't Just Believe the Ad. Verify It.**

AdShield AI is a digital claim and ad deception auditor. Paste an advertisement or upload a banner, and it marks the
phrases that deserve a second look, gives a 0 to 100 Compliance Trust Score, and tells you what to check before paying.

It works with **no API key and no internet**. Google Gemini can be switched on as an optional second reader.

---

## Quick start

You need **Python 3.11+** and **Node.js 22.12+** (20.19+ also works) to build the frontend once.

### 1) Build frontend (once)

```bash
cd frontend
npm install
npm run build
cd ..
```

### 2) Run backend

**macOS / Linux**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your GEMINI_API_KEY in backend/.env (optional)
uvicorn app.main:app --port 8000
```

**Windows (PowerShell)**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then add your GEMINI_API_KEY in backend/.env (optional)
uvicorn app.main:app --port 8000
```

Open **http://localhost:8000**. Stop with `Ctrl+C`.

Next time:
```bash
cd backend
source .venv/bin/activate      # Windows: .\.venv\Scripts\Activate.ps1
uvicorn app.main:app --port 8000
```

## Frontend dev (optional)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (`/api` proxies to `:8000`). After changes, run `npm run build`.

## Turn on Gemini (optional)

1. Create an API key in Google AI Studio (aistudio.google.com).
2. In `backend`, copy the example settings file:
   - Windows (PowerShell): `Copy-Item .env.example .env`
   - macOS/Linux: `cp .env.example .env`
3. Open `backend/.env` and set:
   ```env
   GEMINI_API_KEY=your-key-here
   GEMINI_MODEL=gemini-2.5-flash
   AI_PROVIDER=gemini
   ```
4. Restart the backend. The top bar changes from "Rule engine only" to "Rules + Gemini AI".

The key stays on the server (backend only). Never put it in any frontend file or `frontend/.env`. 
You can use any Gemini model your Google AI Studio key has access to by changing `GEMINI_MODEL`. 
Quotas and pricing follow Google's current terms.

---

## Overview

### Problem statement (PS 01)

Shoppers meet ads that use fake discounts, false urgency, invented scarcity, unproven claims, loose guarantees and hidden
conditions. Most people cannot spot all of these while a countdown is running. India's Central Consumer Protection
Authority lists tactics such as false urgency and drip pricing among the dark patterns in its 2023 guidelines.

### Solution

An explainable audit. Every point deducted is tied to exact words in the ad, with a plain-language reason and a question
to ask the seller. **Suspicious** means wording matches a pattern worth reviewing; **unverified** means the ad alone
does not provide enough evidence to check a claim. Neither label proves that an ad is false or illegal. A clean result
means no pattern matched; it does not verify the claims.

## Features

- Text audit and image audit (PNG, JPG, JPEG, WEBP) with on-device OCR
- Link checks: URL red flags, safe redirect/final-URL resolution, optional Google Safe Browsing reputation, optional safe content inspection (no JS)
- Three risk dimensions: price and discount, scarcity and urgency, quality and guarantee
- Discount arithmetic check (old price, new price and claimed percentage must agree)
- Colour and underline highlighting: red high, orange medium, yellow needs verification, green no concern found
- Boxes drawn on the uploaded image around flagged lines
- Ad Reality Check Timeline (signature feature)
- Consumer advisory: assessment, seller questions, payment checklist, precautions, final recommendation
- Audit history, dashboard with charts, six sample ads and three sample banners
- Optional Gemini analysis of text and images, with automatic fallback to the rule engine

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React, Vite, Tailwind CSS, React Router, Lucide icons, Recharts, Framer Motion |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Analysis | Deterministic rule engine (49 text rules plus price arithmetic) |
| AI (optional) | Gemini Flash (`gemini-2.5-flash` by default) through the Interactions REST API |
| OCR | RapidOCR on ONNX Runtime (models ship inside the package); Tesseract as a fallback if installed |
| Storage | SQLite |

## Architecture

```
 Browser (React)
    |  REST /api
    v
 FastAPI routes ----> OCR service (images only)
    |                        |
    v                        v
 Audit service <--------- ad text
    |-- Rule engine ........ detector + price analyzer      (always runs)
    |-- AI service ......... Gemini provider + safe merge   (optional)
    |-- Trust score ........ weighted, explainable
    |-- Timeline, highlighter, advisory
    v
 SQLite (audit history, sample ads) + uploaded images
```

### Folder structure

```
.
├── README.md
├── backend/
│   ├── requirements.txt, .env.example, pytest.ini
│   ├── app/
│   │   ├── main.py                 app setup, errors, serves the built frontend
│   │   ├── config.py               settings from environment variables
│   │   ├── routes/                 audit, samples, dashboard, system (health)
│   │   ├── services/
│   │   │   ├── audit_service.py    runs one audit end to end
│   │   │   ├── ocr_service.py      image checks and text extraction
│   │   │   ├── advisory_service.py consumer advice
│   │   │   └── ai/                 base (interface), gemini, merge
│   │   ├── engines/                rules, detector, price_analyzer, trust_score,
│   │   │                           timeline, highlighter, text_utils
│   │   ├── models/                 rule definition
│   │   ├── schemas/                Pydantic request and response models
│   │   ├── database/               SQLite schema and queries
│   │   └── data/                   sample ads
│   └── tests/
└── frontend/
    ├── package.json, vite.config.js, index.html, .env.example
    ├── dist/                       built web app, served by FastAPI
    ├── public/                     favicon and sample banners
    └── src/
        ├── pages/                  Landing, Audit, Dashboard, History, AuditDetail, Samples
        ├── components/             report, highlighting, timeline, charts, layout
        ├── services/api.js         the only code that calls the backend
        ├── hooks/                  useAudit, useApi
        ├── utils/                  risk labels, formatting
        └── assets/                 logo
```

To use a different AI provider, implement the two methods in `services/ai/base.py` and return it from
`get_ai_provider()` in `services/ai/__init__.py`. Nothing else changes.

## How one audit works

1. **Read.** Text is used as typed. Images are checked, then read by OCR.
2. **Match rules.** Each rule finds phrases. Negations such as "no hidden charges" are skipped.
3. **Check prices.** Amounts and percentages are paired and the arithmetic is tested.
4. **Read the ad as a whole.** Stacked pressure, contradictions and guarantees undone by fine print are added.
5. **Ask the AI (optional).** Its findings are accepted only if the quoted words really exist in the ad.
6. **Score, explain, save.**

## Trust score methodology

```
score = 100 - 0.35 x price penalty - 0.30 x urgency penalty - 0.35 x quality penalty
```

- Each finding carries penalty points. Typical values: high 60, medium 35, needs verification 12. Some rules set their
  own value (for example a disease cure claim is 70, a "No.1" claim is 10).
- Each category's penalty is capped at 100.
- A second hit of the same rule costs 40% of its value.
- **Critical-claim limit.** A disease cure, extreme weight loss, a body change on a fixed timetable, or assured
  investment returns limits the score to **45**. Two or more kinds limit it to **25**. Without this, the 35% weight would
  leave a miracle-cure ad at "Medium". The report shows this as a separate line in the calculation.
- AI findings are worth 70 (high), 45 (medium), or 20 (needs verification) points, capped at 100 per category. AI can add concerns and materially lower the score, but it cannot remove a rule finding or raise the score.

| Score | Result |
|---|---|
| 80 to 100 | Low Risk |
| 50 to 79 | Medium Risk |
| 0 to 49 | High Risk |

Missing evidence is not treated as proof of deception. Claims that cannot be checked are labelled **Unverified** and cost
little. "Checks out" is used only for what the ad itself proves, such as two prices matching the stated discount.

## Signature feature: Ad Reality Check Timeline

**What it is.** The ad's tactics listed in the order a reader meets them. Each step shows the phrase, the tactic, what it
means, and how much trust was left after it.

**Who it helps.** Shoppers who want to understand a result, not just see a number. It is useful for first-time online
buyers and for showing a family member why an offer is risky.

**Why it was built.** A single score warns about one ad. Seeing the sequence (big discount, then shortage, then deadline)
teaches the pattern, so people can recognise it in the next one.

## Marketplace listing / chat-fraud checks

AdShield now includes marketplace-specific rules for ad text and pasted chat messages:
- advance/token payment, courier/shipping/registration fee before inspection/delivery
- UPI/QR/collect-request and OTP/PIN/code requests
- off-platform contact (WhatsApp/Telegram/phone), refund/receive-money codes
- too-good-to-be-true price bait

For a marketplace URL (for example OLX/Facebook Marketplace), AdShield's safe static fetch attempts to read listing title, price, description, seller age/name, location claims, and photo-reuse hints. If the specific listing is unavailable (redirected to a generic search/category page), the result is explicitly **Unverified** with buyer checks (meet/inspect first, keep chat on-platform, no advance payment/OTP/UPI PIN, verify item/IMEI, compare photos/price).

These checks are evidence-based and advisory. They do not prove a listing is real or fake.

## Environment variables (`backend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | empty | Enables AI analysis |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name (any Gemini model supported by your API key; e.g. `gemini-2.5-flash`, `gemini-2.0-flash`) |
| `AI_PROVIDER` | `gemini` | Set to `none` to disable AI even with a key |
| `AI_TIMEOUT_SECONDS` | `20` | Longest wait for the AI before falling back to the rule engine |
| `DATABASE_PATH` | `data/adshield.db` | SQLite file; images are stored beside it in `uploads/` |
| `MAX_UPLOAD_MB` | `8` | Largest image accepted |
| `CORS_ORIGINS` | localhost:5173 | Allowed browser origins if the frontend is hosted elsewhere |
| `LINK_INTEL_PROVIDER` | `none` | Optional link reputation provider (`google_safe_browsing` or `none`) |
| `GOOGLE_SAFE_BROWSING_API_KEY` | empty | API key for Google Safe Browsing (used only when provider is enabled) |
| `LINK_CHECK_TIMEOUT_SECONDS` | `8` | Timeout for link checks |
| `LINK_CHECK_MAX_URLS` | `5` | Max URLs checked per audit |
| `LINK_CONTENT_INSPECTION` | `off` | Allow safe destination content inspection (`on`/`off`) |
| `LINK_FETCH_CHECKS` | `off` | Enable safe redirect/final-URL checks during audits when provider/content inspection is not configured

The frontend has one optional variable, `VITE_API_URL`, needed only when the API is on another origin.

## API documentation

Interactive docs are at **http://localhost:8000/docs** while the server runs.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/audit/text` | Audit pasted text. Body: `{"text": "...", "use_ai": false}` |
| POST | `/api/audit/image` | Audit an image. Form fields: `file`, `use_ai`, `use_vision` |
| POST | `/api/links/check` | Check a suspicious link. Body: `{"url":"...", "inspect_content": false, "use_ai": false}` |
| GET | `/api/audit/history` | Past audits. Query: `limit` (1 to 100), `offset`, `risk` |
| GET | `/api/audit/{audit_id}` | One full report |
| GET | `/api/audit/{audit_id}/image` | The stored image of an image audit |
| DELETE | `/api/audit/{audit_id}` | Delete an audit and its image |
| GET | `/api/samples` | The sample ads |
| GET | `/api/dashboard/stats` | Totals, averages, category risk, trend |
| POST | `/api/links/check` | Check a suspicious URL (red flags, redirect/final URL, optional reputation/content cues) |
| GET | `/api/health` | Server status, rule count, whether AI is available |

Errors come back as `{"detail": "readable message"}` with status 400, 404, 413, 415, 422 or 503.

### Try it from a terminal

```powershell
# Windows PowerShell
$body = @{ text = "Only 2 left! Offer ends in 5 minutes."; use_ai = $false } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/audit/text -Method Post -ContentType "application/json" -Body $body
```

```bash
# macOS / Linux
curl -X POST http://localhost:8000/api/audit/text -H "Content-Type: application/json" \
  -d '{"text": "Only 2 left! Offer ends in 5 minutes.", "use_ai": false}'

curl -X POST http://localhost:8000/api/audit/image -F "file=@../frontend/public/banners/flash-sale.png"
```

### Response shape (shortened)

For the text in the example above:

```json
{
  "id": 1,
  "score": { "trust_score": 70, "risk_level": "medium", "dimensions": [ "..." ], "ceiling": null },
  "findings": [ {
    "id": "f1", "severity": "medium", "status": "unverified",
    "title": "Very low stock count", "phrase": "Only 2 left", "start": 0, "end": 11,
    "why": "...", "consumer_explanation": "...", "question": "..."
  } ],
  "segments": [ { "text": "Only 2 left", "level": "medium", "ref": "f1" } ],
  "timeline": [ { "step": 1, "phrase": "Only 2 left", "points_lost": 13, "score_after": 87 } ],
  "advisory": { "final_recommendation": { "action": "Verify before you pay", "text": "..." } },
  "ai": { "requested": false, "used": false }
}
```

## Sample inputs and expected outputs

All six are on the **Sample ads** page. Scores are from the rule engine with AI off.

| Sample | Score | Risk | Main reasons |
|---|---|---|---|
| Seasonal sale with clear terms | 97 | Low | One minor condition; prices and discount agree |
| 90% off smartwatch blast | 22 | High | Deep discount, countdown in minutes, low stock, live viewer count |
| Miracle herbal capsules | 25 | High | Weight-loss and disease-cure promises, guarantee with fine print |
| Flash deal countdown | 70 | Medium | Countdown, low stock, "last chance" |
| 'Free' mixer with hidden charges | 65 | Medium | Delivery fee, tax and installation extra, auto-renewal, no refunds |
| Clear specs, unproven seller claims | 90 | Low | "Most trusted", customer count, "100% genuine" (all unverified) |

Sample banners for image upload are in `frontend/public/banners/` and have one-click buttons on the upload tab.

## Tests

```bash
cd backend
.venv/bin/python -m pytest                  # Windows: .\.venv\Scripts\python.exe -m pytest
```

The tests use a temporary database. AI tests use a fake HTTP transport, so no key or network is needed.

If you have pytest installed in your environment, run:
```bash
python -m pytest backend/tests -q
```

## Three-minute demo script

1. Landing page: click the highlights on the example ad.
2. **Sample ads** > 90% off smartwatch > **Audit this ad**. Show the score, then click a red phrase.
3. Scroll to the timeline, then open "How the score was calculated".
4. **Upload image** > "flash sale" > **Audit Content**. Show the boxes on the banner.
5. Audit the "honest sale" banner to show that a fair ad scores high.
6. Finish on the **Dashboard**.

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found on Windows | Install Python from python.org and tick "Add python.exe to PATH", or use `py -3.12` |
| `pip` cannot find `rapidocr` or `onnxruntime` | Check `python --version`; use 3.11 to 3.13 |
| `DLL load failed` for onnxruntime on Windows | Install the Microsoft Visual C++ Redistributable (x64), then restart |
| The browser shows "API is running. Build the frontend" | Run `npm install` and `npm run build` in `frontend` |
| "Cannot reach the AdShield server" | Start the backend on port 8000 |
| Port 8000 already in use | Stop the other program, or use `--port 8010` with the built app and open that port |
| First image audit is slow | The OCR models load once, then stay in memory |

## Limitations

- It judges how an ad is worded. It cannot check real prices, stock levels, certificates or product performance.
- **Link authenticity is evidence-based, not guaranteed.** The app flags URL red flags, can resolve redirects/final URL, can use reputation lookup (e.g. Google Safe Browsing when configured), and can optionally inspect destination content cues in safe mode (no JS). It still **cannot prove a site is authentic/owned by a brand**. "No known threat" is not proof of safety.
- Rules cover English and a few Hinglish phrases. Ads mostly in other scripts are refused unless AI is on.
- OCR can misread decorative fonts. Use "Edit text and audit again" to correct it.
- Purely visual tricks, such as a countdown graphic, need the AI vision option.
- With AI on, the ad text (and the image, if vision is ticked) is sent to Google.
- There is no login or rate limit, and anyone who can reach the server can see and delete history. Keep it on your own
  computer, or add both before putting it online.
- Results are a shopping aid, not legal advice.

## Future enhancements

- Browser extension that audits the page you are on
- Hindi and other Indian language rules
- Price history tracking to test "was" prices
- Audit from a product URL
- Shareable PDF report
- A trained classifier alongside the rules, evaluated on labelled ads
- Accounts, rate limiting and a hosted deployment
