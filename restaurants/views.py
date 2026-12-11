from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import RestaurantForm
from .models import Restaurant


def restaurant_list(request):
    restaurants = Restaurant.objects.annotate(
        dish_count=Count('dishes'),
        review_count=Count('dishes', filter=Q(dishes__processing_status='review')),
        processed_count=Count('dishes', filter=Q(dishes__processing_status__in=['processed', 'reviewed'])),
    ).order_by('name')
    return render(request, 'restaurants/restaurant_list.html', {'restaurants': restaurants})


def restaurant_detail(request, pk):
    restaurant = get_object_or_404(Restaurant, pk=pk)
    dishes = restaurant.dishes.select_related('prediction').order_by('source_order', 'pk')
    return render(
        request,
        'restaurants/restaurant_detail.html',
        {'restaurant': restaurant, 'dishes': dishes},
    )


def restaurant_create(request):
    if request.method == 'POST':
        form = RestaurantForm(request.POST)
        if form.is_valid():
            restaurant = form.save()
            messages.success(request, f'Restaurant "{restaurant.name}" added.')
            return redirect('restaurants:list')
    else:
        form = RestaurantForm()
    return render(request, 'restaurants/restaurant_form.html', {'form': form, 'mode': 'Add'})


def restaurant_edit(request, pk):
    restaurant = get_object_or_404(Restaurant, pk=pk)
    if request.method == 'POST':
        form = RestaurantForm(request.POST, instance=restaurant)
        if form.is_valid():
            restaurant = form.save()
            messages.success(request, f'Restaurant "{restaurant.name}" updated.')
            return redirect('restaurants:detail', pk=restaurant.pk)
    else:
        form = RestaurantForm(instance=restaurant)
    return render(
        request,
        'restaurants/restaurant_form.html',
        {'form': form, 'mode': 'Edit', 'restaurant': restaurant},
    )


@require_POST
def restaurant_delete(request, pk):
    restaurant = get_object_or_404(Restaurant, pk=pk)
    name = restaurant.name
    restaurant.delete()
    messages.success(request, f'Restaurant "{name}" and its dishes deleted.')
    return redirect('restaurants:list')
