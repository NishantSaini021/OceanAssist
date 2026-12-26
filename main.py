import os
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv
from google import genai

from marine_api import fetch_marine_data

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

DISCLAIMER = ("Not a Safety Service,"
              "Follow Official IMD and Fisheries Department Warnings.")

def ask_agent(question,location,latitude,longitude):
    df = fetch_marine_data(latitude, longitude)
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
"""

    response = client.models.generate_content(
        model="gemini-3.8-flash",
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

    log_file = Path("evaluation/test_results_v2.csv")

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

    answer = ask_agent(
        question,
        location,
        latitude,
        longitude
    )

    print("\nOceanAssist Response:\n")

    print(answer)