from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from dishes.models import Dish
from restaurants.models import Restaurant
from tagging.exporter import generate_tags_csv_bytes
from .forms import HumanReviewForm
from .models import HumanReview


def review_list(request):
    status_filter = request.GET.get('status', 'review').strip()
    restaurant_id = request.GET.get('restaurant', '').strip()

    qs = Dish.objects.select_related('restaurant', 'prediction').prefetch_related('reviews').order_by(
        'source_order', 'pk'
    )
    if status_filter == 'review':
        qs = qs.filter(processing_status='review')
    elif status_filter == 'reviewed':
        qs = qs.filter(processing_status='reviewed')
    elif status_filter == 'rejected':
        qs = qs.filter(reviews__review_status='rejected').distinct()
    else:
        qs = qs.filter(processing_status__in=['review', 'reviewed'])

    if restaurant_id:
        qs = qs.filter(restaurant_id=restaurant_id)

    paginator = Paginator(qs, 50)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'reviews/review_list.html',
        {
            'page_obj': page_obj,
            'dishes': page_obj.object_list,
            'restaurants': Restaurant.objects.order_by('name'),
            'status_filter': status_filter,
            'restaurant_filter': restaurant_id,
            'queue_count': Dish.objects.filter(processing_status='review').count(),
            'reviewed_count': Dish.objects.filter(processing_status='reviewed').count(),
        },
    )


def review_detail(request, pk):
    dish = get_object_or_404(
        Dish.objects.select_related('restaurant', 'prediction').prefetch_related('reviews__reviewer'),
        pk=pk,
    )
    prediction = getattr(dish, 'prediction', None)
    latest_review = dish.reviews.order_by('-reviewed_at', '-pk').first()

    if request.method == 'POST':
        action = request.POST.get('action', 'approve')
        form = HumanReviewForm(request.POST)

        reviewer_user = request.user if request.user.is_authenticated else None

        if action == 'reject':
            notes = (request.POST.get('review_notes') or '').strip()
            HumanReview.objects.create(
                dish=dish,
                reviewer=reviewer_user,
                approved_diet='',
                approved_nuts='',
                approved_dairy='',
                approved_gluten='',
                review_notes=notes or 'Rejected AI prediction; requires further menu verification.',
                review_status='rejected',
            )
            dish.processing_status = 'review'
            dish.save(update_fields=['processing_status', 'updated_at'])
            generate_tags_csv_bytes(write_to_disk=True)
            messages.warning(
                request,
                f'Dish {dish.original_dish_id} prediction rejected and kept in review queue.',
            )
            return redirect('reviews:list')

        if form.is_valid():
            cd = form.cleaned_data
            if (
                cd['approved_diet'] in ('veg', 'egg', 'non-veg')
                and cd['approved_nuts'] in ('yes', 'no')
                and cd['approved_dairy'] in ('yes', 'no')
                and cd['approved_gluten'] in ('yes', 'no')
            ):
                HumanReview.objects.create(
                    dish=dish,
                    reviewer=reviewer_user,
                    approved_diet=cd['approved_diet'],
                    approved_nuts=cd['approved_nuts'],
                    approved_dairy=cd['approved_dairy'],
                    approved_gluten=cd['approved_gluten'],
                    review_notes=cd['review_notes'],
                    review_status='approved',
                )
                dish.processing_status = 'reviewed'
                dish.save(update_fields=['processing_status', 'updated_at'])
                generate_tags_csv_bytes(write_to_disk=True)
                messages.success(
                    request,
                    f'Dish {dish.original_dish_id} approved and tags.csv regenerated.',
                )
                next_dish = (
                    Dish.objects.filter(processing_status='review')
                    .order_by('source_order', 'pk')
                    .first()
                )
                if request.POST.get('save_and_next') and next_dish:
                    return redirect('reviews:detail', pk=next_dish.pk)
                return redirect('reviews:list')
            else:
                messages.error(
                    request,
                    'All four labels (diet, nuts, dairy, gluten) must be selected to approve.',
                )
    else:
        initial = {}
        if latest_review and latest_review.review_status == 'approved':
            initial = {
                'approved_diet': latest_review.approved_diet,
                'approved_nuts': latest_review.approved_nuts,
                'approved_dairy': latest_review.approved_dairy,
                'approved_gluten': latest_review.approved_gluten,
                'review_notes': latest_review.review_notes,
            }
        elif prediction:
            initial = {
                'approved_diet': prediction.predicted_diet if prediction.predicted_diet != 'unknown' else '',
                'approved_nuts': prediction.nuts_status if prediction.nuts_status != 'unknown' else '',
                'approved_dairy': prediction.dairy_status if prediction.dairy_status != 'unknown' else '',
                'approved_gluten': prediction.gluten_status if prediction.gluten_status != 'unknown' else '',
            }
        form = HumanReviewForm(initial=initial)

    return render(
        request,
        'reviews/review_detail.html',
        {
            'dish': dish,
            'prediction': prediction,
            'latest_review': latest_review,
            'review_history': dish.reviews.all(),
            'form': form,
        },
    )
