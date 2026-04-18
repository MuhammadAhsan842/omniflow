# 🚀 Production Deployment Guide

**OmniFlow Enterprise Platform - Deployment Instructions**

---

## 📌 Overview

This guide walks you through deploying OmniFlow to production. The platform consists of:
- **Backend API**: FastAPI (Python 3.11+)
- **Frontend**: Next.js 15 (Node.js 18+)
- **Database**: PostgreSQL 15+
- **Cache**: Redis 7+
- **Events**: Kafka 3.5+

---

## 🔍 Pre-Deployment Checklist

### Infrastructure Requirements
- [ ] Production server (Linux recommended)
- [ ] 4+ CPU cores
- [ ] 8GB+ RAM
- [ ] 50GB+ storage
- [ ] Network access to external APIs (BambooHR, QuickBooks, Salesforce, etc.)
- [ ] SSL certificate
- [ ] Domain name

### Services
- [ ] PostgreSQL database
- [ ] Redis instance
- [ ] Kafka cluster (optional, can use in-memory events)
- [ ] Email service (SMTP)
- [ ] CDN for static assets (optional)

### Code Review
- [ ] Backend code reviewed
- [ ] Frontend code reviewed
- [ ] Security scan completed
- [ ] Performance tests passed
- [ ] Load testing completed

---

## 📦 BACKEND DEPLOYMENT

### Step 1: Prepare Server

```bash
# Update system
sudo apt-get update && sudo apt-get upgrade -y

# Install dependencies
sudo apt-get install -y \
    python3.11 \
    python3.11-venv \
    python3-pip \
    postgresql-client \
    redis-tools \
    git \
    curl \
    wget \
    nginx \
    supervisor

# Create app user
sudo useradd -m -s /bin/bash omniflow
sudo su - omniflow
```

### Step 2: Clone & Setup Backend

```bash
# Clone repository
cd ~
git clone https://github.com/yourusername/omniflow.git
cd omniflow/backend

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env with production settings
nano .env
```

### Step 3: Configure Environment

`.env` file (production):
```env
# Application
ENV=production
DEBUG=false
SECRET_KEY=your_secret_key_here_min_32_chars

# Database
DATABASE_URL=postgresql://user:password@db-host:5432/omniflow_prod
SQLALCHEMY_ECHO=false

# Redis
REDIS_URL=redis://cache-host:6379/0

# Kafka
KAFKA_BOOTSTRAP_SERVERS=kafka-host:9092
KAFKA_CONSUMER_GROUP=omniflow-prod

# JWT
JWT_SECRET=your_jwt_secret_key_here
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24
JWT_REFRESH_EXPIRATION_DAYS=30

# Email
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=app_password

# Third-party APIs
BAMBOOHR_API_KEY=xxxxxxxxxxxxx
QUICKBOOKS_CLIENT_ID=xxxxxxxxxxxxx
QUICKBOOKS_CLIENT_SECRET=xxxxxxxxxxxxx
SALESFORCE_CLIENT_ID=xxxxxxxxxxxxx
SALESFORCE_CLIENT_SECRET=xxxxxxxxxxxxx
STRIPE_API_KEY=xxxxxxxxxxxxx
SLACK_BOT_TOKEN=xxxxxxxxxxxxx
GOOGLE_ADS_DEVELOPER_TOKEN=xxxxxxxxxxxxx

# CORS
ALLOWED_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
```

### Step 4: Database Setup

```bash
# Run migrations
alembic upgrade head

# Seed database (optional)
python -m src.db.seed
```

### Step 5: Configure Supervisor

Create `/etc/supervisor/conf.d/omniflow-api.conf`:

```ini
[program:omniflow-api]
directory=/home/omniflow/omniflow/backend
command=/home/omniflow/omniflow/backend/venv/bin/uvicorn \
    src.main:app \
    --host 127.0.0.1 \
    --port 8000 \
    --workers 4 \
    --env-file .env
user=omniflow
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/omniflow/api.log
```

```bash
# Enable and start
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start omniflow-api
```

### Step 6: Configure Nginx

Create `/etc/nginx/sites-available/omniflow-api`:

```nginx
upstream omniflow_api {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name api.yourdomain.com;
    
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    location / {
        return 301 https://$server_name$request_uri;
    }
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;
    
    ssl_certificate /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    
    client_max_body_size 50M;
    
    location / {
        proxy_pass http://omniflow_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
    
    # Cache static files
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
        proxy_pass http://omniflow_api;
        proxy_cache_valid 200 1d;
        expires 1d;
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/omniflow-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### Step 7: SSL Certificate (Let's Encrypt)

```bash
sudo apt-get install -y certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --nginx -d api.yourdomain.com

