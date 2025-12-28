"""
Model Loader Service - ONNX Model & Scaler Loading
"""
import onnxruntime as ort
import joblib
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class ModelLoader:
    """Handles ONNX model and scaler loading."""
    
    def __init__(self, artifacts_dir: Path):
        self.artifacts_dir = Path(artifacts_dir)
        self.session: Optional[ort.InferenceSession] = None
        self.scaler = None
        self.label_map: Optional[Dict[int, str]] = None
    
    def load_all(self) -> Tuple[bool, str]:
        """
        Load ONNX model, scaler, and label map.
        
        Returns:
            (success: bool, message: str)
        """
        model_path = self.artifacts_dir / "best_model.onnx"
        scaler_path = self.artifacts_dir / "scaler.pkl"
        label_map_path = self.artifacts_dir / "label_map.json"
        
        all_loaded = True
        
        try:
            # Load ONNX model
            if model_path.exists():
                self.session = ort.InferenceSession(str(model_path), providers=['CPUExecutionProvider'])
                inp = self.session.get_inputs()[0]
                logger.info("[OK] Model loaded: %s", model_path.name)
                logger.info("   Input name: %s", inp.name)
                logger.info("   Input shape: %s", inp.shape)
                logger.info("   Input type: %s", inp.type)
            else:
                self.session = None
                all_loaded = False
                logger.error("[ERROR] Model not found: %s", model_path)
            
            # Load scaler
            if scaler_path.exists():
                self.scaler = joblib.load(scaler_path)
                logger.info("[OK] Scaler loaded: %s", scaler_path.name)
                if hasattr(self.scaler, 'n_features_in_'):
                    nfeat = getattr(self.scaler, 'n_features_in_', None)
                    logger.info("   Scaler expects: %s features", nfeat)
                    if nfeat is not None and nfeat != 278:
                        logger.warning("[WARN] Scaler trained on %s features, expecting 278!", nfeat)
            else:
                self.scaler = None
                all_loaded = False
                logger.error("[ERROR] Scaler not found: %s", scaler_path)
            
            # Load label map
            if label_map_path.exists():
                with open(label_map_path, "r") as f:
                    self.label_map = {int(k): v for k, v in json.load(f).items()}
                logger.info("[OK] Label map loaded (%d classes)", len(self.label_map))
                logger.info("   Classes: %s", list(self.label_map.values()))
            else:
                self.label_map = None
                all_loaded = False
                logger.error("[ERROR] Label map not found: %s", label_map_path)
            
            if all_loaded:
                logger.info("[LOADED] All artifacts loaded successfully!")
                logger.info("[INFO] Expected Input: 278 features per sample")
                return True, "All artifacts loaded successfully"
            else:
                logger.warning("[INCOMPLETE] Artifacts incomplete. Prediction endpoints will return 503 until resolved.")
                return False, "Some artifacts are missing"
        
        except Exception as e:
            self.session, self.scaler, self.label_map = None, None, None
            logger.exception("❌ Unexpected error while loading artifacts: %s", e)
            return False, f"Error loading artifacts: {str(e)}"
    
    def is_ready(self) -> bool:
        """Check if all models are loaded."""
        return self.session is not None and self.scaler is not None and self.label_map is not None
    
    def get_session(self) -> Optional[ort.InferenceSession]:
        """Get ONNX session."""
        return self.session
    
    def get_scaler(self):
        """Get scaler."""
        return self.scaler
    
    def get_label_map(self) -> Optional[Dict[int, str]]:
        """Get label map."""
        return self.label_map
