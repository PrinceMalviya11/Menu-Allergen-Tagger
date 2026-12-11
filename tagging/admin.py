from django.contrib import admin
from .models import DishPrediction


@admin.register(DishPrediction)
class DishPredictionAdmin(admin.ModelAdmin):
    list_display = (
        'dish',
        'predicted_diet',
        'diet_confidence',
        'nuts_status',
        'dairy_status',
        'gluten_status',
        'needs_review',
    )
    list_filter = ('needs_review', 'predicted_diet', 'nuts_status', 'dairy_status', 'gluten_status')
    search_fields = ('dish__original_dish_id', 'dish__dish_name', 'review_reason')
