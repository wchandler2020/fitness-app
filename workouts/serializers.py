"""
workouts/serializers.py
"""

from rest_framework import serializers

from .models import NutritionLog, WorkoutSummary, WorkoutTrack


class WorkoutTrackSerializer(serializers.ModelSerializer):
    # At 1 sample/sec, a 6-hour ultra caps out around 21,600 points.
    # 25,000 gives headroom without allowing an unbounded payload.
    MAX_POINTS = 25_000

    class Meta:
        model = WorkoutTrack
        fields = ["gps_coordinates", "heart_rate_series"]

    def validate_gps_coordinates(self, value):
        if len(value) > self.MAX_POINTS:
            raise serializers.ValidationError(
                f"gps_coordinates cannot exceed {self.MAX_POINTS} points."
            )
        for point in value:
            if not isinstance(point, dict) or not {"lat", "lng", "timestamp"} <= point.keys():
                raise serializers.ValidationError(
                    "Each GPS point must be an object with lat, lng, and timestamp."
                )
            if not (-90 <= point["lat"] <= 90) or not (-180 <= point["lng"] <= 180):
                raise serializers.ValidationError("GPS coordinate out of valid range.")
        return value

    def validate_heart_rate_series(self, value):
        if len(value) > self.MAX_POINTS:
            raise serializers.ValidationError(
                f"heart_rate_series cannot exceed {self.MAX_POINTS} points."
            )
        for bpm in value:
            if not isinstance(bpm, int) or not (20 <= bpm <= 250):
                raise serializers.ValidationError(
                    "Each heart rate sample must be an integer between 20 and 250."
                )
        return value



class WorkoutSummarySerializer(serializers.ModelSerializer):
    """
    Nested write: client POSTs summary fields + an optional `track`
    object in one request. If you later want to split this into two
    calls (create summary first, PATCH track after), pull `track`
    out into its own ViewSet and drop the create() override below.
    """

    track = WorkoutTrackSerializer(required=False)

    class Meta:
        model = WorkoutSummary
        fields = [
            "id",
            "activity_type",
            "total_distance_meters",
            "total_duration_seconds",
            "calories_burned",
            "avg_heart_rate",
            "max_heart_rate",
            "notes",
            "started_at",
            "created_at",
            "track",
        ]
        read_only_fields = ["id", "created_at"]

    def create(self, validated_data):
        track_data = validated_data.pop("track", None)
        user = self.context["request"].user
        workout = WorkoutSummary.objects.create(user=user, **validated_data)
        if track_data:
            WorkoutTrack.objects.create(workout=workout, **track_data)
        return workout

    def update(self, instance, validated_data):
        track_data = validated_data.pop("track", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if track_data is not None:
            WorkoutTrack.objects.update_or_create(workout=instance, defaults=track_data)
        return instance
    
class NutritionAnalyzeSerializer(serializers.Serializer):
    """Input validation for POST /api/v1/nutrition/analyze/."""

    photo = serializers.ImageField()
    meal_type = serializers.ChoiceField(choices=["breakfast", "lunch", "dinner", "snack"])
    logged_at = serializers.DateTimeField(required=False)


class NutritionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NutritionLog
        fields = [
            "id",
            "description",
            "meal_type",
            "source",
            "calories",
            "protein_g",
            "carbs_g",
            "fat_g",
            "ai_confidence",
            "photo",
            "logged_at",
            "created_at",
        ]
        read_only_fields = ["id", "created_at", "source", "ai_confidence"]
        # source/ai_confidence are read-only here because manual entries
        # shouldn't be able to set them — the AI photo-analysis endpoint
        # (built later) will set them internally via .save(), bypassing
        # this restriction.