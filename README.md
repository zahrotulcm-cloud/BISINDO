# 🤟 BISINDO Translator

**Aplikasi web untuk menerjemahkan gesture tangan menjadi huruf dan sebaliknya menggunakan BISINDO (Indonesian Sign Language).**

## 🎯 Fitur Utama

- **Sign-to-Audio**: Deteksi gesture tangan via Leap Motion → Prediksi huruf → Text-to-Speech
- **Audio-to-Sign**: Speech Recognition → Tampilkan sign language dari Kamus BISINDO
- **Real-time Prediction**: Inference ONNX model dengan 278 features
- **Database Integration**: Menyimpan predictions & feedback untuk model improvement
- **WebSocket Support**: Real-time updates untuk multiple clients
- **Security**: JWT authentication, API keys, security headers

## 📋 Requirements

- **Python 3.10+**
- **MySQL 5.7+**
- **ONNX Runtime**
- **Modern web browser** dengan Web Speech API support (Chrome, Edge, Safari)
- *(Optional) Leap Motion Controller* untuk sign-to-audio

## 🚀 Quick Start

### 1. Setup Environment

```bash
# Clone repository
git clone <repo-url>
cd bisindo

# Create Python virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# atau
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Database

```bash
# Copy .env.production ke .env
cp .env.production .env

# Edit .env dengan credentials MySQL Anda
nano .env
```

**Expected .env:**
```
DATABASE_URL=mysql+pymysql://username:password@localhost:3306/bisindo?charset=utf8mb4
ENVIRONMENT=production
DEBUG=false
```

### 3. Create Database

```bash
mysql -u root -p << EOF
CREATE DATABASE bisindo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'bisindo_user'@'localhost' IDENTIFIED BY 'your_secure_password';
GRANT ALL PRIVILEGES ON bisindo.* TO 'bisindo_user'@'localhost';
FLUSH PRIVILEGES;
EOF
```

### 4. Run Application

**Development:**
```bash
uvicorn app:app --reload
# Akses: http://localhost:8000/frontend/audio-to-sign-final.html
```

**Production:**
```bash
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app:app \
  --bind 0.0.0.0:8000 \
  --workers 4 \
  --timeout 60
```

Lihat [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) untuk konfigurasi production lengkap.

## 📁 Project Structure

```
bisindo/
├── app/                    # FastAPI backend
│   ├── routes/            # API endpoints
│   ├── schemas/           # Pydantic models
│   ├── services/          # Business logic
│   ├── auth.py            # JWT authentication
│   ├── config.py          # Configuration
│   ├── database.py        # Database setup
│   ├── models.py          # SQLAlchemy ORM
│   └── security_middleware.py
├── frontend/              # Web UI
│   ├── audio-to-sign-final.html  # Main application
│   ├── css/
│   ├── js/
│   └── js/modules/
├── artifacts/             # ML Models
│   ├── best_model.onnx    # ONNX model
│   ├── scaler.pkl         # Feature scaler
│   └── label_map.json     # Class mapping
├── data/                  # Training dataset
├── sign_images/           # Sign dictionary images
├── requirements.txt       # Python dependencies
└── .env.production        # Production environment template
```

## 🔌 API Endpoints

### Health Check
```
GET /health
```
Response:
```json
{
  "status": "ok",
  "model_loaded": true,
  "scaler_loaded": true,
  "database_connected": true
}
```

### Prediction
```
POST /predict
Content-Type: application/json

{
  "features": [0.123, 0.456, ...] // 278 float values
}
```
Response:
```json
{
  "predicted_letter": "A",
  "confidence": 0.95,
  "confidence_percentage": 95.0,
  "top5_predictions": [
    {"letter": "A", "prob": 0.95},
    {"letter": "B", "prob": 0.03},
    ...
  ]
}
```

### WebSocket
```
WebSocket /ws
```
Subscribe untuk real-time predictions.

## 🔐 Security

- **JWT Tokens** untuk authentication
- **API Keys** untuk rate limiting
- **Security Headers** (CSP, X-Frame-Options, HSTS, dll)
- **HTTPS** di production
- **CORS** configuration
- **Database encryption** via SSL

## 🎓 Model Information

- **Input**: 278 features (normalized via StandardScaler)
- **Output**: 26 classes (A-Z)
- **Format**: ONNX (cross-platform)
- **Inference Speed**: ~10-50ms per sample
- **Accuracy**: [Your accuracy here]

## 📊 Performance

- Single prediction: ~20ms
- Batch predictions: ~5ms per sample
- WebSocket latency: <100ms
- Database query: ~10-50ms

## 🔧 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | - | MySQL connection string (required) |
| `ENVIRONMENT` | `development` | `development` atau `production` |
| `DEBUG` | `true` | Enable debug mode |
| `PORT` | `8000` | Server port |
| `WORKERS` | `1` | Number of workers |

## 📚 Database Schema

### Tables
- **dataset** - Gesture samples (278 features)
- **predictions** - Model predictions
- **feedback** - User feedback
- **sign_assets** - Sign dictionary images

Lihat [app/models.py](app/models.py) untuk schema lengkap.

## 🆘 Troubleshooting

**Model tidak load:**
```bash
ls -la artifacts/
# Verify best_model.onnx, scaler.pkl, label_map.json ada
```

**Database connection error:**
```bash
mysql -h localhost -u bisindo_user -p bisindo -e "SELECT 1;"
```

**Port sudah digunakan:**
```bash
lsof -i :8000
kill -9 <PID>
```

**Leap Motion tidak terdeteksi:**
- Pastikan Leap Motion Controller connected
- Check console di test_leap.html
- Verify port 6437 accessible

## 📖 Documentation

- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - Setup production
- [app/models.py](app/models.py) - Database models
- [app/services/](app/services/) - Service layers
- [frontend/js/](frontend/js/) - Frontend modules

## 👨‍💻 Development

### Adding Routes
1. Create endpoint di `app/routes/`
2. Import di `app/__init__.py`
3. Test via `curl` atau Postman

### Adding Frontend Features
1. Create module di `frontend/js/modules/`
2. Initialize di `app.js`
3. Test di `audio-to-sign-final.html`

### Training New Model
1. Prepare dataset (278 features)
2. Train model (save as ONNX)
3. Export scaler (joblib pkl)
4. Update `artifacts/` folder
5. Restart server

## 📝 License

[Your License Here]

## 📧 Contact

[Your Contact Info]

---

**Dibuat dengan ❤️ untuk BISINDO**
