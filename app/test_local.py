from fastapi import FastAPI, HTTPException, status, Request, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from typing import List, Optional, Dict, Any
import numpy as np
import json
import time
import asyncio
from pathlib import Path
import os
import logging
import logging.handlers
import csv
import traceback
from datetime import datetime
from collections import defaultdict
from sqlalchemy.orm import Session
from app.database import get_db
from sqlalchemy import func
from dotenv import load_dotenv
import onnxruntime as ort
from unittest.mock import Mock

# Import services
from app.services import (
    ModelLoader,
    PredictionService,
    PredictionStabilityTracker,
    ConnectionManager,
)

# Import schemas
from app.schemas import (
    PredictionRequest,
    PredictionResponse,
    TopPrediction,
    InputCheckResponse,
    BatchPredictionItem,
    BatchPredictionResponse,
    FeedbackRequest,
    FeedbackResponse,
    AnalyticsRequest,
    DatasetSaveRequest,
    DatasetResponse,
)

# Load environment variables from .env
load_dotenv()

# ============================================================
# � Project Root Path Configuration
# ============================================================
# Get project root directory (parent of app/ folder)
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# ============================================================
# �📝 Logging Configuration
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def setup_file_logging():
    """Setup logging ke file untuk monitoring."""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_dir / "bisindo_api.log",
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    ))
    
    logger.addHandler(file_handler)
    logger.info("File logging initialized")

# ============================================================
# 🧠 FastAPI Initialization
# ============================================================
app = FastAPI(
    title="BISINDO Sign Language Recognition API - Leap Motion",
    description="Recognize BISINDO letters (A-Z) using Leap Motion Controller - 278 features",
    version="2.4.0"
)

# ============================================================
# 🔒 CORS Configuration
# ============================================================
CORS_ALLOW_ORIGINS = os.getenv("CORS_ALLOW_ORIGINS", "*")
allow_origins = [o.strip() for o in CORS_ALLOW_ORIGINS.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# 📦 Global Variables & Instances
# ============================================================
ARTIFACTS_DIR = Path(os.getenv("ARTIFACTS_DIR", "artifacts"))

# Initialize model loader
model_loader = ModelLoader(ARTIFACTS_DIR)

# Initialize services (will be loaded on startup)
prediction_service: Optional[PredictionService] = None
stability_tracker = PredictionStabilityTracker(stability_threshold=4.0)
manager = ConnectionManager()

# Analytics & Logging
prediction_log = []
prediction_stats = defaultdict(int)
feedback_data = []

# Rate Limiting (increased for development)
rate_limit_storage = defaultdict(list)
RATE_LIMIT = 10000  # requests per minute (increased for development/testing)
RATE_WINDOW = 60  # seconds

# ============================================================
# 🛠️ Utility Functions
# ============================================================
def softmax(arr: np.ndarray) -> np.ndarray:
    """Numerically stable softmax on 2D array (batch, classes)."""
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    z = arr - np.max(arr, axis=1, keepdims=True)
    exp_z = np.exp(z)
    sm = exp_z / np.sum(exp_z, axis=1, keepdims=True)
    return sm

def ensure_model_ready():
    """Raise HTTPException(503) if model artifacts are not loaded."""
    if not model_loader.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model artifacts not loaded. Check server logs and artifact paths."
        )

def check_rate_limit(client_id: str) -> bool:
    """Check if client exceeded rate limit."""
    now = time.time()
    # Clean old requests
    rate_limit_storage[client_id] = [
        req_time for req_time in rate_limit_storage[client_id]
        if now - req_time < RATE_WINDOW
    ]
    
    # Check limit
    if len(rate_limit_storage[client_id]) >= RATE_LIMIT:
        return False
    
    rate_limit_storage[client_id].append(now)
    return True

# ============================================================
# 🚀 Startup & Shutdown Events
# ============================================================
@app.on_event("startup")
async def startup_events():
    """Load models and setup logging on startup."""
    global prediction_service

    logger.info(f"Current working directory: {os.getcwd()}")
    logger.info(f"sign_images exists: {Path('sign_images').exists()}")
    logger.info(f"sign_images absolute: {Path('sign_images').absolute()}")

    # Database setup
    try:
        from app.database import Base, engine
        Base.metadata.create_all(bind=engine)
        logger.info("[OK] Database tables created/verified")
    except Exception as e:
        logger.warning(f"[WARN] Database setup: {e}")

    # Setup file logging
    setup_file_logging()
    logger.info("=" * 70)
    logger.info("[START] BISINDO API STARTING...")
    logger.info("=" * 70)

    try:
        # Load all artifacts using ModelLoader service
        model_loader.load_all()
        
        if model_loader.is_ready():
            logger.info("[OK] Model loaded: best_model.onnx")
            logger.info("[OK] Scaler loaded: scaler.pkl")
            logger.info("[OK] Label map loaded (26 classes: A-Z)")
            logger.info("[LOADED] All artifacts loaded successfully!")
            logger.info("[INFO] Expected Input: 278 features per sample")
            
            # Initialize prediction service with loaded artifacts
            prediction_service = PredictionService(model_loader)
        else:
            logger.warning("[INCOMPLETE] Artifacts incomplete. Prediction endpoints will return 503 until resolved.")

    except Exception as e:
        prediction_service = None
        logger.exception("[ERROR] Unexpected error while loading artifacts: %s", e)

    logger.info("=" * 70)
    logger.info("[OK] BISINDO API READY!")
    logger.info("=" * 70)

