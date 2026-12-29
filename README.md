# OceanAssist

A fisher asks how many hours the forecast shows waves above one metre. OceanAssist checks the hourly records, counts the qualifying hours and gives the answer in English and Tamil.

[Open in Google Colab](https://colab.research.google.com/drive/1KYIFNrDP12ZygegwuhO-GULQ5Citi-qt?usp=sharing) · [View the notebook](Notebooks/OceanAssist_Revision.ipynb) · [Read the evaluation report](OceanAssist_Revision_Pack/OceanAssist_Revised_Submission.pdf)
[Revision pack](OceanAssist_Revision_Pack/START_HERE.txt)

> Not a safety service. Follow official IMD and fisheries department warnings.

## Try the Puducherry example

Open the notebook and run the cells in order. The default run uses saved forecasts and needs no API key. Section 3 shows the six hours when the wave height was strictly above 1 metre. Section 4 compares the original answer of ten hours against the revised calculation.

| Forecast time in IST | Wave height | Hours counted |
| --- | ---: | ---: |
| 28 Dec 2026, 20:00 through 23:00 | 1.02 m | 4 |
| 29 Dec 2026, 00:00 | 1.02 m | 1 |
| 29 Dec 2026, 17:00 | 1.02 m | 1 |

Exactly 1.00 m does not qualify. The example uses archived forecasts for 11.94° N, 80.00° E.

## How the application works

The [Stage 3 application](OceanAssist_Stage3/main.py) is the current version. The top-level Python files preserve the earlier implementation for comparison.

1. [Fetch the forecast](OceanAssist_Stage3/marine_api.py). Open-Meteo Marine supplies 48 hourly wave heights, wave periods and sea surface temperatures.
2. [Select and calculate](OceanAssist_Stage3/forecast_stats.py). Python uses the question time in IST to resolve relative dates, filter the relevant hours and calculate values. The original prompt omitted the request time.
3. **Respond in two languages.** Python prepares an answer. Gemini can rephrase factual answers. If a call fails or its wording fails validation, the local template is used. Local rules handle unsupported requests, including requests for a safety guarantee.

## Run locally

These commands use Windows PowerShell and Python 3.12. Run them in a fresh clone. If the project already has a virtual environment, skip its creation.

```powershell
git clone https://github.com/NishantSaini021/OceanAssist.git
Set-Location OceanAssist
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pandas requests python-dotenv google-genai
Set-Location OceanAssist_Stage3
..\.venv\Scripts\python.exe -m unittest -v
..\.venv\Scripts\python.exe evaluate.py
```

The offline tests check the 25 archived cases, missing data, retries and local refusals. The replay writes a timestamped JSONL file in the local runs folder. Each record includes the question, answer, source snapshot and response mode.

For a live forecast, run this command from the Stage 3 folder.

```powershell
..\.venv\Scripts\python.exe main.py
```

Use Chennai, latitude 13.08 and longitude 80.45, then try “What is the average wave height for the next 6 hours?” Enter a verified offshore point. The program does not check every place name against coordinates.

For Gemini rephrasing, store a private GEMINI_API_KEY in a local .env file at the repository root. Keep the file out of Git. In Colab, use a private secret with the same name. Section 7 of the notebook controls live requests and optional model use. Model calls can consume quota.

## What the evaluation shows

| Check | Outcome | Scope |
| --- | ---: | --- |
| Original content | 18/25 | 19/25 if the first 12 rows are accepted for the disputed time window |
| Revised content | 25/25 | Same development questions, drawn from five distinct forecast tables |
| Exploratory offline run | 9/12 | New questions on three other archived tables, written after inspecting the code |

**Stage 2 complete.** Three consenting participants (P01–P03) each asked five questions prepared by ChatGPT. The sessions used a fixed script. The records contain no participant names. The original answers passed 9 of 15 content checks. The revised program passed all 15 in an automated replay of the same questions and forecasts. Together with ten self-tests, these questions guided the revisions.

In the saved replay, 14 Gemini responses matched the local wording, two cases used fallback answers and nine used local refusals. The test measures agreement with forecast inputs. It cannot establish accuracy at sea.

The exploratory check exposed a wrong time for the first wave above a threshold and two unnecessary requests for clarification. Inclusive thresholds and 24-hour time expressions need further work. The parser accepts a limited set of English question patterns. Independent Tamil-language review and field testing remain outstanding.

## Credits

Nishant Saini · Government Engineering College Ajmer · OfEd Campus Program

Forecast data from [Open-Meteo Marine](https://open-meteo.com/en/docs/marine-weather-api). The project follows the OfEd brief based on SIH problem 26176, ORCA. ChatGPT assisted with implementation, testing, evaluation and documentation. Claude reviewed the first report draft. The report records the subsequent reader feedback.
