#!/bin/bash
# Script untuk memvalidasi API ECO-AIMS HEI

BASE_URL="http://localhost:5050"

echo "🧪 Testing ECO-AIMS HEI API..."

# Wait for server
echo "⏳ Waiting for server to be ready (this may take time if training)..."
MAX_RETRIES=300
count=0
while ! curl -s "$BASE_URL/api/health" > /dev/null; do
    echo -n "."
    sleep 2
    count=$((count+1))
    if [ $count -ge $MAX_RETRIES ]; then
        echo "\n❌ Server timed out or not running."
        exit 1
    fi
done
echo "\n✅ Server is UP!"

# 1. Health Check
echo "\n[1] Checking Health (/api/health)..."
curl -s -X GET "$BASE_URL/api/health" | grep "status" && echo "✅ OK" || echo "❌ FAILED"

# 2. Status System
echo "\n[2] Checking System Status (/api/status)..."
curl -s -X GET "$BASE_URL/api/status" | grep "timestamp" && echo "✅ OK" || echo "❌ FAILED"

# 3. Forecast Data
echo "\n[3] Checking Forecast (/api/forecast)..."
curl -s -X GET "$BASE_URL/api/forecast" | grep "forecast" && echo "✅ OK" || echo "❌ FAILED"

# 4. Metrics
echo "\n[4] Checking Metrics (/api/metrics)..."
curl -s -X GET "$BASE_URL/api/metrics" | grep "metrics" && echo "✅ OK" || echo "❌ FAILED"

echo "\n--- Test Complete ---"
echo "Note: If endpoints fail, ensure the server has finished initial training and is running."
