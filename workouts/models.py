from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class WorkoutSummary(models.Model):
    ACTIVITY_CHOICES = [
        ("running", "Running"),
        ("cycling", "Cycling"),
        ("walking", "Walking"),
        ("strength", "Strength Training"),
        ("other", "Other"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workouts",
    )
    activity_type = models.CharField(max_length=20, choices=ACTIVITY_CHOICES)
    total_distance_meters = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    total_duration_seconds = models.PositiveIntegerField()
    calories_burned = models.PositiveIntegerField(null=True, blank=True)
    avg_heart_rate = models.PositiveIntegerField(null=True, blank=True)
    max_heart_rate = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)
    started_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["user", "-started_at"]),
            models.Index(fields=["activity_type"]),
        ]

    def __str__(self):
        return f"{self.activity_type} — {self.user} — {self.started_at:%Y-%m-%d}"


class WorkoutTrack(models.Model):
    workout = models.OneToOneField(
        WorkoutSummary,
        on_delete=models.CASCADE,
        related_name="track",
    )
    gps_coordinates = models.JSONField(default=list, blank=True)
    heart_rate_series = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Track<{self.workout_id}>"


class NutritionLog(models.Model):
    SOURCE_CHOICES = [
        ("manual", "Manual Entry"),
        ("ai_photo", "AI Photo Analysis"),
    ]

    MEAL_CHOICES = [
        ("breakfast", "Breakfast"),
        ("lunch", "Lunch"),
        ("dinner", "Dinner"),
        ("snack", "Snack"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="nutrition_logs",
    )
    description = models.CharField(max_length=255)
    meal_type = models.CharField(max_length=10, choices=MEAL_CHOICES)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="manual")

    calories = models.PositiveIntegerField(null=True, blank=True)
    protein_g = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    carbs_g = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    fat_g = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    ai_confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
    )
    photo = models.ImageField(upload_to="nutrition_photos/", null=True, blank=True)

    logged_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-logged_at"]
        indexes = [
            models.Index(fields=["user", "-logged_at"]),
        ]

    def __str__(self):
        return f"{self.description} — {self.user} — {self.logged_at:%Y-%m-%d}"