@app.on_event("shutdown")
async def shutdown_events():
    """Cleanup on shutdown."""
    logger.info("[SHUTDOWN] BISINDO API Shutting down...")

# ============================================================
#  Templates & Static Files
# ============================================================
try:
    app.mount("/js", StaticFiles(directory="frontend/js"), name="js")
    app.mount("/css", StaticFiles(directory="frontend/css"), name="css")
    app.mount("/data", StaticFiles(directory="data"), name="data")
    app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")
    logger.info("[OK] Mounted /js, /css, /data, and /frontend directories")
except Exception as e:
    logger.warning("[WARN]  Could not mount static directories: %s", e)

# NOTE: /signs mounting REMOVED - now using database for sign assets
# See /sign-asset/{label} and /sign-image/{asset_id} endpoints instead

@app.get("/", tags=["Root"])
async def root(request: Request):
    """Serve the main HTML interface directly as static file."""
    try:
        html_path = Path("frontend") / "test_leap.html"
        
        if not html_path.exists():
            logger.warning("[WARN] test_leap.html not found at %s", html_path.absolute())
            return HTMLResponse(
                content="""
                <html>
                <head><title>BISINDO API</title></head>
                <body style="font-family: Arial; padding: 20px;">
                    <h1>🤟 BISINDO API</h1>
                    <p>Frontend file not found.</p>
                    <p><a href="/docs">Use /docs for API documentation.</a></p>
                </body>
                </html>
                """,
                status_code=200
            )
        
        # Read and serve the HTML file directly
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        logger.info("[OK] Serving: test_leap.html from %s", html_path.absolute())
        return HTMLResponse(content=html_content, status_code=200)
        
    except Exception as e:
        logger.error("[ERROR] Error serving root: %s", e)
        return HTMLResponse(
            content=f"""
            <html>
            <head><title>BISINDO API - Error</title></head>
            <body style="font-family: Arial; padding: 20px;">
                <h1>🤟 BISINDO API</h1>
                <p>Error: {str(e)}</p>
                <p><a href="/docs">Use /docs for API documentation.</a></p>
            </body>
            </html>
            """,
            status_code=200
        )

# ============================================================
# 💬 Core Prediction Endpoints
# ============================================================
@app.get("/health", tags=["System"])
async def health_check():
    """Check API health and model status."""
    scaler_info: Dict[str, Any] = {}
    if prediction_service is not None and prediction_service.scaler is not None:
        scaler_info = {
            "type": type(prediction_service.scaler).__name__,
            "n_features": getattr(prediction_service.scaler, 'n_features_in_', 'unknown')
        }

    is_healthy = prediction_service is not None and model_loader.is_ready()
    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "model_loaded": prediction_service is not None and prediction_service.session is not None,
        "scaler_loaded": prediction_service is not None and prediction_service.scaler is not None,
        "label_map_loaded": prediction_service is not None and prediction_service.label_map is not None,
        "scaler_info": scaler_info,
        "classes": len(prediction_service.label_map) if prediction_service and prediction_service.label_map else 0,
        "input_features": 278,
        "expected_structure": "278 features: [left_hand_137, right_hand_137, padding_4]",
        "data_flow": "Frontend sends raw features → Backend scales → ONNX predicts"
    }

@app.get("/sign-asset/{label}", tags=["Sign"])
async def get_sign_asset(label: str, db: Session = Depends(get_db)):
    """Get sign asset from database (BUKAN dari folder filesystem)."""
    from app import models
    label = label.upper()
    logger.info(f"[DBG] Requesting sign asset from DB for: {label}")
    
    # Query database
    sign_asset = db.query(models.SignAsset).filter(
        models.SignAsset.label == label,
        models.SignAsset.is_active == True
    ).first()
    
    if not sign_asset:
        logger.warning(f"[WARN] Sign asset not found in database: {label}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sign asset for '{label}' not found in database. Ensure it's uploaded and active."
        )
    
    logger.info(f"[OK] Found sign asset in DB for {label}: id={sign_asset.id}, type={sign_asset.type}")
    
    return {
        "id": sign_asset.id,
        "label": sign_asset.label,
        "type": sign_asset.type,
        "media_type": sign_asset.media_type,
        "file_path": sign_asset.file_path,
        "url": f"/sign-image/{sign_asset.id}",  # New endpoint to serve image
        "source": "database",
        "is_active": sign_asset.is_active,
        "created_at": sign_asset.created_at.isoformat()
    }

