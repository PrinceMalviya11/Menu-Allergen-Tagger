from django.db import models
from dishes.models import Dish


class DishPrediction(models.Model):
    """Stores conservative AI diet and allergen predictions separately from human review."""

    DIET_CHOICES = [
        ('veg', 'Veg'),
        ('egg', 'Egg'),
        ('non-veg', 'Non-Veg'),
        ('unknown', 'Unknown'),
    ]

    ALLERGEN_CHOICES = [
        ('yes', 'Present (Yes)'),
        ('no', 'Not Detected with Evidence (No)'),
        ('unknown', 'Unknown'),
    ]

    dish = models.OneToOneField(
        Dish,
        on_delete=models.CASCADE,
        related_name='prediction',
    )
    predicted_diet = models.CharField(
        max_length=10,
        choices=DIET_CHOICES,
        default='unknown',
        db_index=True,
    )
    diet_confidence = models.FloatField(default=0.0)
    nuts_status = models.CharField(
        max_length=10,
        choices=ALLERGEN_CHOICES,
        default='unknown',
        db_index=True,
    )
    nuts_confidence = models.FloatField(default=0.0)
    dairy_status = models.CharField(
        max_length=10,
        choices=ALLERGEN_CHOICES,
        default='unknown',
        db_index=True,
    )
    dairy_confidence = models.FloatField(default=0.0)
    gluten_status = models.CharField(
        max_length=10,
        choices=ALLERGEN_CHOICES,
        default='unknown',
        db_index=True,
    )
    gluten_confidence = models.FloatField(default=0.0)
    ingredient_evidence = models.JSONField(default=dict, blank=True)
    review_reason = models.TextField(blank=True)
    needs_review = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['dish__source_order', 'dish__pk']

    def __str__(self):
        return f'Prediction({self.dish.original_dish_id}, needs_review={self.needs_review})'

    @property
    def min_confidence(self):
        return min(
            self.diet_confidence,
            self.nuts_confidence,
            self.dairy_confidence,
            self.gluten_confidence,
        )

    @property
    def confidence_tier(self):
        if not self.needs_review and self.min_confidence >= 0.85:
            return 'High'
        if self.min_confidence >= 0.50:
            return 'Medium'
        return 'Low'
