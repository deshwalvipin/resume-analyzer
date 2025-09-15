# TruthLens MVP

Minimal demo to check news claims for red flags using simple heuristics.

## Run locally

Requirements: Python 3.11+

1. Install dependencies:

```
pip install -r requirements.txt
```

2. Start the API server:

```
uvicorn app.backend.main:app --host 0.0.0.0 --port 8000 --reload
```

3. Open the frontend:

- Open `app/frontend/index.html` in your browser, or
- Serve it with a simple server:

```
python -m http.server 5173 --directory app/frontend
```

Then visit `http://127.0.0.1:5173`.

## API

- POST `/api/verify`

Request JSON:

```
{ "text": "string?", "url": "string?" }
```

Response JSON:

```
{
  "verdict": "Likely Real | Uncertain | Likely Fake",
  "score": 0.0-1.0,
  "checks": ["..."],
  "extracted_title": "string?",
  "extracted_text_preview": "string?"
}
```

Notes:
- If both `text` and `url` are provided, `text` is preferred.
- If only `url` is provided, the server fetches and extracts the readable text.

## Disclaimer
This MVP uses heuristics only and is not a substitute for professional fact-checking. Use responsibly.