from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from restaurants.models import Restaurant
from tagging.services import process_dish
from .forms import DishForm
from .models import Dish


def dish_list(request):
    qs = Dish.objects.select_related('restaurant', 'prediction').prefetch_related('reviews').order_by(
        'source_order', 'pk'
    )

    search = request.GET.get('q', '').strip()
    restaurant_id = request.GET.get('restaurant', '').strip()
    diet = request.GET.get('diet', '').strip()
    allergen = request.GET.get('allergen', '').strip()
    status = request.GET.get('status', '').strip()

    if search:
        qs = qs.filter(
            Q(original_dish_id__icontains=search)
            | Q(dish_name__icontains=search)
            | Q(description__icontains=search)
        )
    if restaurant_id:
        qs = qs.filter(restaurant_id=restaurant_id)
    if diet:
        qs = qs.filter(
            Q(reviews__review_status='approved', reviews__approved_diet=diet)
            | Q(prediction__predicted_diet=diet)
        ).distinct()
    if allergen == 'nuts':
        qs = qs.filter(
            Q(reviews__review_status='approved', reviews__approved_nuts='yes')
            | Q(prediction__nuts_status='yes')
        ).distinct()
    elif allergen == 'dairy':
        qs = qs.filter(
            Q(reviews__review_status='approved', reviews__approved_dairy='yes')
            | Q(prediction__dairy_status='yes')
        ).distinct()
    elif allergen == 'gluten':
        qs = qs.filter(
            Q(reviews__review_status='approved', reviews__approved_gluten='yes')
            | Q(prediction__gluten_status='yes')
        ).distinct()
    if status:
        qs = qs.filter(processing_status=status)

    paginator = Paginator(qs, 50)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'dishes/dish_list.html',
        {
            'page_obj': page_obj,
            'dishes': page_obj.object_list,
            'restaurants': Restaurant.objects.order_by('name'),
            'filters': {
                'q': search,
                'restaurant': restaurant_id,
                'diet': diet,
                'allergen': allergen,
                'status': status,
            },
            'total_filtered': qs.count(),
        },
    )


def dish_detail(request, pk):
    dish = get_object_or_404(
        Dish.objects.select_related('restaurant', 'prediction').prefetch_related('reviews__reviewer'),
        pk=pk,
    )
    latest_review = dish.reviews.order_by('-reviewed_at', '-pk').first()
    return render(
        request,
        'dishes/dish_detail.html',
        {'dish': dish, 'latest_review': latest_review},
    )


def dish_create(request):
    if request.method == 'POST':
        form = DishForm(request.POST)
        if form.is_valid():
            dish = form.save(commit=False)
            max_order = Dish.objects.order_by('-source_order').values_list('source_order', flat=True).first()
            dish.source_order = 0 if max_order is None else max_order + 1
            dish.save()
            messages.success(request, f'Dish "{dish.original_dish_id}" created.')
            return redirect('dishes:detail', pk=dish.pk)
    else:
        form = DishForm()
    return render(request, 'dishes/dish_form.html', {'form': form, 'mode': 'Add'})


def dish_edit(request, pk):
    dish = get_object_or_404(Dish, pk=pk)
    if request.method == 'POST':
        form = DishForm(request.POST, instance=dish)
        if form.is_valid():
            dish = form.save()
            process_dish(dish)
            messages.success(request, f'Dish "{dish.original_dish_id}" updated and re-classified.')
            return redirect('dishes:detail', pk=dish.pk)
    else:
        form = DishForm(instance=dish)
    return render(request, 'dishes/dish_form.html', {'form': form, 'mode': 'Edit', 'dish': dish})


@require_POST
def dish_delete(request, pk):
    dish = get_object_or_404(Dish, pk=pk)
    dish_id = dish.original_dish_id
    dish.delete()
    messages.success(request, f'Dish "{dish_id}" deleted.')
    return redirect('dishes:list')
