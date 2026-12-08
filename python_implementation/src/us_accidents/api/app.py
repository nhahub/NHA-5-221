import logging
from enum import Enum
from typing import Annotated

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from us_accidents.api.analytics import GROUPS, AnalyticsService
from us_accidents.api.errors import ApiError
from us_accidents.api.prediction import PredictionService
from us_accidents.api.schemas import AnalyticsResponse, PredictionRequest, PredictionResponse
from us_accidents.api.settings import ApiSettings

logger = logging.getLogger("us_accidents.api")
GroupBy = Enum("GroupBy", {name: name for name in GROUPS}, type=str)


class Services:
    def __init__(self, settings: ApiSettings):
        self.settings = settings
        self.cache = {}

    def get(self, factory):
        if factory not in self.cache:
            self.cache[factory] = factory(self.settings)
        return self.cache[factory]

    def available(self, factory) -> bool:
        try:
            self.get(factory)
        except ApiError:
            return False
        return True


def error_response(status_code: int, code: str, message: str, details: list) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message, "details": details}})


def validation_field(item: dict) -> str:
    if item["type"] == "json_invalid":
        return "body"
    return ".".join(str(part) for part in item["loc"][1:]) or "body"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def handle_api_error(request: Request, error: ApiError):
        return error_response(error.status_code, error.code, error.message, error.details)

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, error: RequestValidationError):
        details = [
            {"field": validation_field(item), "message": item["msg"]}
            for item in error.errors()
        ]
        return error_response(422, "invalid_input", "The request contains invalid values.", details)

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, error: Exception):
        logger.error("Unhandled error on %s", request.url.path, exc_info=error)
        return error_response(500, "internal_error", "The request could not be completed.", [])


def analytics_filters(
    year: Annotated[int | None, Query(ge=2016, le=2023)] = None,
    state: Annotated[str | None, Query(pattern="^[A-Z]{2}$")] = None,
    severity: Annotated[int | None, Query(ge=1, le=4)] = None,
) -> dict:
    values = {"year": year, "state": state, "severity": severity}
    return {name: value for name, value in values.items() if value is not None}


Filters = Annotated[dict, Depends(analytics_filters)]


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    settings = settings or ApiSettings()
    services = Services(settings)
    app = FastAPI(title="US Accidents Intelligence Platform API", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)

    @app.get("/health")
    def health():
        model_ready = services.available(PredictionService)
        data_ready = services.available(AnalyticsService)
        return {
            "status": "ok" if model_ready and data_ready else "degraded",
            "model_loaded": model_ready,
            "data_available": data_ready,
        }

    @app.get("/model/info")
    def model_information():
        return services.get(PredictionService).information()

    @app.get("/predict/options")
    def prediction_options():
        return services.get(PredictionService).options()

    @app.post("/predict", response_model=PredictionResponse)
    def predict(request: PredictionRequest):
        return services.get(PredictionService).predict(request)

    @app.get("/analytics/overview")
    def overview(filters: Filters):
        return services.get(AnalyticsService).overview(filters)

    @app.get("/analytics/counts", response_model=AnalyticsResponse)
    def counts(group_by: GroupBy, filters: Filters, limit: Annotated[int, Query(ge=1, le=200)] = 60):
        return services.get(AnalyticsService).counts(group_by.value, filters, limit)

    @app.get("/analytics/geography")
    def geography(filters: Filters):
        return services.get(AnalyticsService).geography(filters)

    return app
