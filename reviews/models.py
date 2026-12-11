from django.conf import settings
from django.db import models
from dishes.models import Dish


class HumanReview(models.Model):
    """Stores human reviewer overrides/approvals separately from AI DishPrediction."""

    DIET_CHOICES = [
        ('veg', 'Veg'),
        ('egg', 'Egg'),
        ('non-veg', 'Non-Veg'),
    ]

    ALLERGEN_CHOICES = [
        ('yes', 'Yes'),
        ('no', 'No'),
    ]

    REVIEW_STATUS_CHOICES = [
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    dish = models.ForeignKey(
        Dish,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dish_reviews',
    )
    approved_diet = models.CharField(max_length=10, choices=DIET_CHOICES, blank=True)
    approved_nuts = models.CharField(max_length=3, choices=ALLERGEN_CHOICES, blank=True)
    approved_dairy = models.CharField(max_length=3, choices=ALLERGEN_CHOICES, blank=True)
    approved_gluten = models.CharField(max_length=3, choices=ALLERGEN_CHOICES, blank=True)
    review_notes = models.TextField(blank=True)
    review_status = models.CharField(
        max_length=12,
        choices=REVIEW_STATUS_CHOICES,
        default='approved',
        db_index=True,
    )
    reviewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-reviewed_at', '-pk']
        indexes = [
            models.Index(fields=['dish', 'review_status']),
        ]

    def __str__(self):
        return f'Review({self.dish.original_dish_id}: {self.review_status})'
