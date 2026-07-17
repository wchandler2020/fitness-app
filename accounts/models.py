from django.db import models
from django.contrib.auth.models import AbstractUser

# Create your models here.

class User(AbstractUser):
    email = models.EmailField(unique=True)
 
    # Both username and email are usable to log in (see
    # accounts/backends.py). USERNAME_FIELD stays "username" so
    # createsuperuser and Django admin behave normally; email
    # uniqueness is enforced at the DB level regardless.
    REQUIRED_FIELDS = ["email"]
 
    def __str__(self):
        return self.username
    

class UserProfile(models.Model):
    """
    Fitness-specific fields stay off User, same reasoning as before:
    keep auth concerns separate from profile/domain data.
    """
 
    UNIT_CHOICES = [
        ("metric", "Metric"),
        ("imperial", "Imperial"),
    ]
 
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    height_cm = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    daily_calorie_target = models.PositiveIntegerField(null=True, blank=True)
    preferred_units = models.CharField(max_length=10, choices=UNIT_CHOICES, default="metric")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
 
    def __str__(self):
        return f"Profile<{self.user.username}>"
