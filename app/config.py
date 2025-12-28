from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    # App settings
    app_name: str = "BISINDO API"
    app_version: str = "1.0.0"
    debug: bool = True
    
    # Paths
    artifacts_dir: Path = Path("artifacts")
    model_path: Path = artifacts_dir / "mlp_model.onnx"
    scaler_path: Path = artifacts_dir / "scaler.pkl"
    label_map_path: Path = artifacts_dir / "label_map.json"
    
    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    
    # CORS settings
    allowed_origins: list = ["*"]
    
    # Model settings
    num_features: int = 278
    num_classes: int = 26
    
    class Config:
        env_file = ".env"

settings = Settings()