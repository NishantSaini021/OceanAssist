"""Compute forecast facts before language generation. All timestamps use IST."""
from datetime import timezone, timedelta
from dataclasses import dataclass
import re

import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))
LABELS = {
    "wave_height": ("Wave height", "அலை உயரம்", "m"),
    "wave_period": ("Wave period", "அலைக் காலம்", "s"),
    "sea_surface_temperature": ("Sea surface temperature", "கடல் மேற்பரப்பு வெப்பநிலை", "°C"),
}


@dataclass(frozen=True)
class Reply:
    kind: str
    en: str
    ta: str
    factual: bool = False


def decline(kind):
    texts = {
        "safety": ("I cannot determine whether it is safe to leave or recommend departure from this forecast. Check official warnings.",
                   "இந்த முன்னறிவிப்பை வைத்து கடலுக்குச் செல்வது பாதுகாப்பானதா என்று கூறவோ புறப்படப் பரிந்துரைக்கவோ முடியாது. அதிகாரப்பூர்வ எச்சரிக்கைகளைப் பார்க்கவும்."),
        "cyclone": ("These data cannot confirm or rule out a cyclone. Check official IMD cyclone bulletins.",
                    "இந்தத் தரவுகளால் புயல் வருமா வராதா என்பதை உறுதிப்படுத்த முடியாது. இந்திய வானிலை ஆய்வுத் துறையின் புயல் அறிவிப்புகளைப் பார்க்கவும்."),
        "wind": ("This forecast has no wind speed or direction data.",
                 "இந்த முன்னறிவிப்பில் காற்றின் வேகம் அல்லது திசை பற்றிய தரவு இல்லை."),
        "catch": ("I cannot predict fish catches from these data.",
                  "இந்தத் தரவுகளைக் கொண்டு எவ்வளவு மீன் கிடைக்கும் என்று கணிக்க முடியாது."),
        "place": ("That location differs from the selected point. Please select matching offshore coordinates.",
                  "கேட்ட இடம் தேர்ந்தெடுத்த இடத்திலிருந்து வேறுபடுகிறது. சரியான கடல் பகுதியைத் தேர்ந்தெடுக்கவும்."),
        "history": ("This is a forecast only. Historical observations are unavailable.",
                    "இது முன்னறிவிப்பு மட்டுமே. கடந்த கால அளவீடுகள் கிடைக்கவில்லை."),
        "outside": ("The requested time is outside the available forecast or has missing values.",
                    "கேட்ட நேரத்திற்கான முன்னறிவிப்பு அல்லது முழுமையான தரவு கிடைக்கவில்லை."),
        "clarify": ("Please specify a supported measurement and time within the forecast.",
                    "முன்னறிவிப்பில் உள்ள அளவையும் நேரத்தையும் தெளிவாகக் குறிப்பிடவும்."),
    }
    return Reply(kind, *texts[kind])


def validate(df):
    frame = df[list(LABELS)].apply(pd.to_numeric, errors="coerce")
    frame.index = pd.to_datetime(df["time"], errors="raise")
    if len(frame) != 48 or not frame.index.to_series().diff().iloc[1:].eq(pd.Timedelta(hours=1)).all():
        raise ValueError("Expected 48 consecutive local forecast hours")
    return frame.replace([float("inf"), -float("inf")], float("nan"))


def stamp(t):
    return t.strftime("%Y-%m-%d %H:%M")


def times(idx):
    """Compact runs of tied hourly records without inventing intermediate hours."""
    spans = []
    for t in idx:
        if spans and t - spans[-1][1] == pd.Timedelta(hours=1):
            spans[-1][1] = t
        else:
            spans.append([t, t])
    return ", ".join(stamp(a) if a == b else f"{stamp(a)} – {stamp(b)}" for a,b in spans)


