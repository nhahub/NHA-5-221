import numpy as np
import pandas as pd

from us_accidents.data.schema import EXPECTED_RAW_COLUMNS

ROW_COUNT = 6000
WEATHER_CONDITIONS = ("Clear", "Fair", "Mostly Cloudy", "Light Rain", "Heavy Snow", "Fog", "Thunderstorm", "Unknown")
CITIES = (("CA", "Los Angeles", "Los Angeles"), ("CA", "San Diego", "San Diego"), ("TX", "Houston", "Harris"), ("FL", "Miami", "Miami-Dade"), ("NY", "New York", "New York"))
BOOLEAN_NAMES = ("Amenity", "Bump", "Crossing", "Give_Way", "Junction", "No_Exit", "Railway", "Roundabout", "Station", "Stop", "Traffic_Calming", "Traffic_Signal", "Turning_Loop")
WIND_DIRECTIONS = ("N", "S", "E", "W", "Calm", "VAR", "NE", "SW")


def build_eda_frame(count: int = ROW_COUNT, seed: int = 11) -> pd.DataFrame:
    generator = np.random.default_rng(seed)
    start = (
        pd.Timestamp("2016-03-01")
        + pd.to_timedelta(generator.integers(0, 365 * 6, count), unit="D")
        + pd.to_timedelta(generator.integers(0, 24 * 60, count), unit="m")
    )
    source_choice = generator.choice(["Source1", "Source2", "Source3"], size=count, p=[0.55, 0.35, 0.10])
    source_choice = np.where((source_choice == "Source2") & (start.year > 2019), "Source1", source_choice)
    severity = np.zeros(count, dtype=int)
    for index, source in enumerate(source_choice):
        probabilities = [0.02, 0.60, 0.30, 0.08] if source == "Source2" else [0.01, 0.82, 0.15, 0.02]
        severity[index] = generator.choice([1, 2, 3, 4], p=probabilities)
    duration_minutes = generator.integers(5, 300, count)
    end = start + pd.to_timedelta(duration_minutes, unit="m")
    city_index = generator.integers(0, len(CITIES), count)
    frame = pd.DataFrame({name: [""] * count for name in EXPECTED_RAW_COLUMNS})
    frame["ID"] = [f"A-{index}" for index in range(count)]
    frame["Source"] = source_choice
    frame["Severity"] = severity
    frame["Start_Time"] = start.strftime("%Y-%m-%d %H:%M:%S")
    frame["End_Time"] = end.strftime("%Y-%m-%d %H:%M:%S")
    frame["Start_Lat"] = generator.uniform(26.0, 44.0, count).round(5)
    frame["Start_Lng"] = generator.uniform(-120.0, -74.0, count).round(5)
    has_end = source_choice != "Source2"
    frame["End_Lat"] = np.where(has_end, generator.uniform(26.0, 44.0, count).round(5).astype(str), "")
    frame["End_Lng"] = np.where(has_end, generator.uniform(-120.0, -74.0, count).round(5).astype(str), "")
    frame["Distance(mi)"] = np.where(source_choice == "Source2", 0.0, generator.gamma(1.5, 1.0, count).round(3))
    frame["Description"] = "Accident on road"
    frame["Street"] = [f"Street {value}" for value in generator.integers(0, 40, count)]
    frame["City"] = [CITIES[value][1] for value in city_index]
    frame["County"] = [CITIES[value][2] for value in city_index]
    frame["State"] = [CITIES[value][0] for value in city_index]
    frame["Zipcode"] = "90001"
    frame["Country"] = "US"
    frame["Timezone"] = "US/Pacific"
    frame["Airport_Code"] = "KLAX"
    frame["Weather_Timestamp"] = start.strftime("%Y-%m-%d %H:%M:%S")
    frame["Temperature(F)"] = generator.normal(60, 18, count).round(1).astype(str)
    frame["Wind_Chill(F)"] = generator.normal(58, 18, count).round(1)
    frame["Humidity(%)"] = generator.uniform(20, 100, count).round(0)
    frame["Pressure(in)"] = generator.normal(29.9, 0.3, count).round(2)
    frame["Visibility(mi)"] = generator.choice([1.0, 3.0, 7.0, 10.0], size=count, p=[0.05, 0.1, 0.15, 0.7])
    frame["Wind_Direction"] = generator.choice(WIND_DIRECTIONS, size=count)
    frame["Wind_Speed(mph)"] = generator.gamma(2.0, 4.0, count).round(1)
    frame["Precipitation(in)"] = np.where(generator.random(count) < 0.3, "", generator.choice(["0.0", "0.02", "0.2"], size=count))
    frame["Weather_Condition"] = generator.choice(WEATHER_CONDITIONS, size=count)
    for name in BOOLEAN_NAMES:
        frame[name] = generator.choice(["True", "False"], size=count, p=[0.2, 0.8])
    frame["Sunrise_Sunset"] = generator.choice(["Day", "Night"], size=count)
    frame["Civil_Twilight"] = frame["Sunrise_Sunset"]
    frame["Nautical_Twilight"] = frame["Sunrise_Sunset"]
    frame["Astronomical_Twilight"] = frame["Sunrise_Sunset"]
    frame.loc[generator.random(count) < 0.03, "Temperature(F)"] = ""
    return frame
