NUMERIC_INPUTS = {
    "latitude": "Start_Lat",
    "longitude": "Start_Lng",
    "temperature_f": "Temperature(F)",
    "wind_chill_f": "Wind_Chill(F)",
    "humidity_percent": "Humidity(%)",
    "pressure_in": "Pressure(in)",
    "visibility_mi": "Visibility(mi)",
    "wind_speed_mph": "Wind_Speed(mph)",
    "precipitation_in": "Precipitation(in)",
}
CATEGORY_INPUTS = {
    "state": "State",
    "timezone": "Timezone",
    "wind_direction": "Wind_Dir_Bucket",
    "weather": "Weather_Bucket",
    "sunrise_sunset": "Sunrise_Sunset",
    "civil_twilight": "Civil_Twilight",
}
ROAD_FEATURES = (
    "Amenity",
    "Bump",
    "Crossing",
    "Give_Way",
    "Junction",
    "No_Exit",
    "Railway",
    "Roundabout",
    "Station",
    "Stop",
    "Traffic_Calming",
    "Traffic_Signal",
)
TIME_GROUPS = {
    "hour": ("hour(Start_Time)", ("Hour_Sin", "Hour_Cos", "Time_Of_Day")),
    "weekday": ("isodow(Start_Time)", ("DayOfWeek_Sin", "DayOfWeek_Cos", "IsWeekend")),
    "month": ("month(Start_Time)", ("Month_Sin", "Month_Cos")),
}
EXPECTED_TIME_KEYS = {"hour": range(24), "weekday": range(1, 8), "month": range(1, 13)}


def supported_features() -> set:
    time_features = {name for _, names in TIME_GROUPS.values() for name in names}
    return time_features | set(NUMERIC_INPUTS.values()) | set(CATEGORY_INPUTS.values()) | set(ROAD_FEATURES)