@app.get("/sign-image/{asset_id}", tags=["Sign"])
async def get_sign_image(asset_id: int, db: Session = Depends(get_db)):
    """Serve sign image binary from database."""
    from app import models
    from fastapi.responses import FileResponse
    
    logger.info(f"[IMG] Serving sign image: asset_id={asset_id}")
    
    # Query database
    sign_asset = db.query(models.SignAsset).filter(
        models.SignAsset.id == asset_id,
        models.SignAsset.is_active == True
    ).first()
    
    if not sign_asset:
        logger.warning(f"[WARN] Sign image not found in database: id={asset_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sign image with id {asset_id} not found"
        )
    
    # Serve file from disk - convert relative path to absolute using PROJECT_ROOT
    # Database stores: sign_images/A.png
    # Convert to: /absolute/path/bisindo/sign_images/A.png
    relative_path = sign_asset.file_path
    file_path = PROJECT_ROOT / relative_path
    
    if not file_path.exists():
        logger.error(f"[ERROR] File on disk not found for id={asset_id}")
        logger.error(f"[ERROR] Requested: {relative_path}")
        logger.error(f"[ERROR] Full path: {file_path}")
        logger.error(f"[ERROR] Project root: {PROJECT_ROOT}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Image file not found: {file_path}"
        )
    
    logger.info(f"[OK] Serving image: {file_path}")
    
    # Determine media type
    media_type = "image/png" if str(file_path).lower().endswith('.png') else "image/jpeg"
    
    return FileResponse(path=file_path, media_type=media_type)


@app.post("/admin/upload-kamus", tags=["Admin"])
async def upload_kamus(db: Session = Depends(get_db)):
    """Upload/Update Kamus BISINDO to database from /data folder."""
    from app import models
    
    kamus_path = Path("data/KAMUS BISINDO.jpg")
    
    # Check if file exists
    if not kamus_path.exists():
        logger.error(f"[ERROR] Kamus file not found: {kamus_path}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Kamus file not found at {kamus_path}"
        )
    
    try:
        # Check if KAMUS already exists
        existing = db.query(models.SignAsset).filter(
            models.SignAsset.label == "KAMUS"
        ).first()
        
        if existing:
            # Update existing record
            existing.file_path = str(kamus_path)
            existing.media_type = "image/jpeg"
            existing.is_active = True
            db.commit()
            logger.info(f"[OK] Kamus updated in database (id={existing.id})")
            return {
                "status": "updated",
                "id": existing.id,
                "label": "KAMUS",
                "file_path": str(kamus_path),
                "message": "Kamus BISINDO updated successfully"
            }
        else:
            # Create new record
            new_asset = models.SignAsset(
                label="KAMUS",
                type="kamus",
                file_path=str(kamus_path),
                media_type="image/jpeg",
                is_active=True
            )
            db.add(new_asset)
            db.commit()
            db.refresh(new_asset)
            logger.info(f"[OK] Kamus inserted to database (id={new_asset.id})")
            return {
                "status": "created",
                "id": new_asset.id,
                "label": "KAMUS",
                "file_path": str(kamus_path),
                "message": "Kamus BISINDO uploaded successfully"
            }
    
    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Error uploading Kamus: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error uploading Kamus: {str(e)}"
        )


@app.post("/predict/check_input", response_model=InputCheckResponse, tags=["Debug"])
async def check_input(request: PredictionRequest):
    """Analyze input features for debugging."""
    X = np.array(request.features)

    zero_count = int(np.sum(X == 0.0))
    nan_count = int(np.sum(np.isnan(X)))
    inf_count = int(np.sum(np.isinf(X)))

    result = InputCheckResponse(
        feature_count=len(X),
        min_value=float(X.min()),
        max_value=float(X.max()),
        mean_value=float(X.mean()),
        std_value=float(X.std()),
        zero_count=zero_count,
        nan_count=nan_count,
        inf_count=inf_count,
        sample_first_10=X[:10].tolist()
    )

    logger.info("[DBG] Input check: %d zeros, %d NaN, %d Inf", zero_count, nan_count, inf_count)
    return result