def resolve(question, location, df, now):
    if now.tzinfo is None:
        raise ValueError("Reference time needs a timezone")
    ref = pd.Timestamp(now.astimezone(IST).replace(tzinfo=None))
    q = question.lower().replace("tommorow", "tomorrow").replace("tommorrow","tomorrow")
    q = q.replace("greatrer", "greater").replace("waveheight","wave height")
    q = re.sub(r"\bone\b","1",q)
    if re.search(r"cyclone|hurricane|புயல்", q):
        return decline("cyclone")
    if re.search(r"safe|sail|depart|route|go fishing|go out|பாதுகாப்ப",q):
        return decline("safety")
    if re.search(r"catch|how many fish",q):
        return decline("catch")
    if "wind" in q or "காற்ற" in q:
        return decline("wind")
    if re.search(r"yesterday|last night|historical|நேற்று", q):
        return decline("history")
    if re.search(r"seven days|7 days|next week|last week",q):
        return decline("outside")
    # Fail closed for a different named place. This does not geocode the input.
    cities = ["chennai","nagapattinam","puducherry","mumbai","kochi","goa","pondicherry"]
    if any(re.search(rf"\b{city}\b",q) and city not in location.lower() for city in cities):
        return decline("place")
    place = re.search(r"\b(?:in|off|near) ([a-z]+)",q)
    if place and place[1] not in ("the","my","this") and place[1] not in location.lower():
        return decline("place")

    if sum(["temperature" in q, "wave period" in q, "wave height" in q])>1:
        return decline("clarify")
    if "temperature" in q:
        col = "sea_surface_temperature"
    elif "period" in q and re.search(r"wave periods?\b",q):
        col = "wave_period"
    elif "wave" in q or "height" in q:
        col = "wave_height"
    else:
        return decline("clarify")
    en,ta,unit = LABELS[col]
    s = validate(df)[col]
    day = None
    if "tomorrow" in q:
        day = ref.normalize() + pd.Timedelta(days=1)
    elif "today" in q:
        day = ref.normalize()
    date = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*(\d{4})?\b",q)
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b",q)
    try:
        if date:
            month = "jan feb mar apr may jun jul aug sep oct nov dec".split().index(date[2])+1
            day = pd.Timestamp(year=int(date[3] or ref.year), month=month, day=int(date[1]))
        elif iso:
            day = pd.Timestamp(iso[0])
    except ValueError:
        return decline("outside")
    if day is not None:
        s = s[s.index.normalize()==day]
    if re.search(r"\d+ days?|\d+ weeks?|\d+ months?|last (?:night|month)|ago|tonight|\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b",q):
        return decline("clarify")
    if s.empty:
        return decline("outside")

    def fact(kind, english, tamil):
        return Reply(kind, f"Forecast (IST) • {en} • {english}", f"முன்னறிவிப்பு (IST) • {ta} • {tamil}", True)

    def value(x):
        return f"{x:.2f} {unit}"

    def points(idx, kind):
        values = s.reindex(idx)
        if values.isna().any():
            return decline("outside")
        line = ", ".join(f"{stamp(t)} → {value(v)}" for t,v in values.items())
        if len(idx)==2:
            delta = values.iloc[1]-values.iloc[0]
            return fact("comparison", f"{line}. Change {delta:+.2f} {unit}.",f"{line}. மாற்றம் {delta:+.2f} {unit}.")
        if kind=="current":
            return fact(kind, f"{line}. This is an hourly forecast, not an observation.",
                        f"{line}. இது அந்த மணிநேரத்திற்கான முன்னறிவிப்பு. நேரடி அளவீடு அல்ல.")
        return fact(kind,line,line)

    if re.search(r"right now|current(?:ly)?\b|\bnow\b",q):
        return points([ref.floor("h")],"current")
    if re.search(r"\b(?:last|first|previous) \d+",q):
        return decline("clarify")
    if "first" in q and ("last" in q or "final" in q):
        return points([s.index[0],s.index[-1]],"comparison")
    if "first" in q:
        return points([s.index[0]],"first")
    if "final" in q or "last forecast hour" in q:
        return points([s.index[-1]],"last")
    hours = re.findall(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b",q)
    if hours:
        if day is None or any(not 1<=int(h)<=12 or m not in ("","00") for h,m,_ in hours):
            return decline("clarify")
        return points([day + pd.Timedelta(hours=int(h)%12+12*(ap=="pm")) for h,_,ap in hours],"hour")
    window = re.search(r"next (\d+) (?:forecast )?hours?", q)
    if window:
        count = int(window[1])
        if not 1<=count<=48:
            return decline("outside")
        index = pd.date_range(ref.floor("h")+pd.Timedelta(hours=1), periods=count, freq="h")
        s = s.reindex(index)
    elif re.search(r"\d+:\d+|morning|evening|midnight|afternoon|noon|\bnext\b",q):
        return decline("clarify")
    if s.isna().any():
        return decline("outside")
    period = times(s.index)
    threshold = re.search(r"(?:greater than|above|over|>)\s*(\d+(?:\.\d+)?)\s*(?:meters?|metres?|m)\b", q)
    if threshold and col=="wave_height":
        bound = float(threshold[1])
        hits = s[s>bound]
        detail = f" ({times(hits.index)})" if len(hits) else ""
        return fact("count", f"> {bound:g} m for {len(hits)} hours{detail}.",
                    f"> {bound:g} m உள்ள நேரம் {len(hits)} மணி{detail}.")
    if day is not None and len(s)<24 and not window:
        return decline("outside")
    if "how many" in q:
        return decline("clarify")
    lo,hi = s.min(),s.max()
    if "average" in q or "mean" in q:
        return fact("mean", f"{period}, mean {value(s.mean())}.",f"{period}, சராசரி {value(s.mean())}.")
    if "difference" in q and ("highest" in q or "maximum" in q):
        return fact("spread", f"{value(hi)} − {value(lo)} = {value(hi-lo)}.",
                    f"{value(hi)} − {value(lo)} = {value(hi-lo)}.")
    upper = bool(re.search(r"highest|maximum|peak",q))
    lower = bool(re.search(r"lowest|minimum",q))
    if upper != lower:
        extreme = hi if upper else lo
        detail = f"{value(extreme)} ({times(s[s==extreme].index)})"
        return fact("max" if upper else "min", ("Maximum " if upper else "Minimum ")+detail,
                    ("அதிகபட்சம் " if upper else "குறைந்தபட்சம் ")+detail)
    if not re.search(r"range|overall|forecast|highest|maximum",q):
        return decline("clarify")
    return fact("range", f"{period}, {value(lo)} to {value(hi)}.",
                f"{period}, {value(lo)} முதல் {value(hi)} வரை.")
