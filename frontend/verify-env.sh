#!/bin/sh
# Helper script to verify environment variables are loaded correctly
# This can be run inside the container for debugging

echo "=========================================="
echo "Environment Variables Check"
echo "=========================================="
echo "VITE_API_BASE_URL: ${VITE_API_BASE_URL:-NOT SET}"
echo "VITE_APP_ENV: ${VITE_APP_ENV:-NOT SET}"
echo ""
echo "=========================================="
echo "Config.js File Check"
echo "=========================================="
if [ -f "/usr/share/nginx/html/config.js" ]; then
    echo "Config.js exists: YES"
    echo "Contents:"
    cat /usr/share/nginx/html/config.js
else
    echo "Config.js exists: NO"
fi
echo ""
echo "=========================================="
echo "Nginx Status"
echo "=========================================="
nginx -t 2>&1 || echo "Nginx config check failed"






