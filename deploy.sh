#!/bin/bash
set -e

echo "================================================"
echo "EntityHub Deployment Setup Script"
echo "================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# ============================================================
# STEP 1: Update sistem
# ============================================================
echo -e "${YELLOW}[1/10] Updating system packages...${NC}"
sudo apt update
sudo apt upgrade -y
sudo apt install -y curl git build-essential wget

# ============================================================
# STEP 2: Install Node.js 24
# ============================================================
echo -e "${YELLOW}[2/10] Installing Node.js v24...${NC}"
if ! command -v node &> /dev/null; then
    curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
    sudo apt install -y nodejs
else
    echo -e "${GREEN}Node.js already installed: $(node --version)${NC}"
fi

# ============================================================
# STEP 3: Install pnpm
# ============================================================
echo -e "${YELLOW}[3/10] Installing pnpm...${NC}"
if ! command -v pnpm &> /dev/null; then
    npm install -g pnpm@latest
else
    echo -e "${GREEN}pnpm already installed: $(pnpm --version)${NC}"
fi

# ============================================================
# STEP 4: Clone/Pull repository
# ============================================================
echo -e "${YELLOW}[4/10] Setting up repository...${NC}"
REPO_PATH="/home/entityhub"
if [ ! -d "$REPO_PATH" ]; then
    mkdir -p /home
    cd /home
    git clone https://github.com/irwantan/EntityHub-Env.git entityhub
    echo -e "${GREEN}Repository cloned to $REPO_PATH${NC}"
else
    cd "$REPO_PATH"
    git pull origin main
    echo -e "${GREEN}Repository updated${NC}"
fi

cd "$REPO_PATH"

# ============================================================
# STEP 5: Install dependencies
# ============================================================
echo -e "${YELLOW}[5/10] Installing dependencies...${NC}"
pnpm install

# ============================================================
# STEP 6: Build aplikasi
# ============================================================
echo -e "${YELLOW}[6/10] Building application...${NC}"
pnpm run build

# ============================================================
# STEP 7: Setup nginx
# ============================================================
echo -e "${YELLOW}[7/10] Setting up nginx...${NC}"
sudo mkdir -p /etc/nginx/sites-enabled
sudo cp "$REPO_PATH/nginx.conf" /etc/nginx/sites-enabled/entityhub

# Test nginx config
if sudo nginx -t; then
    echo -e "${GREEN}Nginx configuration is valid${NC}"
    sudo systemctl reload nginx
    sudo systemctl enable nginx
else
    echo -e "${RED}Nginx configuration test failed!${NC}"
    exit 1
fi

# ============================================================
# STEP 8: Setup environment variables
# ============================================================
echo -e "${YELLOW}[8/10] Setting up environment variables...${NC}"
if [ ! -f "$REPO_PATH/.env" ]; then
    cat > "$REPO_PATH/.env" << 'ENVEOF'
# Database Configuration
# UPDATE dengan PostgreSQL connection string kamu
DATABASE_URL=postgresql://user:password@localhost:5432/entityhub

# Groq API Configuration
# UPDATE dengan Groq API key dari https://console.groq.com
GROQ_API_KEY=your_groq_api_key_here

# Application Configuration
NODE_ENV=production
PORT=3000
ENVEOF
    echo -e "${YELLOW}Created .env file. Please update DATABASE_URL and GROQ_API_KEY!${NC}"
else
    echo -e "${GREEN}.env already exists${NC}"
fi

# ============================================================
# STEP 9: Install PM2 (process manager)
# ============================================================
echo -e "${YELLOW}[9/10] Installing PM2...${NC}"
if ! command -v pm2 &> /dev/null; then
    npm install -g pm2
else
    echo -e "${GREEN}PM2 already installed${NC}"
fi

# Create PM2 ecosystem file
cat > "$REPO_PATH/ecosystem.config.js" << 'PMEOF'
module.exports = {
  apps: [
    {
      name: 'entityhub-api',
      script: 'pnpm',
      args: '--filter @workspace/api-server run start',
      instances: 1,
      exec_mode: 'fork',
      watch: false,
      max_memory_restart: '500M',
      env: {
        NODE_ENV: 'production',
        PORT: '3000'
      }
    }
  ]
};
PMEOF

echo -e "${GREEN}PM2 ecosystem file created${NC}"

# ============================================================
# STEP 10: Start applications with PM2
# ============================================================
echo -e "${YELLOW}[10/10] Starting applications...${NC}"
cd "$REPO_PATH"
pm2 start ecosystem.config.js
pm2 save
pm2 startup

echo ""
echo -e "${GREEN}================================================${NC}"
echo -e "${GREEN}✅ Setup Complete!${NC}"
echo -e "${GREEN}================================================${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Update .env file with your credentials:"
echo "   nano $REPO_PATH/.env"
echo ""
echo "2. Check application status:"
echo "   pm2 status"
echo "   pm2 logs"
echo ""
echo "3. Access your application:"
echo "   Frontend: http://localhost or http://entityhub.web.id"
echo "   API: http://localhost:3000/api"
echo ""
echo -e "${YELLOW}Useful PM2 commands:${NC}"
echo "  pm2 stop all"
echo "  pm2 restart all"
echo "  pm2 logs"
echo "  pm2 delete all"
echo ""