@app.post("/predict", response_model=PredictionResponse, tags=["Prediction"])
async def predict(request_body: PredictionRequest, request: Request):
    """Predict BISINDO letter from 278 features."""

    # TIMING: Server start
    t_server_start = time.time()
    
    # Rate limiting
    client_id = request.client.host if request.client else "unknown"
    if not check_rate_limit(client_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Maximum 60 requests per minute."
        )
    
    start = time.time()
    ensure_model_ready()

    X = np.array(request_body.features, dtype=np.float32).reshape(1, -1)

    logger.info("[RCV] Received features - Shape: %s", X.shape)
    logger.info("   Raw stats: min=%.3f, max=%.3f, mean=%.3f, std=%.3f", X.min(), X.max(), X.mean(), X.std())

    # TIMING: Before scaling
    t_before_scale = time.time()
    try:
        X_scaled = prediction_service.scaler.transform(X).astype(np.float32)
    except Exception as e:
        logger.exception("Scaler transform failed: %s", e)
        raise HTTPException(status_code=500, detail="Scaler transform failed")
    
    # TIMING: After scaling, before inference
    t_before_inference = time.time()
    scale_time = (t_before_inference - t_before_scale) * 1000

    logger.info("[DATA] After scaling - min=%.3f, max=%.3f, mean=%.3f", X_scaled.min(), X_scaled.max(), X_scaled.mean())

    input_name = prediction_service.session.get_inputs()[0].name
    output = prediction_service.session.run(None, {input_name: X_scaled})
    
    # TIMING: After inference
    t_after_inference = time.time()
    inference_time = (t_after_inference - t_before_inference) * 1000
    
    # [FIX] FIX: ONNX MLPClassifier returns 2 outputs
    # output[0] = class labels (int64) - NOT WHAT WE WANT
    # output[1] = probabilities (float32, shape: [batch, n_classes]) - THIS IS WHAT WE NEED!
    
    if len(output) > 1:
        probs_raw = np.asarray(output[1])  # ← USE OUTPUT[1] FOR PROBABILITIES
        logger.info("[OK] Using output[1] (probabilities) - shape: %s", probs_raw.shape)
    else:
        # Fallback jika hanya ada 1 output
        probs_raw = np.asarray(output[0])
        logger.warning("[WARN] Only 1 output detected, using output[0]")

    # Validasi shape
    if probs_raw.ndim == 1:
        probs_raw = probs_raw.reshape(1, -1)
    
    logger.info(f"[DATA] Probabilities: shape={probs_raw.shape}, sum={probs_raw[0].sum():.4f}")

    # Cek apakah perlu softmax (seharusnya tidak, karena sudah probabilities)
    row_sum = float(np.sum(probs_raw[0]))
    if not (0.99 <= row_sum <= 1.01):
        logger.warning("[WARN] Probabilities don't sum to 1 (sum=%.4f), applying softmax", row_sum)
        probs = softmax(probs_raw)
    else:
        probs = probs_raw

    pred_idx = int(np.argmax(probs[0]))
    confidence = float(probs[0][pred_idx])
    predicted_letter = prediction_service.label_map.get(pred_idx, "UNKNOWN")

    # Top 5 predictions
    top5_indices = np.argsort(probs[0])[-5:][::-1]
    top5_list = []
    for i in top5_indices:
        i_int = int(i)
        letter = prediction_service.label_map.get(i_int, "UNK")
        prob = float(probs[0][i_int])
        top5_list.append(TopPrediction(letter=letter, prob=prob))
        logger.info(f"   Top {len(top5_list)}: {letter} = {prob:.4f} ({prob*100:.2f}%)")

    # TIMING: Calculate latencies
    t_server_end = time.time()
    total_server_time = (t_server_end - t_server_start) * 1000
    post_process_time = total_server_time - scale_time - inference_time
    
    proc_time = (time.time() - start) * 1000
    
    # [TIME] DELAY: Ensure consistent 1.5 second response time
    delay_needed = max(0, 1500 - proc_time)
    if delay_needed > 0:
        logger.info(f"[TIME] Delaying {delay_needed:.2f}ms to reach 1.5s target")
        await asyncio.sleep(delay_needed / 1000)
        proc_time = (time.time() - start) * 1000
    
    logger.info("[PRED] Prediction: %s (%.2f%%)", predicted_letter, confidence * 100)
    logger.info("[TIME] TIMING (ms): Total=%.2f | Scale=%.2f | Inference=%.2f | PostProcess=%.2f", 
                total_server_time, scale_time, inference_time, post_process_time)

    # Log prediction
    prediction_log.append({
        "timestamp": datetime.now().isoformat(),
        "predicted_letter": predicted_letter,
        "confidence": confidence
    })
    prediction_stats[predicted_letter] += 1

    return PredictionResponse(
        predicted_letter=predicted_letter,
        confidence=confidence,
        confidence_percentage=confidence * 100,
        processing_time_ms=round(proc_time, 2),
        server_latency=round(total_server_time, 2),  # Add server latency for client
        top5_predictions=top5_list
    )

