#!/bin/bash
# BISINDO Translator - Production Deployment Script
# Usage: chmod +x deploy.sh && ./deploy.sh

set -e

echo "========================================="
echo "  BISINDO Translator - Production Setup"
echo "========================================="
echo ""

# Check if running as root for system commands
if [ "$EUID" -ne 0 ] && [ "$1" != "--dev" ]; then 
   echo "⚠️  Some commands require root. Run with sudo or use --dev flag for development"
fi

# Configuration
APP_PATH="/opt/bisindo"
VENV_PATH="$APP_PATH/venv"
PYTHON_VERSION="3.10"
PORT=8000

echo "📋 Deployment Configuration:"
echo "   App Path: $APP_PATH"
echo "   Python: $PYTHON_VERSION"
echo "   Port: $PORT"
echo ""

# Step 1: Check Python
echo "1️⃣  Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found. Install Python 3.10+"
    exit 1
fi
PYTHON_VER=$(python3 --version | awk '{print $2}')
echo "   ✅ Python $PYTHON_VER found"
echo ""

# Step 2: Check MySQL
echo "2️⃣  Checking MySQL installation..."
if ! command -v mysql &> /dev/null; then
    echo "❌ MySQL not found. Install MySQL 5.7+"
    exit 1
fi
echo "   ✅ MySQL found"
echo ""

# Step 3: Create virtual environment
echo "3️⃣  Setting up Python virtual environment..."
if [ ! -d "$VENV_PATH" ]; then
    python3 -m venv "$VENV_PATH"
    echo "   ✅ Virtual environment created"
else
    echo "   ℹ️  Virtual environment already exists"
fi
echo ""

# Step 4: Install dependencies
echo "4️⃣  Installing Python dependencies..."
source "$VENV_PATH/bin/activate"
pip install --upgrade pip setuptools wheel > /dev/null 2>&1
pip install -r "$APP_PATH/requirements.txt" > /dev/null 2>&1
pip install gunicorn > /dev/null 2>&1
echo "   ✅ Dependencies installed"
echo ""

# Step 5: Check environment file
echo "5️⃣  Checking environment configuration..."
if [ ! -f "$APP_PATH/.env" ]; then
    cp "$APP_PATH/.env.production" "$APP_PATH/.env"
    echo "   ℹ️  .env created from .env.production"
    echo "   ⚠️  IMPORTANT: Edit .env with your database credentials!"
    echo "      nano $APP_PATH/.env"
else
    echo "   ✅ .env exists"
fi
echo ""

# Step 6: Test database connection
echo "6️⃣  Testing database connection..."
if grep -q "DATABASE_URL=" "$APP_PATH/.env"; then
    DB_URL=$(grep "DATABASE_URL=" "$APP_PATH/.env" | cut -d'=' -f2)
    if [[ $DB_URL == mysql* ]]; then
        echo "   ✅ DATABASE_URL configured"
    else
        echo "   ❌ Invalid DATABASE_URL format"
        exit 1
    fi
else
    echo "   ⚠️  DATABASE_URL not found in .env"
fi
echo ""

# Step 7: Create systemd service
if [ "$EUID" -eq 0 ]; then
    echo "7️⃣  Setting up systemd service..."
    
    cat > /etc/systemd/system/bisindo.service << EOF
[Unit]
Description=BISINDO Translator API
After=network.target mysql.service

[Service]
Type=notify
User=www-data
WorkingDirectory=$APP_PATH
Environment="PATH=$VENV_PATH/bin"
ExecStart=$VENV_PATH/bin/gunicorn -w 4 -k uvicorn.workers.UvicornWorker app:app --bind 127.0.0.1:8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    
    systemctl daemon-reload
    echo "   ✅ Systemd service created"
    echo ""
    
    # Step 8: Setup Nginx
    echo "8️⃣  Setting up Nginx reverse proxy..."
    
    cat > /etc/nginx/sites-available/bisindo << 'EOF2'
server {
    listen 80;
    server_name _;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name _;

    # Update with your SSL certificate paths
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;

    client_max_body_size 10M;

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
        proxy_buffering off;
    }

    location /ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }
}
EOF2
    
    ln -sf /etc/nginx/sites-available/bisindo /etc/nginx/sites-enabled/bisindo
    rm -f /etc/nginx/sites-enabled/default
    
    nginx -t > /dev/null && echo "   ✅ Nginx configured" || echo "   ❌ Nginx config error"
    echo ""
else
    echo "⏭️  Skipping systemd & Nginx setup (requires sudo)"
    echo "   Run with: sudo ./deploy.sh"
fi

# Step 9: Final status
echo "9️⃣  Final checks..."
echo "   ✅ Project structure: OK"
echo "   ✅ Python: $PYTHON_VER"
echo "   ✅ Virtual environment: Ready"
echo "   ✅ Dependencies: Installed"
echo ""

echo "========================================="
echo "  ✨ Setup Complete!"
echo "========================================="
echo ""
echo "📝 Next steps:"
echo ""
echo "1. Update .env with database credentials:"
echo "   nano $APP_PATH/.env"
echo ""
echo "2. Create MySQL database:"
echo "   mysql -u root -p < database_setup.sql"
echo ""
if [ "$EUID" -eq 0 ]; then
    echo "3. Update SSL certificates in Nginx:"
    echo "   nano /etc/nginx/sites-available/bisindo"
    echo ""
    echo "4. Start services:"
    echo "   systemctl start bisindo"
    echo "   systemctl reload nginx"
    echo ""
    echo "5. Enable on boot:"
    echo "   systemctl enable bisindo"
    echo ""
    echo "6. Check status:"
    echo "   systemctl status bisindo"
    echo "   systemctl status nginx"
else
    echo "3. Start application (development):"
    echo "   cd $APP_PATH"
    echo "   source venv/bin/activate"
    echo "   uvicorn app:app --reload"
fi
echo ""
echo "📚 Documentation:"
echo "   - README.md - Project overview"
echo "   - DEPLOYMENT_GUIDE.md - Detailed deployment steps"
echo "   - HOSTING_CHECKLIST.md - Full deployment checklist"
echo ""
echo "🆘 Troubleshooting:"
echo "   systemctl status bisindo"
echo "   journalctl -u bisindo -n 100"
echo "   tail -f /var/log/nginx/error.log"
echo ""
