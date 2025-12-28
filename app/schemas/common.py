"""
Pydantic Schemas for Request/Response Validation
"""
from pydantic import BaseModel, Field, validator
from typing import List, Optional
import numpy as np


class PredictionRequest(BaseModel):
    """Request model for single prediction."""
    features: List[float] = Field(..., min_items=278, max_items=278)

    @validator('features')
    def validate_features(cls, v):
        if len(v) != 278:
            raise ValueError(f"Expected exactly 278 features, got {len(v)}")
        invalid_count = sum(1 for x in v if not np.isfinite(x))
        if invalid_count > 0:
            raise ValueError(f"Features contain {invalid_count} NaN or infinite values")
        if all(x == 0.0 for x in v):
            raise ValueError("All features are zero - check feature extraction")
        return v

    class Config:
        json_schema_extra = {"example": {"features": [1.5] * 278}}


class TopPrediction(BaseModel):
    """Top prediction item."""
    letter: str
    prob: float


class PredictionResponse(BaseModel):
    """Response model for single prediction."""
    predicted_letter: str
    confidence: float
    confidence_percentage: float
    processing_time_ms: float
    server_latency: Optional[float] = None
    top5_predictions: List[TopPrediction]


class InputCheckResponse(BaseModel):
    """Response for input check endpoint."""
    feature_count: int
    min_value: float
    max_value: float
    mean_value: float
    std_value: float
    zero_count: int
    nan_count: int
    inf_count: int
    sample_first_10: List[float]


class BatchPredictionItem(BaseModel):
    """Single item in batch prediction response."""
    predicted_letter: str
    confidence: float
    confidence_percentage: float
    top5_predictions: List[TopPrediction]


class BatchPredictionResponse(BaseModel):
    """Response model for batch prediction."""
    predictions: List[BatchPredictionItem]
    total_samples: int
    processing_time_ms: float


class FeedbackRequest(BaseModel):
    """Request model for feedback submission."""
    predicted_letter: str
    actual_letter: str
    confidence: float
    user_comment: Optional[str] = None


class FeedbackResponse(BaseModel):
    """Response model for feedback submission."""
    status: str
    message: str
    feedback_id: Optional[int] = None


class AnalyticsRequest(BaseModel):
    """Request model for analytics export."""
    format: str = Field(default="json", description="Export format: json or csv")
    limit: int = Field(default=1000, description="Maximum records to export")


class DatasetSaveRequest(BaseModel):
    """Request model for saving to dataset."""
    features: List[float] = Field(..., min_items=278, max_items=278)
    label: str = Field(..., min_length=1, max_length=1)
    metadata: Optional[dict] = None


class DatasetResponse(BaseModel):
    """Response model for dataset operations."""
    status: str
    message: str
    samples_count: Optional[int] = None
    last_update: Optional[str] = None
