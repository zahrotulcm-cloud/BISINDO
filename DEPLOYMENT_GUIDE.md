# 🚀 BISINDO Translator - Deployment Guide

## Struktur Project Production

```
bisindo/
├── app/                           # Backend FastAPI
│   ├── __init__.py
│   ├── auth.py                   # JWT authentication
│   ├── config.py                 # Configuration
│   ├── database.py               # Database setup
│   ├── models.py                 # SQLAlchemy models
│   ├── secure_config.py          # Security settings
│   ├── security_middleware.py    # Security headers
│   ├── routes/                   # API endpoints
│   ├── schemas/                  # Pydantic schemas
│   └── services/                 # Business logic
│       ├── model_loader.py
│       ├── prediction_service.py
│       ├── stability_tracker.py
│       └── websocket_handler.py
├── frontend/                      # Web UI
│   ├── audio-to-sign-final.html  # Main app
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── app.js
│       ├── api-client.js
│       ├── ui-manager.js
│       └── modules/
│           ├── leap-motion.js
│           ├── audio.js
│           ├── word-builder.js
│           └── kamus-zoom.js
├── artifacts/                     # ML Models
│   ├── best_model.onnx           # ONNX model
│   ├── scaler.pkl                # Feature scaler
│   └── label_map.json            # Class mapping
├── data/                          # Dataset
│   ├── dataset_recorded_278_balanced.csv
│   └── KAMUS BISINDO.jpg
├── sign_images/                   # Sign dictionary images
├── .env.production                # Production environment
├── requirements.txt               # Python dependencies
└── .gitignore                     # Git ignore patterns
```

## ✅ Siap untuk Hosting

**File yang DIHAPUS (tidak diperlukan):**
- ❌ `analyze_dataset.py` - Script analysis (dev only)
- ❌ `balance_dataset.py` - Dataset balancing (dev only)
- ❌ `upload_kamus.py` - Manual upload script (dev only)
- ❌ `DEBUG_LETTER_HISTORY.js` - Debug file
- ❌ `frontend/test_*.html` - Test files
- ❌ `frontend/*debug*.html` - Debug pages
- ❌ `frontend/auto-save.html` - Auto-save test
- ❌ `frontend/simple-test.html` - Simple test
- ❌ `frontend/*_debugger.html` - Debugger pages
- ❌ `.git/` - Git folder
- ❌ `venv/` - Virtual environment (recreate saat deploy)
- ❌ `logs/` - Log files (recreate saat runtime)
- ❌ `.env` - Dev environment (gunakan .env.production)
- ❌ `__pycache__/` - Python cache files

## 🔧 Setup Production Environment

### 1. Setup Server Dependencies
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install python3.10 python3-pip mysql-server

# Install Python dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration
```bash
# Copy production environment
cp .env.production .env

# Edit dengan database credentials
nano .env
```

**.env format:**
```
DATABASE_URL=mysql+pymysql://user:password@localhost:3306/bisindo?charset=utf8mb4
ENVIRONMENT=production
DEBUG=false
```

### 3. Database Setup
```bash
# Create database
mysql -u root -p << EOF
CREATE DATABASE bisindo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'bisindo_user'@'localhost' IDENTIFIED BY 'secure_password';
GRANT ALL PRIVILEGES ON bisindo.* TO 'bisindo_user'@'localhost';
FLUSH PRIVILEGES;
EOF

# Run migrations (jika ada)
alembic upgrade head
```

### 4. Run Production Server

**Option 1: Using Uvicorn directly**
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --workers 4
```

**Option 2: Using Gunicorn (recommended)**
```bash
pip install gunicorn

gunicorn -w 4 -k uvicorn.workers.UvicornWorker app:app \
  --bind 0.0.0.0:8000 \
  --workers 4 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile -
```

**Option 3: Using Docker**
```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1
ENV ENVIRONMENT=production

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 5. Nginx Reverse Proxy Configuration

```nginx
server {
    listen 80;
    server_name your-domain.com;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL certificates
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Serve frontend
    location / {
        root /app/frontend;
        try_files $uri $uri/ /audio-to-sign-final.html;
    }

    # Backend API
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket
    location /ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # Static files (optional)
    location /static/ {
        alias /app/frontend/;
        expires 1d;
        add_header Cache-Control "public, immutable";
    }
}
```

### 6. Systemd Service (Optional)

**File: `/etc/systemd/system/bisindo.service`**
```ini
[Unit]
Description=BISINDO Translator API
After=network.target mysql.service

[Service]
Type=notify
User=www-data
WorkingDirectory=/app/bisindo
Environment="PATH=/app/bisindo/venv/bin"
ExecStart=/app/bisindo/venv/bin/gunicorn -w 4 -k uvicorn.workers.UvicornWorker app:app --bind 127.0.0.1:8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Jalankan:**
```bash
sudo systemctl daemon-reload
sudo systemctl start bisindo
sudo systemctl enable bisindo
```

## 📊 Production Checklist

- [ ] Database credentials configured in `.env.production`
- [ ] MySQL database created & user granted permissions
- [ ] ONNX model dan artifacts ter-deploy
- [ ] Static assets (images) ter-deploy
- [ ] SSL certificate ter-setup
- [ ] Nginx reverse proxy ter-configure
- [ ] Environment variables ter-set
- [ ] Logging ter-setup
- [ ] Firewall rules ter-configure
- [ ] Backup strategy ter-plan

## 🔐 Security Best Practices

1. **Always use HTTPS** - Non-negotiable untuk production
2. **Update packages regularly** - `pip install --upgrade pip`
3. **Use environment variables** - Jangan hardcode credentials
4. **Database backups** - Setup regular MySQL backups
5. **Monitor logs** - Setup log monitoring & alerting
6. **Rate limiting** - Implement API rate limiting
7. **CORS configuration** - Restrict allowed origins
8. **API authentication** - Gunakan JWT tokens
9. **Security headers** - Sudah implemented di security_middleware.py
10. **Regular updates** - Keep Python & dependencies updated

## 📈 Performance Tips

- Use production-grade ASGI server (Gunicorn/Uvicorn)
- Enable caching untuk static assets
- Use CDN untuk frontend files (optional)
- Setup connection pooling untuk database
- Monitor memory & CPU usage
- Implement request logging & monitoring
- Use compression (gzip) untuk responses

## 🆘 Troubleshooting

**Model tidak load:**
```bash
# Verify artifacts
ls -la artifacts/
# Check permissions
chmod 644 artifacts/*
```

**Database connection error:**
```bash
# Test MySQL connection
mysql -h localhost -u bisindo_user -p bisindo -e "SELECT 1;"
```

**Port already in use:**
```bash
# Find process using port 8000
lsof -i :8000
# Kill process
kill -9 <PID>
```

**Permission issues:**
```bash
# Fix ownership
sudo chown -R www-data:www-data /app/bisindo
# Fix permissions
sudo chmod -R 755 /app/bisindo
```

---

**Deployment siap! 🎉**
