def calculate_statistics(df):

    stats = {}

    columns = [
        "wave_height",
        "wave_period",
        "sea_surface_temperature"
    ]

    for column in columns:

        values = df[column].dropna()

        if values.empty:
            stats[column] = {
                "status": "Data unavailable"
            }
            continue

        stats[column] = {
            "minimum": float(values.min()),
            "maximum": float(values.max()),
            "average": round(float(values.mean()), 2),
            "minimum_time": df.loc[
                values.idxmin(), "time"
            ],
            "maximum_time": df.loc[
                values.idxmax(), "time"
            ]
        }

    return stats