# Auto-renewal
sudo certbot renew --dry-run
```

---

## 🎨 FRONTEND DEPLOYMENT

### Option 1: Vercel (Recommended)

**Easiest option - automatic deployment**

```bash
cd frontend

# Install Vercel CLI
npm install -g vercel

# Login to Vercel
vercel login

# Deploy
vercel --prod
```

Add environment variables in Vercel dashboard:
```
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
```

### Option 2: Self-Hosted with Nginx

```bash
# Build frontend
cd frontend
npm install
npm run build

# Upload to server
scp -r .next out public package.json package-lock.json omniflow@server:/home/omniflow/frontend/

# On server
cd /home/omniflow/frontend
npm install --production

# Create Supervisor config for Next.js
```

Create `/etc/supervisor/conf.d/omniflow-web.conf`:

```ini
[program:omniflow-web]
directory=/home/omniflow/frontend
command=/usr/bin/node /home/omniflow/frontend/.next/standalone/server.js
environment=NODE_ENV=production,NEXT_PUBLIC_API_URL=https://api.yourdomain.com
user=omniflow
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/omniflow/web.log
```

Create `/etc/nginx/sites-available/omniflow-web`:

```nginx
upstream omniflow_web {
    server 127.0.0.1:3000;
}

server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    location / {
        return 301 https://$server_name$request_uri;
    }
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;
    
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    
    location / {
        proxy_pass http://omniflow_web;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Cache static files
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
            expires 1d;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

### Option 3: Docker Deployment

```dockerfile
# Dockerfile.frontend
FROM node:18-alpine AS builder
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci --frozen-lockfile
COPY frontend . 
RUN npm run build

FROM node:18-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/public ./public

EXPOSE 3000
CMD ["node_modules/.bin/next", "start"]
```

```bash
docker build -f Dockerfile.frontend -t omniflow-frontend:latest .
docker run -d \
    -p 3000:3000 \
    -e NEXT_PUBLIC_API_URL=https://api.yourdomain.com \
    omniflow-frontend:latest
```

---

## 🗄️ DATABASE SETUP

### PostgreSQL Installation

```bash
# Install PostgreSQL
sudo apt-get install -y postgresql-15

# Configure authentication
sudo -u postgres psql << EOF
CREATE USER omniflow_user WITH PASSWORD 'strong_password_here';
CREATE DATABASE omniflow_prod OWNER omniflow_user;
GRANT ALL PRIVILEGES ON DATABASE omniflow_prod TO omniflow_user;
EOF

# Enable remote connections (if needed)
sudo nano /etc/postgresql/15/main/postgresql.conf
# Find: listen_addresses = 'localhost'
# Change to: listen_addresses = '*'

sudo nano /etc/postgresql/15/main/pg_hba.conf
# Add: host    all             all             0.0.0.0/0               md5
```

### Redis Installation

```bash
# Install Redis
sudo apt-get install -y redis-server

# Configure
sudo nano /etc/redis/redis.conf
# Set: requirepass your_redis_password
# Set: bind 0.0.0.0 (if remote access needed)

# Restart
sudo systemctl restart redis-server
```

---

## 📊 Monitoring & Logging

### Log Files

```bash
# Backend logs
tail -f /var/log/omniflow/api.log

# Frontend logs
tail -f /var/log/omniflow/web.log

# Nginx logs
tail -f /var/log/nginx/error.log
tail -f /var/log/nginx/access.log

# Database logs
sudo -u postgres psql -d omniflow_prod -c "SELECT * FROM pg_log_info();"
```

### Health Checks

```bash
# API health
curl https://api.yourdomain.com/health

# Frontend
curl https://yourdomain.com

# Database
psql -U omniflow_user -d omniflow_prod -c "SELECT 1"

# Redis
redis-cli -a your_redis_password ping
```

### Monitoring Tools (Optional)

```bash
# Install Prometheus & Grafana (optional)
sudo apt-get install -y prometheus grafana-server

# Install New Relic Agent (optional)
pip install newrelic
```

---

## 🔐 Security Hardening

### Firewall

```bash
sudo ufw enable
sudo ufw default deny incoming
sudo ufw default allow outgoing

# Allow SSH
sudo ufw allow 22/tcp

# Allow HTTP/HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Verify
sudo ufw status
```

### Fail2Ban (SSH Protection)

```bash
sudo apt-get install -y fail2ban

sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

### API Rate Limiting

Already configured in `src/main.py` with:
```python
from slowapi import Limiter
limiter = Limiter(key_func=get_remote_address)
```

### CORS Configuration

Configured in `src/config.py`:
```python
ALLOWED_ORIGINS = [
    "https://yourdomain.com",
    "https://www.yourdomain.com",
]
```

---

## 🔄 Backup & Recovery

### Database Backups

```bash
# Daily backup script
cat > /home/omniflow/backup-db.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/home/omniflow/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
pg_dump -U omniflow_user omniflow_prod > \
    $BACKUP_DIR/omniflow_prod_$TIMESTAMP.sql
gzip $BACKUP_DIR/omniflow_prod_$TIMESTAMP.sql
EOF

chmod +x /home/omniflow/backup-db.sh

# Add to crontab
crontab -e
# Add: 0 2 * * * /home/omniflow/backup-db.sh
```

### Restore from Backup

```bash
gunzip backup_file.sql.gz
psql -U omniflow_user omniflow_prod < backup_file.sql
```

---

## 📈 Performance Optimization

### Backend Optimization

```python
# In src/config.py
# - Enable SQLAlchemy connection pooling
# - Set proper timeouts
# - Configure Kafka batch sizes
# - Enable Redis caching
```

### Frontend Optimization

Already optimized:
- ✅ Image optimization (Next.js)
- ✅ Code splitting
- ✅ CSS minification
- ✅ JS minification
- ✅ Static asset caching

### Database Optimization

```bash
# Create indexes
psql -U omniflow_user -d omniflow_prod << EOF
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_workflows_status ON workflows(status);
CREATE INDEX idx_events_created_at ON events(created_at);
EOF

# Analyze
ANALYZE;
```

---

## ✅ Post-Deployment Verification

```bash
# 1. Backend is running
curl -H "Authorization: Bearer YOUR_TOKEN" \
    https://api.yourdomain.com/api/v1/auth/me

# 2. Frontend is accessible
curl https://yourdomain.com | grep "<!DOCTYPE"

# 3. Database is connected
curl -H "Authorization: Bearer YOUR_TOKEN" \
    https://api.yourdomain.com/api/v1/dashboard/metrics

# 4. Integrations are working
# Check each integration in admin panel

# 5. Emails are sending
# Send test email from admin panel

# 6. Performance is acceptable
ab -n 1000 -c 10 https://api.yourdomain.com/api/v1/health
```

---

## 🆘 Troubleshooting

### Backend Won't Start
```bash
# Check logs
sudo supervisorctl tail -f omniflow-api

# Check dependencies
source venv/bin/activate
pip check

# Test database connection
python -c "from src.db.base import engine; engine.connect()"
```

### Frontend 404 Errors
```bash
# Check build
npm run build

# Verify .next directory exists
ls -la .next/

# Check Nginx configuration
sudo nginx -t
```

### Database Connection Issues
```bash
# Test connection
psql -h localhost -U omniflow_user -d omniflow_prod

# Check credentials in .env
grep DATABASE_URL .env

# Check if PostgreSQL is running
sudo systemctl status postgresql
```

### API Timeouts
```bash
# Check backend status
sudo supervisorctl status omniflow-api

# Check Nginx upstream
curl http://127.0.0.1:8000/health

# Check database load
psql -U omniflow_user -d omniflow_prod -c "SELECT count(*) FROM pg_stat_activity;"
```

---

## 📞 Support & Maintenance

### Regular Tasks
- [ ] Monitor logs daily
- [ ] Check backup completion
- [ ] Verify health checks
- [ ] Update dependencies monthly
- [ ] Review security patches
- [ ] Optimize database indexes
- [ ] Clean old logs

### Update Process
```bash
# Backend
cd backend
git pull
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
sudo supervisorctl restart omniflow-api

# Frontend
cd frontend
git pull
npm install
npm run build
sudo supervisorctl restart omniflow-web
```

---

## 🎊 Deployment Complete!

Your OmniFlow platform is now live in production!

### Quick Status Check
```bash
# All services running
sudo supervisorctl status

# Logs healthy
tail /var/log/omniflow/*.log

# Nginx working
sudo systemctl status nginx

# Database connected
psql -U omniflow_user -d omniflow_prod -c "SELECT version();"
```

### Next Steps
1. ✅ Test all features
2. ✅ Monitor performance
3. ✅ Set up monitoring alerts
4. ✅ Train team members
5. ✅ Plan for scaling

---

**Deployment Date:** [Your Date]  
**Version:** 1.0.0  
**Status:** 🟢 Production Ready

For updates and maintenance docs, see [GETTING_STARTED.md](./GETTING_STARTED.md)
