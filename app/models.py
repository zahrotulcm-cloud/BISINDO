from sqlalchemy import (
    Column, BigInteger, String, DateTime, Boolean,
    Float, Text, JSON, ForeignKey, Integer, DECIMAL
)
from sqlalchemy.orm import relationship
from datetime import datetime
from sqlalchemy.types import JSON as JSONType

from .database import Base


class Dataset(Base):
    """Model untuk menyimpan gesture samples yang di-collect dari Leap Motion"""
    __tablename__ = "dataset"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    label = Column(String(1), nullable=False, index=True)  # A-Z
    
    # Simpan 278 features sebagai JSON untuk fleksibilitas
    # Format: {"f0": 0.123, "f1": 0.456, ..., "f277": 0.789}
    features = Column(JSONType, nullable=False)
    
    # Metadata
    confidence = Column(Float, nullable=True)  # Confidence dari prediction saat recording
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    source = Column(String(50), default="leap_motion", nullable=False)  # leap_motion/manual/other
    is_validated = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    
    # Untuk tracking
    created_by = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    predicted_letter = Column(String(5), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    client_id = Column(String(255), nullable=True)
    extra_json = Column(JSON, nullable=True)

    feedbacks = relationship("Feedback", back_populates="prediction")


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    predicted = Column(String(5), nullable=False)
    actual = Column(String(5), nullable=False)
    confidence = Column(Float, nullable=False)
    comment = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=False, default=False)

    prediction_id = Column(BigInteger, ForeignKey("predictions.id"), nullable=True)
    prediction = relationship("Prediction", back_populates="feedbacks")


class SignAsset(Base):
    __tablename__ = "sign_assets"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    label = Column(String(50), nullable=False, index=True)   # "A", "B", "AKU"
    type = Column(String(20), nullable=False, default="letter")  # "letter"/"word"
    file_path = Column(String(512), nullable=False)          # "A.png" / "sign_images/A.png"
    media_type = Column(String(20), nullable=False, default="image/png")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)