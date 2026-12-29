"""OceanAssist 2.0. Run locally in VS Code. No key is required for offline replay."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import time

from forecast_stats import resolve, validate

DISCLAIMER = "Not a safety service. Follow official IMD and fisheries department warnings."
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
OUTPUT = Path(__file__).resolve().parent/"runs"
_client = None


def generate(prompt):
    global _client
    if _client is None:
        from dotenv import load_dotenv
        from google import genai
        load_dotenv()
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("No Gemini key")
        _client = genai.Client(api_key=key, http_options={
            "timeout": 30000, "retry_options": {"attempts": 1}})
    return _client.models.generate_content(model=MODEL, contents=prompt).text


def transient(exc):
    return (getattr(exc,"code",None) in (500,502,503,504)
            or isinstance(exc,TimeoutError)
            or type(exc).__name__ in ("ReadTimeout","ConnectTimeout","TimeoutException"))


def render(reply, generator=None, pause=time.sleep):
    """Only forecast facts can use Gemini. Refusals never depend on a model."""
    attempts = []
    mode = "local" if reply.factual else "guard"
    en,ta = reply.en,reply.ta
    if generator is not None and reply.factual:
        mode = "local-fallback"
        prompt = (
            "Explain the following precomputed marine forecast in simple English and Tamil. "
            "Return just a JSON object with keys en and ta (strings). "
            "Keep every number in the same order and precision, signs, units m, s or °C, "
            "and IST. Preserve the forecast qualifier, threshold, dates and times. "
            "No new facts, advice or disclaimers.\n" +
            json.dumps({"en":en, "ta":ta},ensure_ascii=False))
        for attempt in range(2):
            try:
                raw = generator(prompt)
                data = json.loads(re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", (raw or "").strip()))
                a,b = data["en"],data["ta"]
                if not (valid(a,en,False) and valid(b,ta,True)):
                    raise ValueError("Unverified translation")
                en,ta,mode = a,b,"gemini"
                attempts.append("generated")
                break
            except Exception as err:
                attempts.append(f"{type(err).__name__} {getattr(err,'code','')}".strip())
                if attempt == 0 and transient(err):
                    pause(1)
                    continue
                break
    return {"kind":reply.kind,"mode":mode,"attempts":attempts,
            "answer":f"English — {en}\n\nதமிழ் — {ta}\n\n{DISCLAIMER}"}


def valid(text, original, tamil):
    # This checks quantities, not semantic equivalence. Review generated text manually.
    tokens = r"[+-]?\d+(?:\.\d+)?|°C|\b(?:m|s|IST)\b|[<>]"
    if not isinstance(text,str) or len(text)>1000 or re.findall(tokens,text)!=re.findall(tokens,original):
        return False
    if re.search(r"saf(e|ety)|sail|depart|cyclone|warning|புறப்பட|பாதுகாப்ப|புயல்",text,re.I):
        return False
    return ("முன்னறிவிப்பு" in text if tamil else "forecast" in text.lower())


def log_json(path, record):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("a",encoding="utf-8") as handle:
        handle.write(json.dumps(record,ensure_ascii=False)+"\n")


def ask_agent(question, location, latitude, longitude):
    now = datetime.now(timezone.utc)
    test_id = now.strftime("%Y%m%d_%H%M%S_%f")
    record = dict(test_id=test_id,version="2.0",timestamp=now.isoformat(),question=question,
                  location=location,lat=latitude,lon=longitude,tool="Open-Meteo Marine API",model=MODEL)
    try:
        if not location.strip() or not (-90<=latitude<=90 and -180<=longitude<=180):
            raise ValueError("Invalid location")
        from marine_api import fetch_marine_data
        df = fetch_marine_data(latitude,longitude)
        validate(df)
        OUTPUT.mkdir(exist_ok=True)
        path = OUTPUT/f"forecast_{test_id}.csv"
        df.to_csv(path,index=False)
        record["forecast"]=path.name
        result = render(resolve(question,location,df,now),generate)
        record.update(result)
    except Exception as error:
        record.update(mode="failed",error=type(error).__name__,
                      answer="Forecast unavailable. Check your inputs and connection.\n"
                             "முன்னறிவிப்பு கிடைக்கவில்லை. உள்ளீடுகளையும் இணைப்பையும் சரிபார்க்கவும்.\n\n"+DISCLAIMER)
    log_json(OUTPUT/"live.jsonl",record)
    return record["answer"]


if __name__ == "__main__":
    print("OceanAssist • Enter an offshore point. Check that the name and coordinates match.")
    place = input("Location: ")
    try:
        lat = float(input("Latitude: "))
        lon = float(input("Longitude: "))
        answer = ask_agent(input("Question in English: "),place,lat,lon)
    except ValueError:
        print("Enter numeric coordinates.",DISCLAIMER,sep="\n")
    else:
        print(answer)
