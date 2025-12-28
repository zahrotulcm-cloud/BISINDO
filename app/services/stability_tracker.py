"""
Stability Tracker Service - Auto-Save Dataset Stability Detection
"""
import time
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class PredictionStabilityTracker:
    """
    Track prediction stability untuk auto-save.
    Menyimpan dataset hanya jika output tetap sama selama 4 detik.
    """
    def __init__(self, stability_threshold: float = 4.0):
        self.stability_threshold = stability_threshold  # seconds
        self.last_prediction = None
        self.first_occurrence_time = None
        self.client_trackers: Dict[str, dict] = {}
    
    def update(self, client_id: str, predicted_letter: str, confidence: float) -> Dict[str, Any]:
        """
        Update prediction tracking untuk client.
        
        Args:
            client_id: Unique client identifier
            predicted_letter: Current prediction
            confidence: Confidence score
        
        Return:
            {
                "is_stable": bool,
                "predicted_letter": str,
                "confidence": float,
                "stable_duration": float,
                "message": str,
                "status": str,
                "progress": int (0-100)
            }
        """
        current_time = time.time()
        
        # Initialize tracker untuk client jika belum ada
        if client_id not in self.client_trackers:
            self.client_trackers[client_id] = {
                "last_prediction": None,
                "first_occurrence_time": None,
                "stable_count": 0
            }
        
        tracker = self.client_trackers[client_id]
        
        # Jika prediksi berubah, reset
        if tracker["last_prediction"] != predicted_letter:
            tracker["last_prediction"] = predicted_letter
            tracker["first_occurrence_time"] = current_time
            tracker["stable_count"] = 1
            
            return {
                "is_stable": False,
                "predicted_letter": predicted_letter,
                "confidence": confidence,
                "stable_duration": 0.0,
                "message": f"New prediction: {predicted_letter}. Waiting for stability...",
                "status": "detecting",
                "progress": 0
            }
        
        # Prediksi sama, hitung durasi
        stable_duration = current_time - tracker["first_occurrence_time"]
        tracker["stable_count"] += 1
        
        # Check apakah sudah stable
        is_stable = stable_duration >= self.stability_threshold
        
        return {
            "is_stable": is_stable,
            "predicted_letter": predicted_letter,
            "confidence": confidence,
            "stable_duration": stable_duration,
            "message": f"{predicted_letter} - {stable_duration:.1f}s / {self.stability_threshold}s" if not is_stable 
                      else f"STABLE! {predicted_letter} (ready to save)",
            "status": "stable" if is_stable else "detecting",
            "progress": min(100, int((stable_duration / self.stability_threshold) * 100))
        }
    
    def reset_client(self, client_id: str):
        """Reset tracker untuk specific client."""
        if client_id in self.client_trackers:
            self.client_trackers[client_id] = {
                "last_prediction": None,
                "first_occurrence_time": None,
                "stable_count": 0
            }
