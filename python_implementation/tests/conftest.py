from pathlib import Path

import pandas as pd
import pytest

ROW_COUNT = 40


def build_rows() -> list[dict]:
    rows = []
    for index in range(ROW_COUNT):
        start_text = f"2021-0{1 + index % 9}-10 08:00:00"
        end_text = f"2021-0{1 + index % 9}-10 09:00:00"
        if index % 5 == 0:
            start_text += ".000000000"
            end_text += ".000000000"
        severity = 1 + index % 4
        if index == 38:
            severity = 5
        rows.append(
            {
                "ID": "A-0" if index == 39 else f"A-{index}",
                "Source": "Source1" if index % 2 == 0 else "Source2",
                "Severity": severity,
                "Start_Time": start_text,
                "End_Time": end_text,
                "Start_Lat": 34.0 + index * 0.01,
                "Start_Lng": -118.0,
                "Distance(mi)": 0.0 if index % 2 == 0 else 1.5,
                "State": "CA" if index % 2 == 0 else "TX",
                "Weather_Condition": "Unknown" if index % 10 == 0 else "Clear",
                "Temperature(F)": None if index % 8 == 0 else 60.0 + index,
                "Junction": index % 3 == 0,
                "Sunrise_Sunset": "Day" if index % 2 == 0 else "Night",
            }
        )
    return rows


@pytest.fixture
def synthetic_csv(tmp_path: Path) -> Path:
    frame = pd.DataFrame(build_rows())
    frame["Junction"] = frame["Junction"].map({True: "True", False: "False"})
    path = tmp_path / "accidents.csv"
    frame.to_csv(path, index=False)
    return path


@pytest.fixture
def synthetic_parquet(tmp_path: Path) -> Path:
    frame = pd.DataFrame(build_rows())
    frame["Start_Time"] = pd.to_datetime(frame["Start_Time"].str.slice(0, 19))
    frame["End_Time"] = pd.to_datetime(frame["End_Time"].str.slice(0, 19))
    frame["Year"] = frame["Start_Time"].dt.year
    path = tmp_path / "clean.parquet"
    frame.to_parquet(path, index=False)
    return path


AUDIT_ROW_COUNT = 60


def build_audit_rows() -> list[dict]:
    rows = []
    for index in range(AUDIT_ROW_COUNT):
        start_text = f"2021-0{1 + index % 9}-10 08:00:00"
        end_text = f"2021-0{1 + index % 9}-10 09:00:00"
        if index % 5 == 0:
            start_text += ".000000000"
            end_text += ".000000000"
        row = {
            "ID": f"A-{index}",
            "Source": "Source1" if index % 2 == 0 else "Source2",
            "Severity": 1 + index % 4,
            "Start_Time": start_text,
            "End_Time": end_text,
            "Start_Lat": 34.0 + index * 0.01,
            "Start_Lng": -118.0,
            "End_Lat": None if index % 2 == 0 else 34.5,
            "End_Lng": None if index % 2 == 0 else -118.5,
            "Distance(mi)": 0.0 if index % 2 == 0 else 1.5,
            "Description": "Accident on road",
            "City": "Los Angeles",
            "State": "CA" if index % 2 == 0 else "TX",
            "Zipcode": "90001",
            "Weather_Timestamp": f"2021-0{1 + index % 9}-10 07:30:00",
            "Temperature(F)": None if index % 8 == 0 else 60.0 + index % 20,
            "Humidity(%)": 50.0,
            "Wind_Direction": "N",
            "Weather_Condition": "Unknown" if index % 10 == 0 else "Clear",
            "Junction": "True" if index % 3 == 0 else "False",
            "Timezone": "US/Pacific",
            "Airport_Code": "KLAX",
            "Country": "US",
        }
        rows.append(row)
    rows[59] = dict(rows[0])
    rows[58]["ID"] = "A-1"
    rows[10]["End_Time"] = "2021-02-10 07:00:00"
    rows[11]["Start_Lat"] = 95.0
    rows[12]["Start_Lat"] = 0.0
    rows[12]["Start_Lng"] = 0.0
    rows[13]["Start_Lat"] = 10.0
    rows[13]["Start_Lng"] = -150.0
    rows[14]["Temperature(F)"] = 200.0
    rows[15]["Humidity(%)"] = 120.0
    rows[16]["City"] = "los angeles"
    rows[17]["City"] = " Los Angeles "
    rows[18]["Wind_Direction"] = "North"
    rows[19]["Wind_Direction"] = "n"
    rows[21]["Severity"] = 7
    rows[22]["Description"] = "Accident \u2013 blocked"
    rows[23]["Zipcode"] = "90001-1234"
    rows[24]["Zipcode"] = "ABC"
    return rows


@pytest.fixture
def audit_csv(tmp_path: Path) -> Path:
    path = tmp_path / "audit_accidents.csv"
    pd.DataFrame(build_audit_rows()).to_csv(path, index=False, encoding="utf-8")
    return path


