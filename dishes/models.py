from django.core.validators import MinValueValidator
from django.db import models
from restaurants.models import Restaurant


class Dish(models.Model):
    """Represents a menu item imported from menu.csv or added manually."""

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processed', 'Processed (Auto-tagged)'),
        ('review', 'Needs Human Review'),
        ('reviewed', 'Human Reviewed'),
    ]

    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('hi', 'Hindi'),
        ('mixed', 'Mixed (Hindi & English)'),
        ('unknown', 'Unknown'),
    ]

    original_dish_id = models.CharField(max_length=32, unique=True, db_index=True)
    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.CASCADE,
        related_name='dishes',
    )
    dish_name = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    language = models.CharField(
        max_length=12,
        choices=LANGUAGE_CHOICES,
        default='en',
        db_index=True,
    )
    processing_status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default='pending',
        db_index=True,
    )
    source_order = models.PositiveIntegerField(default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['source_order', 'pk']
        verbose_name_plural = 'dishes'
        indexes = [
            models.Index(fields=['restaurant', 'processing_status']),
            models.Index(fields=['source_order', 'id']),
        ]

    def __str__(self):
        return f'{self.original_dish_id} - {self.dish_name}'