# TAMBAHKAN predict_batch DENGAN FIX
@app.post("/predict/batch", response_model=BatchPredictionResponse, tags=["Prediction"])
async def predict_batch(requests: List[PredictionRequest]):
    """Batch prediction for multiple samples."""
    start = time.time()
    ensure_model_ready()

    X = np.array([req.features for req in requests], dtype=np.float32)
    logger.info("[RCV] Batch prediction: %d samples", len(requests))

    try:
        X_scaled = prediction_service.scaler.transform(X).astype(np.float32)
    except Exception as e:
        logger.exception("Scaler transform failed for batch: %s", e)
        raise HTTPException(status_code=500, detail="Scaler transform failed for batch")

    input_name = prediction_service.session.get_inputs()[0].name
    output = prediction_service.session.run(None, {input_name: X_scaled})
    
    # [FIX] FIX: Use output[1] for probabilities
    if len(output) > 1:
        probs_raw = np.asarray(output[1])
        logger.info("[OK] Using output[1] (probabilities) for batch")
    else:
        probs_raw = np.asarray(output[0])
        logger.warning("[WARN] Only 1 output for batch, using output[0]")

    row_sums = probs_raw.sum(axis=1)
    if np.any((row_sums < 0.99) | (row_sums > 1.01)):
        logger.info("⚙️ Batch outputs not normalized; applying softmax.")
        probs = softmax(probs_raw)
    else:
        probs = probs_raw

    results: List[BatchPredictionItem] = []
    for prob in probs:
        pred_idx = int(np.argmax(prob))
        confidence = float(prob[pred_idx])
        predicted_letter = prediction_service.label_map.get(pred_idx, "UNKNOWN")
        top5_indices = np.argsort(prob)[-5:][::-1]
        top5 = [TopPrediction(letter=prediction_service.label_map.get(int(j), "UNK"), prob=float(prob[int(j)])) for j in top5_indices]
        results.append(BatchPredictionItem(
            predicted_letter=predicted_letter,
            confidence=confidence,
            confidence_percentage=confidence * 100,
            top5_predictions=top5
        ))

    proc_time = (time.time() - start) * 1000
    logger.info("[OK] Batch completed in %.2fms", proc_time)

    return BatchPredictionResponse(
        predictions=results,
        total_samples=len(requests),
        processing_time_ms=round(proc_time, 2)
    )

# ============================================================
# [DATA] Analytics Endpoints
# ============================================================
@app.get("/analytics/stats", tags=["Analytics"])
async def get_prediction_stats():
    """Get prediction statistics."""
    if not prediction_log:
        return {
            "total_predictions": 0,
            "letter_distribution": {},
            "message": "No predictions logged yet"
        }
    
    total = len(prediction_log)
    avg_confidence = sum(p.get("confidence", 0) for p in prediction_log) / total if total > 0 else 0
    sorted_stats = dict(sorted(prediction_stats.items(), key=lambda x: x[1], reverse=True))
    
    return {
        "total_predictions": total,
        "average_confidence": round(avg_confidence, 4),
        "letter_distribution": sorted_stats,
        "recent_predictions": prediction_log[-10:]
    }