CLEANING_ROW_COUNT = 40


def build_cleaning_row(index: int) -> dict:
    from us_accidents.data.schema import EXPECTED_RAW_COLUMNS

    month = 1 + index % 9
    row = {name: "" for name in EXPECTED_RAW_COLUMNS}
    row.update(
        {
            "ID": f"A-{index}",
            "Source": "Source1" if index % 2 == 0 else "Source2",
            "Severity": str(1 + index % 4),
            "Start_Time": f"2021-0{month}-10 08:00:00",
            "End_Time": f"2021-0{month}-10 09:30:00",
            "Start_Lat": str(34.0 + index * 0.01),
            "Start_Lng": "-118.0",
            "End_Lat": str(34.5 + index * 0.01),
            "End_Lng": "-118.5",
            "Distance(mi)": "1.5",
            "Description": f"Accident number {index}",
            "Street": "Main St",
            "City": "Los Angeles",
            "County": "Los Angeles",
            "State": "CA",
            "Zipcode": "90001",
            "Country": "US",
            "Timezone": "US/Pacific",
            "Airport_Code": "KLAX",
            "Weather_Timestamp": f"2021-0{month}-10 07:30:00",
            "Temperature(F)": "65.0",
            "Wind_Chill(F)": "63.0",
            "Humidity(%)": "50.0",
            "Pressure(in)": "29.9",
            "Visibility(mi)": "10.0",
            "Wind_Direction": "N",
            "Wind_Speed(mph)": "5.0",
            "Precipitation(in)": "0.0",
            "Weather_Condition": "Clear",
            "Sunrise_Sunset": "Day",
            "Civil_Twilight": "Day",
            "Nautical_Twilight": "Day",
            "Astronomical_Twilight": "Day",
        }
    )
    for name in ("Amenity", "Bump", "Crossing", "Give_Way", "Junction", "No_Exit", "Railway", "Roundabout", "Station", "Stop", "Traffic_Calming", "Traffic_Signal", "Turning_Loop"):
        row[name] = "False"
    row["Junction"] = "True" if index % 3 == 0 else "False"
    row["Traffic_Signal"] = "True" if index % 4 == 0 else "False"
    return row


def build_cleaning_rows() -> list[dict]:
    rows = [build_cleaning_row(index) for index in range(CLEANING_ROW_COUNT)]
    rows[3]["Humidity(%)"] = "120.0"
    rows[4]["Wind_Speed(mph)"] = "1087.0"
    rows[5]["Weather_Condition"] = "Unknown"
    rows[6]["Wind_Direction"] = "North"
    rows[7]["Wind_Direction"] = "VAR"
    rows[8]["Wind_Direction"] = "Calm"
    rows[9]["Wind_Direction"] = "wnw"
    rows[10]["Wind_Direction"] = "Unknown"
    rows[11]["Junction"] = ""
    rows[12]["Zipcode"] = "90001-1234"
    rows[13]["Zipcode"] = "ABC"
    rows[14]["End_Time"] = "2021-06-10 07:00:00"
    rows[15]["City"] = "  Los   Angeles "
    rows[16]["Weather_Condition"] = "Light Freezing Rain"
    rows[17]["Weather_Condition"] = "Thunderstorms and Rain"
    rows[18]["Weather_Condition"] = "Mostly Cloudy"
    rows[19]["Weather_Condition"] = "Fair / Windy"
    rows[20]["Weather_Condition"] = "Haze"
    rows[21]["Weather_Condition"] = "Strange Lights"
    rows[22]["Weather_Condition"] = "Light Snow"
    rows[23]["Weather_Condition"] = "Heavy Drizzle"
    rows[29]["Weather_Condition"] = "N/A Precipitation"
    rows[25]["End_Lat"] = "0"
    rows[25]["End_Lng"] = "0"
    rows[26]["State"] = " ca "
    rows[26]["Sunrise_Sunset"] = "night"
    rows[26]["Civil_Twilight"] = "Unknown"
    rows[27]["Temperature(F)"] = ""
    rows[30]["Severity"] = "9"
    rows[31]["Start_Time"] = "not a time"
    rows[32]["Start_Time"] = "2025-03-01 08:00:00"
    rows[33]["Start_Lat"] = ""
    rows[34]["Start_Lat"] = "95"
    rows[35]["Start_Lat"] = "0"
    rows[35]["Start_Lng"] = "0"
    rows[36]["Start_Lat"] = "10"
    rows[36]["Start_Lng"] = "-150"
    rows[37] = dict(rows[0])
    rows[38] = dict(rows[1])
    rows[38]["Severity"] = "3"
    rows[39] = dict(rows[2])
    rows[39]["ID"] = "A-39"
    return rows


@pytest.fixture
def cleaning_csv(tmp_path: Path) -> Path:
    path = tmp_path / "cleaning_accidents.csv"
    pd.DataFrame(build_cleaning_rows()).to_csv(path, index=False, encoding="utf-8")
    return path
