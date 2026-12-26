import pandas as pd
import requests


def fetch_marine_data(latitude, longitude):

    url = "https://marine-api.open-meteo.com/v1/marine"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "wave_height,wave_period,sea_surface_temperature",
        "forecast_hours": 48,
        "timezone": "Asia/Kolkata"
    }

    response = requests.get(url, params=params, timeout=30)

    response.raise_for_status()

    data = response.json()

    df = pd.DataFrame(data["hourly"])

    return df


if __name__ == "__main__":

    df = fetch_marine_data(13.08, 80.45)

    print(df)

    df.to_csv("marine_forecast.csv", index=False)

    print("Forecast saved successfully.")