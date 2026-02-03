#!/bin/bash

# Legal SaaS Platform Deployment Script

set -e  # Exit on error

echo "🚀 Starting Legal SaaS Platform Deployment..."

# Load environment variables
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Check required environment variables
REQUIRED_VARS=("DATABASE_URL" "SECRET_KEY" "JWT_SECRET_KEY")
for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Error: $var is not set"
        exit 1
    fi
done

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt

# Run database migrations
echo "🗄️ Running database migrations..."
flask db upgrade

# Initialize database if needed
echo "🔧 Initializing database..."
flask init-db

# Generate static files
echo "🏗️ Building static files..."
# Add any static file compilation here

# Set proper permissions
echo "🔐 Setting permissions..."
chmod -R 755 uploads
chmod -R 755 logs

# Start the application
echo "✅ Deployment completed successfully!"
echo ""
echo "📋 Next steps:"
echo "1. Configure Nginx/Apache for reverse proxy"
echo "2. Set up SSL certificates"
echo "3. Configure firewall rules"
echo "4. Set up monitoring and logging"
echo ""
echo "📞 For support, contact: devops@legal-saas.com"