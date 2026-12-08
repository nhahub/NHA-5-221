import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from us_accidents.training.contract import CATEGORICAL_FEATURES, GEO_KEYS

MISSING_CATEGORY = "Missing"


class FeatureTypeCoercer(TransformerMixin, BaseEstimator):
    def __init__(self, numeric_features, text_features):
        self.numeric_features = numeric_features
        self.text_features = text_features

    def fit(self, frame, target=None):
        self.fitted_ = True
        return self

    def transform(self, frame):
        columns = {}
        for name in self.numeric_features:
            values = pd.to_numeric(frame[name], errors="raise")
            columns[name] = values.to_numpy(dtype="float64", na_value=np.nan)
        for name in self.text_features:
            values = frame[name].astype("object")
            columns[name] = values.where(values.notna(), MISSING_CATEGORY).to_numpy(dtype="object")
        return pd.DataFrame(columns, index=frame.index)


class FrequencyEncoder(TransformerMixin, BaseEstimator):
    def fit(self, frame, target=None):
        frame = pd.DataFrame(frame)
        self.feature_names_ = list(frame.columns)
        self.frequencies_ = {
            name: frame[name].value_counts(normalize=True).to_dict() for name in self.feature_names_
        }
        return self

    def transform(self, frame):
        frame = pd.DataFrame(frame)
        encoded = [
            frame[name].map(self.frequencies_[name]).fillna(0.0).to_numpy(dtype="float32")
            for name in self.feature_names_
        ]
        return np.column_stack(encoded)


def group_features(features: list) -> tuple:
    geo = [name for name in features if name in GEO_KEYS]
    categorical = [name for name in features if name in CATEGORICAL_FEATURES]
    numeric = [name for name in features if name not in geo and name not in categorical]
    return numeric, categorical, geo


def build_preprocessor(features: list, style: str) -> Pipeline:
    numeric, categorical, geo = group_features(features)
    numeric_steps = [("impute", SimpleImputer(strategy="median", keep_empty_features=True))]
    if style == "linear":
        numeric_steps.append(("scale", StandardScaler()))
        category_encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32)
    else:
        category_encoder = OrdinalEncoder(
            handle_unknown="use_encoded_value", unknown_value=-1, dtype=np.float32
        )
    transformers = [("numeric", Pipeline(numeric_steps), numeric)]
    if categorical:
        transformers.append(("categorical", category_encoder, categorical))
    if geo:
        geo_steps = [("frequency", FrequencyEncoder())]
        if style == "linear":
            geo_steps.append(("scale", StandardScaler()))
        transformers.append(("geo", Pipeline(geo_steps), geo))
    return Pipeline(
        [
            ("types", FeatureTypeCoercer(numeric, categorical + geo)),
            ("columns", ColumnTransformer(transformers, sparse_threshold=0.0)),
        ]
    )


def categorical_mask(features: list) -> list:
    numeric, categorical, geo = group_features(features)
    return [False] * len(numeric) + [True] * len(categorical) + [False] * len(geo)
