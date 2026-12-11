from django.contrib import admin
from .models import Dish


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
    list_display = (
        'original_dish_id',
        'dish_name',
        'restaurant',
        'price',
        'language',
        'processing_status',
    )
    list_filter = ('processing_status', 'language', 'restaurant')
    search_fields = ('original_dish_id', 'dish_name', 'description')
    ordering = ('source_order', 'pk')
