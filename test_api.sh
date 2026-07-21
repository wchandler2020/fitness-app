#!/usr/bin/env bash
#
# End-to-end smoke test for the fitness app backend.
# Requires: curl, jq (brew install jq if you don't have it)
#
# Usage:
#   chmod +x test_api.sh
#   ./test_api.sh /path/to/a/food/photo.jpg
#
# Run this against your local dev server (python manage.py runserver).

set -e  # stop on first failure so you know exactly which step broke

BASE_URL="http://localhost:8000/api/v1"
PHOTO_PATH="${1:-}"

# Unique username/email each run so re-running doesn't collide with
# "user already exists" validation errors.
STAMP=$(date +%s)
USERNAME="testuser_${STAMP}"
EMAIL="testuser_${STAMP}@example.com"
PASSWORD="TestPass123!aB"

echo "=== 1. Register ==="
REGISTER_RESPONSE=$(curl -s -X POST "$BASE_URL/auth/register/" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$USERNAME\",\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\",\"password_confirm\":\"$PASSWORD\"}")
echo "$REGISTER_RESPONSE" | jq .

echo -e "\n=== 2. Login with EMAIL ==="
LOGIN_RESPONSE=$(curl -s -X POST "$BASE_URL/auth/login/" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$EMAIL\",\"password\":\"$PASSWORD\"}")
echo "$LOGIN_RESPONSE" | jq .
ACCESS_TOKEN=$(echo "$LOGIN_RESPONSE" | jq -r .access)

if [ "$ACCESS_TOKEN" == "null" ] || [ -z "$ACCESS_TOKEN" ]; then
  echo "FAILED: no access token returned from email login. Stopping."
  exit 1
fi

echo -e "\n=== 3. Login with USERNAME (confirming both work) ==="
curl -s -X POST "$BASE_URL/auth/login/" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" | jq .

echo -e "\n=== 4. GET /me/ ==="
curl -s -X GET "$BASE_URL/auth/me/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq .

echo -e "\n=== 5. PATCH /me/ (set profile fields) ==="
curl -s -X PATCH "$BASE_URL/auth/me/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"height_cm": 180, "weight_kg": 79.5, "daily_calorie_target": 2400}' | jq .

echo -e "\n=== 6. Create a workout (with nested track) ==="
WORKOUT_RESPONSE=$(curl -s -X POST "$BASE_URL/workouts/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "activity_type": "running",
    "total_duration_seconds": 1800,
    "total_distance_meters": 5000,
    "started_at": "2026-07-19T08:00:00Z",
    "track": {
      "gps_coordinates": [
        {"lat": 32.7767, "lng": -96.7970, "timestamp": "2026-07-19T08:00:01Z"},
        {"lat": 32.7768, "lng": -96.7971, "timestamp": "2026-07-19T08:00:02Z"}
      ],
      "heart_rate_series": [110, 118, 125]
    }
  }')
echo "$WORKOUT_RESPONSE" | jq .
WORKOUT_ID=$(echo "$WORKOUT_RESPONSE" | jq -r .id)

echo -e "\n=== 7. List workouts (confirm it's there, scoped to this user) ==="
curl -s -X GET "$BASE_URL/workouts/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq .

echo -e "\n=== 8. Get single workout by ID, confirm track data round-tripped ==="
curl -s -X GET "$BASE_URL/workouts/$WORKOUT_ID/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq .

echo -e "\n=== 9. Reject an out-of-range GPS point (should 400) ==="
curl -s -X POST "$BASE_URL/workouts/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "activity_type": "running",
    "total_duration_seconds": 600,
    "started_at": "2026-07-19T09:00:00Z",
    "track": {"gps_coordinates": [{"lat": 999, "lng": -96.7970, "timestamp": "2026-07-19T09:00:01Z"}], "heart_rate_series": []}
  }' | jq .

echo -e "\n=== 10. Manual nutrition log ==="
curl -s -X POST "$BASE_URL/nutrition/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Chicken bowl with rice and avocado",
    "meal_type": "lunch",
    "calories": 650,
    "protein_g": 45,
    "carbs_g": 60,
    "fat_g": 20,
    "logged_at": "2026-07-19T12:30:00Z"
  }' | jq .

echo -e "\n=== 11. Confirm client cannot set source/ai_confidence via manual endpoint ==="
curl -s -X POST "$BASE_URL/nutrition/" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Trying to fake an AI entry",
    "meal_type": "snack",
    "source": "ai_photo",
    "ai_confidence": 0.99,
    "logged_at": "2026-07-19T15:00:00Z"
  }' | jq '{source, ai_confidence}'
echo "  ^ source should be \"manual\" and ai_confidence should be null, regardless of what was sent"

if [ -n "$PHOTO_PATH" ] && [ -f "$PHOTO_PATH" ]; then
  echo -e "\n=== 12. AI nutrition photo analysis ==="
  curl -s -X POST "$BASE_URL/nutrition/analyze/" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -F "photo=@${PHOTO_PATH}" \
    -F "meal_type=dinner" | jq .
else
  echo -e "\n=== 12. Skipped AI photo analysis (no photo path given) ==="
  echo "  Re-run as: ./test_api.sh /path/to/photo.jpg  to test this step"
fi

echo -e "\n=== Done ==="