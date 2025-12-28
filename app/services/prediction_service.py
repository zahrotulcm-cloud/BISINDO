"""
Prediction Service - ONNX Model Inference
"""
import numpy as np
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


class PredictionService:
    """Handles model prediction and inference."""
    
    def __init__(self, model_loader):
        """
        Initialize prediction service with ModelLoader.
        
        Args:
            model_loader: ModelLoader instance with loaded artifacts
        """
        self.model_loader = model_loader
    
    @property
    def session(self):
        """Get ONNX session from model loader."""
        return self.model_loader.get_session()
    
    @property
    def scaler(self):
        """Get scaler from model loader."""
        return self.model_loader.get_scaler()
    
    @property
    def label_map(self):
        """Get label map from model loader."""
        return self.model_loader.get_label_map()

    
    def predict(self, features: List[float]) -> Dict[str, Any]:
        """
        Predict sign letter from features.
        
        Args:
            features: List of 278 float features
        
        Returns:
            {
                "predicted_letter": str,
                "confidence": float,
                "confidence_percentage": float,
                "top5_predictions": [{"letter": str, "prob": float}, ...]
            }
        """
        try:
            # Convert to numpy array
            X = np.array(features, dtype=np.float32).reshape(1, -1)
            
            # Scale features
            X_scaled = self.scaler.transform(X)
            
            # Get input/output names
            input_name = self.session.get_inputs()[0].name
            output_name = self.session.get_outputs()[0].name
            
            # Run inference
            raw_output = self.session.run([output_name], {input_name: X_scaled})[0]
            
            # Apply softmax
            logits = raw_output[0]
            probs = self._softmax(logits)
            
            # Get top prediction
            pred_class = int(np.argmax(probs))
            pred_confidence = float(probs[pred_class])
            pred_letter = self.label_map.get(pred_class, "UNKNOWN")
            
            # Get top 5
            top5_indices = np.argsort(probs)[::-1][:5]
            top5_predictions = [
                {
                    "letter": self.label_map.get(int(idx), "UNKNOWN"),
                    "prob": float(probs[idx])
                }
                for idx in top5_indices
            ]
            
            return {
                "predicted_letter": pred_letter,
                "confidence": pred_confidence,
                "confidence_percentage": pred_confidence * 100,
                "top5_predictions": top5_predictions
            }
        
        except Exception as e:
            logger.error(f"Prediction error: {e}")
            raise
    
    def predict_batch(self, features_list: List[List[float]]) -> Dict[str, Any]:
        """
        Predict multiple samples.
        
        Args:
            features_list: List of feature lists
        
        Returns:
            {
                "predictions": [{...}, ...],
                "total_samples": int
            }
        """
        try:
            # Convert to numpy array
            X = np.array(features_list, dtype=np.float32)
            
            # Scale features
            X_scaled = self.scaler.transform(X)
            
            # Get input/output names
            input_name = self.session.get_inputs()[0].name
            output_name = self.session.get_outputs()[0].name
            
            # Run inference
            raw_output = self.session.run([output_name], {input_name: X_scaled})[0]
            
            # Process results
            predictions = []
            for logits in raw_output:
                probs = self._softmax(logits.reshape(1, -1))[0]
                
                pred_class = int(np.argmax(probs))
                pred_confidence = float(probs[pred_class])
                pred_letter = self.label_map.get(pred_class, "UNKNOWN")
                
                top5_indices = np.argsort(probs)[::-1][:5]
                top5_predictions = [
                    {
                        "letter": self.label_map.get(int(idx), "UNKNOWN"),
                        "prob": float(probs[idx])
                    }
                    for idx in top5_indices
                ]
                
                predictions.append({
                    "predicted_letter": pred_letter,
                    "confidence": pred_confidence,
                    "confidence_percentage": pred_confidence * 100,
                    "top5_predictions": top5_predictions
                })
            
            return {
                "predictions": predictions,
                "total_samples": len(features_list)
            }
        
        except Exception as e:
            logger.error(f"Batch prediction error: {e}")
            raise
    
    @staticmethod
    def _softmax(arr: np.ndarray) -> np.ndarray:
        """Numerically stable softmax."""
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        z = arr - np.max(arr, axis=1, keepdims=True)
        exp_z = np.exp(z)
        sm = exp_z / np.sum(exp_z, axis=1, keepdims=True)
        return sm[0] if sm.shape[0] == 1 else sm
