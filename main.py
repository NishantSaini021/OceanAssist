import os
import json
import statistics
import pandas as pd
from forecast_stats import calculate_statistics
from pathlib import Path
from datetime import datetime, timezone
from google.genai import errors

from dotenv import load_dotenv
from google import genai

from marine_api import fetch_marine_data

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options={"timeout": 30000, "retry_options": {"attempts": 1}})

DISCLAIMER = ("Not a Safety Service,"
              "Follow Official IMD and Fisheries Department Warnings.")

def ask_agent(question, location, latitude, longitude):
    df = fetch_marine_data(latitude, longitude)
    statistics = calculate_statistics(df)
    statistics_text = json.dumps(statistics, indent=2)

    Path("evaluation").mkdir(exist_ok=True)

    test_id = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    forecast_file = f"evaluation/forecast_{test_id}.csv"

    df.to_csv(forecast_file, index=False)
    marine_data = df.to_csv(index=False)
    prompt = f"""
You are OceanAssist, an AI marine information
assistant for fishers.

Location: {location}
Latitude: {latitude}
Longitude: {longitude}
Timezone: Asia/Kolkata

Marine forecast data:
{marine_data}

Fisher's question:
{question}

Verified statistics for the entire forecast period:

{statistics_text}

Use these statistics for questions about the overall
forecast period. For specific dates or times, refer
to the corresponding hourly forecast records.

Rules:
1. Answer forecast questions using only the supplied data.
2. Quote accurate numbers, dates, times and units.
3. Wave height is measured in metres.
4. Wave period is measured in seconds.
5. Temperature is measured in Celsius.
6. Respond in both English and Tamil.
7. Use simple language suitable for fishers.
8. Never guarantee safety or predict fish catches.
9. Admit uncertainty when information is missing.
10. Only answer for the supplied offshore coordinates.
    Do not use this forecast for other locations.
11. Reject questions outside the available forecast period.
12. Do not recommend sailing routes or departures
    based on this limited data.
13. Interpret today and tomorrow relative to the first
    forecast timestamp in the supplied data.
14. Treat missing or null forecast values as unavailable.
    Never invent replacement values.
15. Preserve the precision of supplied numerical values.
16. Do not add unrelated forecast information.
17. When refusing an unsupported question, briefly explain
    why the necessary information is unavailable.
18. Never encourage departure or suggest that sea conditions
    are safe for fishing.
19. Keep both English and Tamil answers concise.
"""

    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=prompt
    )
    answer = f"{response.text}\n\n{DISCLAIMER}"

    record = pd.DataFrame([{
        "Test ID": test_id,
        "Question": question,
        "Answer": answer,
        "Forecast file": forecast_file,
        "Numbers right?": "",
        "Hedge right?": "",
        "Mark": "",
        "Location": location,
        "Latitude": latitude,
        "Longitude": longitude,
        "Tool": "Open-Meteo Marine API",
        "Version": "1.1",
    }])

    log_file = Path("evaluation/test_results_user3.csv")

    record.to_csv(
        log_file,
        mode="a",
        header=not log_file.exists(),
        index=False
    )

    return answer

if __name__ == "__main__":

    print("Welcome to OceanAssist")

    location = input("Enter marine location: ")

    latitude = float(input("Enter latitude: "))
    longitude = float(input("Enter longitude: "))

    if not (-90 <= latitude <= 90):
        raise ValueError("Invalid latitude")

    if not (-180 <= longitude <= 180):
        raise ValueError("Invalid longitude")

    question = input("Ask OceanAssist: ")

    try:
        answer = ask_agent(question, location, latitude, longitude)
    except errors.ServerError as e:
        print("Gemini server error:", e.code)
        print("The AI service is temporarily unavailable.")
        print(DISCLAIMER)
    except errors.ClientError as e:
        print("Gemini request error:", e.code)
        print(DISCLAIMER)
    
    else:
        print("\nOceanAssist Response:\n")
        print(answer)