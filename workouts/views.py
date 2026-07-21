from django.shortcuts import render
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import UserRateThrottle

from .models import NutritionLog, WorkoutSummary
from .serializers import NutritionAnalyzeSerializer, NutritionLogSerializer, WorkoutSummarySerializer
from .services import NutritionAnalysisError, analyze_food_photo


class WorkoutSummaryViewSet(viewsets.ModelViewSet):
    serializer_class = WorkoutSummarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Users only ever see their own workouts — never trust a
        # client-supplied user id, always scope off request.user.
        qs = WorkoutSummary.objects.filter(user=self.request.user).select_related("track")
        activity_type = self.request.query_params.get("activity_type")
        if activity_type:
            qs = qs.filter(activity_type=activity_type)
        return qs


class NutritionLogViewSet(viewsets.ModelViewSet):
    serializer_class = NutritionLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]  # MultiPart needed for photo uploads

    def get_queryset(self):
        qs = NutritionLog.objects.filter(user=self.request.user)
        meal_type = self.request.query_params.get("meal_type")
        if meal_type:
            qs = qs.filter(meal_type=meal_type)
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, source="manual")


# Add to your existing imports at the top of views.py:
#   from django.utils import timezone
#   from rest_framework import status  (you already import permissions, viewsets — add status)
#   from rest_framework.response import Response
#   from rest_framework.views import APIView
#   from .serializers import NutritionAnalyzeSerializer  (add to your existing serializers import)
#   from .services import NutritionAnalysisError, analyze_food_photo

class NutritionAnalyzeThrottle(UserRateThrottle):
    scope = "nutrition_analyze"


class NutritionAnalyzeView(APIView):
    """
    POST /api/v1/nutrition/analyze/
    Accepts a meal photo, calls services.analyze_food_photo(), and
    writes a NutritionLog with source="ai_photo".
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [NutritionAnalyzeThrottle]

    def post(self, request):
        input_serializer = NutritionAnalyzeSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        photo = input_serializer.validated_data["photo"]
        meal_type = input_serializer.validated_data["meal_type"]
        logged_at = input_serializer.validated_data.get("logged_at") or timezone.now()

        photo.seek(0)
        image_bytes = photo.read()
        media_type = photo.content_type or "image/jpeg"

        try:
            analysis = analyze_food_photo(image_bytes, media_type=media_type)
        except NutritionAnalysisError:
            return Response(
                {"detail": "Could not analyze this photo. Try a clearer image or log it manually."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        # services.py checks required keys exist, but not their types/ranges —
        # clamp here so a malformed AI response can't write bad data to the DB.
        try:
            calories = max(0, int(analysis["calories"]))
            protein_g = max(0.0, float(analysis["protein_g"]))
            carbs_g = max(0.0, float(analysis["carbs_g"]))
            fat_g = max(0.0, float(analysis["fat_g"]))
            confidence = min(1.0, max(0.0, float(analysis["confidence"])))
        except (TypeError, ValueError):
            return Response(
                {"detail": "AI returned an unexpected response format."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        photo.seek(0)  # rewind after reading bytes above so it saves correctly
        nutrition_log = NutritionLog.objects.create(
            user=request.user,
            description=str(analysis["description"])[:255],
            meal_type=meal_type,
            source="ai_photo",
            calories=calories,
            protein_g=protein_g,
            carbs_g=carbs_g,
            fat_g=fat_g,
            ai_confidence=confidence,
            photo=photo,
            logged_at=logged_at,
        )
        return Response(NutritionLogSerializer(nutrition_log).data, status=status.HTTP_201_CREATED)



