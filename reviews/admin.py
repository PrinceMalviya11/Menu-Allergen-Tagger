from django.contrib import admin
from .models import HumanReview


@admin.register(HumanReview)
class HumanReviewAdmin(admin.ModelAdmin):
    list_display = (
        'dish',
        'reviewer',
        'approved_diet',
        'approved_nuts',
        'approved_dairy',
        'approved_gluten',
        'review_status',
        'reviewed_at',
    )
    list_filter = ('review_status', 'approved_diet')
    search_fields = ('dish__original_dish_id', 'dish__dish_name', 'review_notes')