@app.post("/analytics/export", tags=["Analytics"])
async def export_predictions():
    """Export prediction log to CSV."""
    if not prediction_log:
        raise HTTPException(status_code=404, detail="No predictions to export")
    
    csv_path = ARTIFACTS_DIR / f"predictions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    try:
        with open(csv_path, 'w', newline='') as csvfile:
            fieldnames = ['timestamp', 'predicted_letter', 'confidence']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(prediction_log)
        
        return {
            "status": "exported",
            "file": str(csv_path),
            "total_records": len(prediction_log)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")

# ============================================================
# 💬 Feedback Endpoints
# ============================================================
@app.post("/feedback", tags=["Feedback"])
async def submit_feedback(feedback: FeedbackRequest):
    """Submit feedback when prediction is incorrect."""
    feedback_entry = {
        "timestamp": datetime.now().isoformat(),
        "predicted": feedback.predicted_letter,
        "actual": feedback.actual_letter,
        "confidence": feedback.confidence,
        "comment": feedback.user_comment,
        "is_correct": feedback.predicted_letter == feedback.actual_letter
    }
    
    feedback_data.append(feedback_entry)
    
    return {
        "status": "received",
        "message": "Terima kasih atas feedback Anda!",
        "total_feedback": len(feedback_data)
    }

@app.get("/feedback/summary", tags=["Feedback"])
async def get_feedback_summary():
    """Get feedback summary."""
    if not feedback_data:
        return {
            "total_feedback": 0,
            "accuracy": 0,
            "message": "No feedback received yet"
        }
    
    total = len(feedback_data)
    correct = sum(1 for f in feedback_data if f["is_correct"])
    accuracy = (correct / total * 100) if total > 0 else 0
    
    error_patterns = defaultdict(int)
    for f in feedback_data:
        if not f["is_correct"]:
            error_patterns[f"{f['predicted']} → {f['actual']}"] += 1
    
    top_errors = dict(sorted(error_patterns.items(), key=lambda x: x[1], reverse=True)[:5])
    
    return {
        "total_feedback": total,
        "correct_predictions": correct,
        "accuracy_percentage": round(accuracy, 2),
        "top_error_patterns": top_errors,
        "recent_feedback": feedback_data[-5:]
    }

@app.post("/auto-save-dataset", tags=["Dataset"])
async def auto_save_dataset(request: DatasetSaveRequest, db: Session = Depends(get_db)):
    """Auto-save dataset dengan stabilitas 4 detik ke MySQL database."""
    try:
        from app import models
        import json as json_lib
        
        # Convert features list ke JSON string (untuk MySQL LONGTEXT)
        features_json = json_lib.dumps([float(x) for x in request.features])
        
        new_record = models.Dataset(
            label=request.label,
            features=features_json,  # Store as JSON string
            confidence=request.confidence if hasattr(request, 'confidence') else 0.85,
            source="leap_motion",
            is_validated=False,
            created_by="auto_save"
        )
        
        db.add(new_record)
        db.commit()
        db.refresh(new_record)
        
        logger.info(f"[OK] [AUTO-SAVE] Saved to MySQL: label={request.label}, id={new_record.id}, features_count={len(request.features)}")
        
        return {
            "status": "auto_saved",
            "message": f"[OK] Dataset for '{request.label}' auto-saved to MySQL database",
            "label": str(request.label),
            "record_id": new_record.id,
            "confidence": request.confidence if hasattr(request, 'confidence') else 0.85,
            "feature_count": len(request.features),
            "timestamp": datetime.utcnow().isoformat(),
            "auto_saved": True,
            "storage": "mysql",
            "database": "bisindo"
        }
    
    except Exception as e:
        db.rollback()
        logger.exception(f"[ERROR] [ERROR] Failed to auto-save to MySQL: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save to MySQL: {str(e)}"
        )

@app.post("/save-to-dataset", tags=["Dataset"])
async def save_to_dataset(request: DatasetSaveRequest, db: Session = Depends(get_db)):
    """Simpan fitur Leap Motion ke MySQL database."""
    try:
        from app import models
        import json as json_lib
        
        # Convert features list ke JSON string (untuk MySQL LONGTEXT)
        features_json = json_lib.dumps([float(x) for x in request.features])
        
        new_record = models.Dataset(
            label=request.label,
            features=features_json,  # Store as JSON string
            confidence=request.confidence if hasattr(request, 'confidence') else 0.85,
            source="leap_motion",
            is_validated=True,  # Manual save = validated
            created_by="manual_save"
        )
        
        db.add(new_record)
        db.commit()
        db.refresh(new_record)
        
        logger.info(f"[OK] [MANUAL-SAVE] Saved to MySQL: label={request.label}, id={new_record.id}")
        
        return {
            "status": "saved",
            "message": f"[OK] Data untuk huruf '{request.label}' berhasil disimpan ke MySQL database",
            "label": request.label,
            "record_id": new_record.id,
            "feature_count": len(request.features),
            "timestamp": datetime.now().isoformat(),
            "storage": "mysql",
            "database": "bisindo"
        }
    
    except Exception as e:
        db.rollback()
        logger.exception(f"[ERROR] [ERROR] Failed to save to MySQL: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Gagal menyimpan dataset: {str(e)}"
        )

@app.get("/dataset/stats", tags=["Dataset"])
async def get_dataset_stats(db: Session = Depends(get_db)):
    """Dapatkan statistik dataset dari database."""
    try:
        from app import models
        
        # Count total records
        total_samples = db.query(models.Dataset).count()
        
        # Count by label
        label_stats = db.query(
            models.Dataset.label,
            func.count(models.Dataset.id).label('count')
        ).group_by(models.Dataset.label).all()
        
        label_counts = {label: count for label, count in label_stats}
        
        if total_samples == 0:
            return {
                "status": "no_data",
                "message": "Dataset belum ada",
                "total_samples": 0,
                "classes": {},
                "storage": "mysql",
                "database": "bisindo"
            }
        
        # Sort by count
        label_counts = dict(sorted(label_counts.items(), key=lambda x: x[1], reverse=True))
        
        logger.info(f"[OK] Dataset stats: {total_samples} total samples, {len(label_counts)} classes")
        
        return {
            "status": "ok",
            "total_samples": total_samples,
            "classes": label_counts,
            "unique_classes": len(label_counts),
            "storage": "mysql",
            "database": "bisindo",
            "message": f"Total {total_samples} sampel dari {len(label_counts)} kelas"
        }
    
    except Exception as e:
        logger.exception(f"[ERROR] Failed to get dataset stats: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Gagal mengambil statistik dataset: {str(e)}"
        )

# ============================================================
# 🔧 System Information Endpoints
# ============================================================
@app.get("/model/info", tags=["System"])
async def get_model_info():
    """Get detailed model information."""
    ensure_model_ready()
    
    model_info = {
        "model_type": "MLP Neural Network (ONNX)",
        "input_features": 278,
        "feature_structure": {
            "left_hand": 137,
            "right_hand": 137,
            "padding": 4
        },
        "output_classes": len(prediction_service.label_map) if prediction_service.label_map else 0,
        "classes": list(prediction_service.label_map.values()) if prediction_service.label_map else [],
        "preprocessing": "StandardScaler normalization",
        "framework": "ONNX Runtime"
    }
    
    if prediction_service.session:
        inputs = prediction_service.session.get_inputs()
        outputs = prediction_service.session.get_outputs()
        
        model_info["onnx_info"] = {
            "input_name": inputs[0].name,
            "input_shape": str(inputs[0].shape),
            "input_type": inputs[0].type,
            "output_name": outputs[0].name,
            "output_shape": str(outputs[0].shape),
        }
    
    return model_info

@app.get("/diagnostics", tags=["System"])
async def system_diagnostics():
    """Complete system diagnostics for troubleshooting."""
    import platform
    import sys
    
    diagnostics = {
        "system": {
            "python_version": sys.version,
            "platform": platform.platform(),
        },
        "dependencies": {
            "onnxruntime": ort.__version__,
            "numpy": np.__version__,
        },
        "model_status": {
            "model_loaded": prediction_service is not None and prediction_service.session is not None,
            "scaler_loaded": prediction_service is not None and prediction_service.scaler is not None,
            "label_map_loaded": prediction_service is not None and prediction_service.label_map is not None,
        },
        "artifacts": {
            "artifacts_dir": str(ARTIFACTS_DIR),
            "model_file_exists": (ARTIFACTS_DIR / "best_model.onnx").exists(),
            "scaler_file_exists": (ARTIFACTS_DIR / "scaler.pkl").exists(),
            "label_map_file_exists": (ARTIFACTS_DIR / "label_map.json").exists(),
        },
        "statistics": {
            "total_predictions": len(prediction_log),
            "total_feedback": len(feedback_data),
            "active_websockets": len(manager.active_connections)
        }
    }
    
    return diagnostics

# ============================================================
# 🔌 WebSocket Endpoint (with Stability Tracking)
# ============================================================
@app.websocket("/ws/predict")
async def websocket_predict(websocket: WebSocket):
    """WebSocket endpoint for real-time prediction dengan auto-save tracking."""
    await manager.connect(websocket)
    client_id = websocket.client[0] if websocket.client else "unknown"
    
    try:
        while True:
            data = await websocket.receive_json()
            features = data.get("features", [])
            client_id = data.get("client_id", client_id)  # Optional client_id from frontend
            
            if len(features) != 278:
                await websocket.send_json({
                    "error": "Invalid feature count",
                    "expected": 278,
                    "received": len(features)
                })
                continue
            
            try:
                X = np.array(features, dtype=np.float32).reshape(1, -1)
                X_scaled = prediction_service.scaler.transform(X).astype(np.float32)
                
                input_name = prediction_service.session.get_inputs()[0].name
                output = prediction_service.session.run(None, {input_name: X_scaled})
                
                # [FIX] FIX: Use output[1]
                if len(output) > 1:
                    probs_raw = np.asarray(output[1])
                else:
                    probs_raw = np.asarray(output[0])
                
                row_sum = float(np.sum(probs_raw[0]))
                if not (0.99 <= row_sum <= 1.01):
                    probs = softmax(probs_raw)
                else:
                    probs = probs_raw
                
                pred_idx = int(np.argmax(probs[0]))
                confidence = float(probs[0][pred_idx])
                predicted_letter = prediction_service.label_map.get(pred_idx, "UNKNOWN")
                
                # [PRED] Track stability untuk auto-save
                stability_info = stability_tracker.update(
                    client_id=client_id,
                    predicted_letter=predicted_letter,
                    confidence=confidence
                )
                
                # Kirim response dengan stability info
                response = {
                    "predicted_letter": predicted_letter,
                    "confidence": confidence,
                    "confidence_percentage": confidence * 100,
                    "timestamp": datetime.now().isoformat(),
                    # Auto-save tracking info
                    "stability": {
                        "is_stable": stability_info["is_stable"],
                        "stable_duration": stability_info["stable_duration"],
                        "stability_threshold": 4.0,
                        "progress_percent": stability_info["progress"],
                        "status": stability_info["status"],
                        "message": stability_info["message"]
                    },
                    "ready_to_save": stability_info["is_stable"]
                }
                
                await websocket.send_json(response)
                
                # Log jika stable
                if stability_info["is_stable"]:
                    logger.info(f"[STABLE] {predicted_letter} (confidence: {confidence:.3f}, client: {client_id})")
                
            except Exception as e:
                logger.error(f"WebSocket prediction error: {str(e)}")
                await websocket.send_json({
                    "error": str(e)
                })
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        stability_tracker.reset_client(client_id)
        logger.info(f"Client {client_id} disconnected from WebSocket")

# ============================================================
# 🔐 Admin Endpoints
# ============================================================
@app.post("/admin/clear_logs", tags=["Admin"])
async def clear_logs(confirm: bool = False):
    global prediction_log, prediction_stats, feedback_data  # ← Pindah ke ATAS
    
    if not confirm:
        return {
            "status": "confirmation_required",
            "message": "Set confirm=true to clear logs",
            "current_logs": len(prediction_log)
        }
    
    logs_count = len(prediction_log)
    feedback_count = len(feedback_data)
    
    prediction_log = []
    prediction_stats = defaultdict(int)
    feedback_data = []
    
    logger.info("[CLEAR] Logs cleared: %d predictions, %d feedback", logs_count, feedback_count)
    
    return {
        "status": "cleared",
        "predictions_cleared": logs_count,
        "feedback_cleared": feedback_count,
        "message": "All logs have been cleared"
    }

# ============================================================
# [WARN] Error Handlers
# ============================================================
@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    logger.error("ValueError: %s", exc)
    return JSONResponse(
        status_code=400,
        content={
            "error": "Validation Error",
            "detail": str(exc),
            "hint": "Check that you're sending exactly 278 features with valid numeric values"
        }
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error("HTTPException: %s", exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )

# ============================================================
# 🚀 Run Server
# ============================================================
if __name__ == "__main__":
    import uvicorn
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 68 + "║")
    print("║" + "  🤟 BISINDO Sign Language Recognition API - Leap Motion".center(68) + "║")
    print("║" + " " * 68 + "║")
    print("╚" + "=" * 68 + "╝")
    print("\n  [DATA] Input: 278 features (Left Hand 137 + Right Hand 137 + Padding 4)")
    print("  [PRED] Output: A–Z letter predictions with confidence scores")
    print("  🔧 Framework: FastAPI + ONNX Runtime + StandardScaler")
    print("\n" + "=" * 70)
    print(" ENDPOINTS:")
    print("=" * 70)
    print("\n  Root & UI:")
    print("    GET  http://localhost:8003/              ✨ Web interface (test_leap.html)")
    print("    GET  http://localhost:8003/health         Health & model status")
    print("\n  Prediction:")
    print("    POST /predict                  Single prediction (278 features)")
    print("    POST /predict/batch            Batch prediction (multiple samples)")
    print("    GET  /predict/test             Test with sample training data")
    print("    WS   /ws/predict               WebSocket real-time prediction")
    print("\n  Analytics:")
    print("    GET  /analytics/stats          Prediction statistics")
    print("    POST /analytics/export         Export logs to CSV")
    print("    POST /feedback                 Submit feedback for wrong predictions")
    print("    GET  /feedback/summary         Feedback summary & error patterns")
    print("\n  System Info:")
    print("    GET  /model/info               Detailed model information")
    print("    GET  /diagnostics              Complete system diagnostics")
    print("    POST /admin/clear_logs         Clear internal logs")
    print("\n" + "=" * 70)
    print("📖 Full API Docs: http://localhost:8003/docs")
    print("[DBG] Alternative UI: http://localhost:8003/recorder (dataset recording)")
    print("=" * 70)
    print("\n[OK] Starting API server...\n")

    uvicorn.run("app.test_local:app", host="0.0.0.0", port=int(os.getenv("PORT", "8003")), reload=True)