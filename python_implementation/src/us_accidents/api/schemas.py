from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, field_validator

RoadFeature = Literal[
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
]
Number = StrictFloat | StrictInt


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_time: datetime
    latitude: Number = Field(allow_inf_nan=False)
    longitude: Number = Field(allow_inf_nan=False)
    state: str = Field(max_length=2)
    timezone: str | None = Field(max_length=40)
    temperature_f: Number | None
    wind_chill_f: Number | None
    humidity_percent: Number | None
    pressure_in: Number | None
    visibility_mi: Number | None
    wind_speed_mph: Number | None
    precipitation_in: Number | None
    wind_direction: str = Field(max_length=40)
    weather: str = Field(max_length=40)
    sunrise_sunset: str | None = Field(max_length=20)
    civil_twilight: str | None = Field(max_length=20)
    road_features: list[RoadFeature] = Field(max_length=12)

    @field_validator("start_time")
    @classmethod
    def require_local_time(cls, value: datetime) -> datetime:
        if value.tzinfo is not None:
            raise ValueError("Provide local time at the accident location without a UTC offset.")
        return value


class ClassProbability(BaseModel):
    severity: int
    probability: float


class PredictionResponse(BaseModel):
    predicted_severity: int
    interpretation: str
    probabilities: list[ClassProbability]
    model_version: str
    imputed_fields: list[str]
    reliability: str
    disclaimer: str


class AnalyticsRow(BaseModel):
    key: str
    records: int
    share: float
    severity_1: int
    severity_2: int
    severity_3: int
    severity_4: int


class AnalyticsResponse(BaseModel):
    group_by: str
    filters: dict
    denominator: int
    first_record: str | None
    last_record: str | None
    total_groups: int
    rows: list[AnalyticsRow]
    note: str
