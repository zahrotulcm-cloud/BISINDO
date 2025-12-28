# ✅ Production Deployment Checklist

## 📋 Pre-Deployment

- [x] Remove debug files
  - [x] Test HTML files removed
  - [x] Debug JS files removed
  - [x] Dev scripts removed (analyze_dataset.py, balance_dataset.py, upload_kamus.py)
  - [x] __pycache__ directories removed
  - [x] Development .env removed

- [x] Documentation created
  - [x] README.md - Project overview
  - [x] DEPLOYMENT_GUIDE.md - Step-by-step deployment
  - [x] .gitignore - Git ignore patterns

- [x] Project structure cleaned
  - [x] Only production-ready files remain
  - [x] Frontend optimized (single main HTML)
  - [x] Backend fully structured

## 🔧 Deployment Steps

### 1. Server Setup
- [ ] Linux server ready (Ubuntu 20.04+ recommended)
- [ ] Python 3.10+ installed
- [ ] MySQL 5.7+ installed & running
- [ ] Nginx installed (for reverse proxy)
- [ ] SSL certificate obtained (Let's Encrypt)

### 2. Application Setup
```bash
# Navigate to project
cd /opt/bisindo  # or your chosen path

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install production ASGI server
pip install gunicorn
```

- [ ] Virtual environment created
- [ ] Dependencies installed
- [ ] Gunicorn installed

### 3. Database Setup
```bash
# Create database
mysql -u root -p << EOF
CREATE DATABASE bisindo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'bisindo_user'@'localhost' IDENTIFIED BY 'secure_password_here';
GRANT ALL PRIVILEGES ON bisindo.* TO 'bisindo_user'@'localhost';
FLUSH PRIVILEGES;
EOF

# Verify connection
mysql -h localhost -u bisindo_user -p bisindo -e "SELECT 1;"
```

- [ ] Database created
- [ ] Database user created & granted
- [ ] Connection verified

### 4. Environment Configuration
```bash
# Create production environment
cp .env.production .env

# Edit with actual credentials
nano .env
```

Required variables:
```
DATABASE_URL=mysql+pymysql://bisindo_user:PASSWORD@localhost:3306/bisindo?charset=utf8mb4
ENVIRONMENT=production
DEBUG=false
```

- [ ] .env file created with correct credentials
- [ ] Database URL verified
- [ ] All sensitive values set

### 5. Test Application
```bash
# Start in development mode to test
uvicorn app:app --host 0.0.0.0 --port 8000

# In another terminal, test API
curl http://localhost:8000/health
```

Response should be:
```json
{
  "status": "ok",
  "model_loaded": true,
  "scaler_loaded": true,
  "database_connected": true
}
```

- [ ] Application starts without errors
- [ ] Health check returns 200 OK
- [ ] Model loads successfully
- [ ] Database connection successful

### 6. Systemd Service Setup
Create `/etc/systemd/system/bisindo.service`:

```ini
[Unit]
Description=BISINDO Translator API
After=network.target mysql.service

[Service]
Type=notify
User=www-data
WorkingDirectory=/opt/bisindo
Environment="PATH=/opt/bisindo/venv/bin"
ExecStart=/opt/bisindo/venv/bin/gunicorn -w 4 -k uvicorn.workers.UvicornWorker app:app --bind 127.0.0.1:8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl start bisindo
sudo systemctl enable bisindo
sudo systemctl status bisindo
```

- [ ] Systemd service file created
- [ ] Service enabled
- [ ] Service started successfully
- [ ] Service configured to auto-start

### 7. Nginx Reverse Proxy
Create `/etc/nginx/sites-available/bisindo`:

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

    location / {
        root /opt/bisindo/frontend;
        try_files $uri $uri/ /audio-to-sign-final.html;
    }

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

    location /ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/bisindo /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

- [ ] Nginx config created
- [ ] Sites-enabled symlink created
- [ ] Nginx configuration tested
- [ ] Nginx reloaded
- [ ] HTTPS working (test with browser)

### 8. SSL Certificate
```bash
# Using Let's Encrypt (recommended)
sudo apt install certbot python3-certbot-nginx
sudo certbot certonly --nginx -d your-domain.com

# Auto-renewal
sudo systemctl enable certbot.timer
```

- [ ] SSL certificate obtained
- [ ] Auto-renewal enabled
- [ ] HTTPS accessible

### 9. Firewall Configuration
```bash
# UFW (Uncomplicated Firewall)
sudo ufw allow 22/tcp   # SSH
sudo ufw allow 80/tcp   # HTTP
sudo ufw allow 443/tcp  # HTTPS
sudo ufw enable
```

- [ ] Firewall rules configured
- [ ] Only necessary ports open
- [ ] SSH accessible

### 10. Backup & Monitoring
```bash
# Database backup
mysqldump -u bisindo_user -p bisindo > /backups/bisindo_$(date +%Y%m%d).sql

# Log monitoring
tail -f /var/log/bisindo.log
```

- [ ] Backup strategy planned
- [ ] Automatic backups configured
- [ ] Log monitoring setup

## 🔐 Security Verification

- [ ] HTTPS enabled & redirecting HTTP
- [ ] Security headers present (run: curl -I https://your-domain.com)
- [ ] Database user permissions restricted
- [ ] API authentication enabled
- [ ] CORS properly configured
- [ ] No debug mode in production
- [ ] Sensitive files not exposed (.env in .gitignore)
- [ ] Rate limiting implemented (if needed)

## ✅ Testing

### API Tests
```bash
# Health check
curl https://your-domain.com/health

# Prediction test (replace with real features)
curl -X POST https://your-domain.com/api/predict \
  -H "Content-Type: application/json" \
  -d '{"features": [0.1, 0.2, ...]}'  # 278 values needed
```

- [ ] Health endpoint responds
- [ ] Prediction endpoint works
- [ ] WebSocket connections possible
- [ ] Frontend loads correctly
- [ ] Audio-to-sign feature works
- [ ] Sign images load properly

### Performance Tests
```bash
# Response time
time curl https://your-domain.com/health

# Load testing (optional)
ab -n 1000 -c 10 https://your-domain.com/health
```

- [ ] Response time acceptable (<200ms)
- [ ] No errors under load
- [ ] Database connection stable
- [ ] Memory usage normal

## 📊 Monitoring Setup

- [ ] Error logging configured
- [ ] Access logs saved
- [ ] Performance metrics collected
- [ ] Alerts configured (optional)
- [ ] Backup verification scheduled

## 📝 Post-Deployment

- [ ] Document server IP/domain
- [ ] Setup SSH key-based auth
- [ ] Create admin account (if needed)
- [ ] Document database credentials (store securely)
- [ ] Create runbook for common issues
- [ ] Schedule regular updates
- [ ] Monitor first week closely

## 🔄 Maintenance Schedule

- **Daily**: Check logs for errors
- **Weekly**: Database backup verification
- **Monthly**: Security updates
- **Quarterly**: Full system audit

## 🚨 Emergency Contacts

- [ ] Server administrator contact info documented
- [ ] Database admin contact documented
- [ ] On-call rotation established

## ✨ Final Verification

```bash
# Check all services running
systemctl status bisindo
systemctl status mysql
systemctl status nginx

# Check disk space
df -h

# Check memory
free -h

# Check logs
journalctl -u bisindo -n 50
```

- [ ] All services running
- [ ] Disk space sufficient
- [ ] Memory usage normal
- [ ] No error logs

---

## 🎉 Deployment Complete!

Once all checkboxes are ticked, your BISINDO Translator is ready for production!

**Remember:**
- Monitor closely first week
- Keep backups updated
- Apply security patches regularly
- Document any issues & solutions
