from django.db import models


class Restaurant(models.Model):
    """Represents a restaurant whose dishes are classified for diet and allergens."""

    name = models.CharField(max_length=200, unique=True, db_index=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
