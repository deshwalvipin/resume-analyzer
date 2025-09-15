from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl
import re
import httpx
from bs4 import BeautifulSoup
from readability import Document


app = FastAPI(title="TruthLens API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class VerifyRequest(BaseModel):
    text: str | None = None
    url: HttpUrl | None = None


class VerifyResponse(BaseModel):
    verdict: str
    score: float
    checks: list[str]
    extracted_title: str | None = None
    extracted_text_preview: str | None = None


SENSATIONAL_WORDS = {
    "shocking", "unbelievable", "you won't believe", "breaking", "exposed",
    "miracle", "cure", "secret", "guaranteed", "instantly", "banned",
}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


async def fetch_url_content(url: str) -> tuple[str | None, str | None]:
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "TruthLens/0.1"})
            resp.raise_for_status()
            html = resp.text
            doc = Document(html)
            title = doc.short_title()
            content_html = doc.summary(html_partial=True)
            soup = BeautifulSoup(content_html, "lxml")
            text = soup.get_text(" ")
            return title, text
    except Exception:
        return None, None


def run_heuristics(text: str) -> tuple[float, list[str]]:
    checks: list[str] = []
    score_components: list[float] = []

    normalized = normalize_text(text)

    # Check 1: excessive sensational words
    sensational_hits = [w for w in SENSATIONAL_WORDS if w in normalized]
    if sensational_hits:
        checks.append(f"Sensational language detected: {', '.join(sensational_hits)}")
        score_components.append(0.25)

    # Check 2: ALL CAPS ratio
    words = re.findall(r"[A-Za-z]{3,}", text)
    if words:
        caps_words = [w for w in words if w.isupper()]
        ratio = len(caps_words) / max(1, len(words))
        if ratio > 0.2:
            checks.append(f"High ALL-CAPS usage ratio: {ratio:.2f}")
            score_components.append(0.2)

    # Check 3: too many exclamation/question marks
    punct_count = len(re.findall(r"[!?]{2,}", text))
    if punct_count > 0:
        checks.append("Multiple repeated ! or ? found")
        score_components.append(0.15)

    # Check 4: lack of sources (no http links in text)
    if not re.search(r"https?://", text):
        checks.append("No sources or citations (URLs) detected in text")
        score_components.append(0.2)

    # Check 5: numeric claims without units
    if re.search(r"\b\d{2,}\b", text) and not re.search(r"%|\b(?:kg|km|m|usd|eur|years?)\b", normalize_text(text)):
        checks.append("Large numeric claims without units/context")
        score_components.append(0.2)

    score = min(1.0, sum(score_components))
    verdict = "likely_fake" if score >= 0.6 else ("uncertain" if score >= 0.3 else "likely_real")
    return score, [*checks] if checks else ["No obvious red flags detected"]


@app.post("/api/verify", response_model=VerifyResponse)
async def verify(payload: VerifyRequest):
    if not payload.text and not payload.url:
        raise HTTPException(status_code=400, detail="Provide text or url")

    extracted_title = None
    extracted_text = None
    input_text = payload.text or ""

    if payload.url and not payload.text:
        extracted_title, extracted_text = await fetch_url_content(str(payload.url))
        if extracted_text:
            input_text = extracted_text

    if not input_text:
        raise HTTPException(status_code=422, detail="Unable to extract text from URL and no text provided")

    score, checks = run_heuristics(input_text)
    preview = (input_text[:320] + "...") if len(input_text) > 320 else input_text

    verdict = "Likely Fake" if score >= 0.6 else ("Uncertain" if score >= 0.3 else "Likely Real")

    return VerifyResponse(
        verdict=verdict,
        score=score,
        checks=checks,
        extracted_title=extracted_title,
        extracted_text_preview=preview,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}

