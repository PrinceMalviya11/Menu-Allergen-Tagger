from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from dishes.models import Dish
from restaurants.models import Restaurant
from tagging.exporter import generate_tags_csv_bytes
from tagging.importer import import_validated_rows, validate_and_parse_csv
from tagging.services import process_all_dishes
from tagging.services.confidence import get_thresholds


def upload_dataset(request):
    context = {
        'existing_count': Dish.objects.count(),
        'restaurant_count': Restaurant.objects.count(),
        'validation_result': None,
        'import_summary': None,
        'strict_checked': True,
    }

    if request.method == 'POST':
        uploaded_file = request.FILES.get('file')
        strict_counts = request.POST.get('strict_dataset_counts') == 'on'
        action = request.POST.get('action', 'import')
        context['strict_checked'] = strict_counts

        if not uploaded_file:
            messages.error(request, 'Please choose a CSV file to upload.')
            return render(request, 'tagging/upload_dataset.html', context)

        file_bytes = uploaded_file.read()
        parsed = validate_and_parse_csv(file_bytes, strict_dataset_counts=strict_counts)
        context['validation_result'] = parsed

        if action == 'validate':
            if parsed['is_valid']:
                messages.success(
                    request,
                    f"Validation passed for {parsed['stats']['valid_rows']} rows across "
                    f"{parsed['stats']['restaurant_count']} restaurants. Click Import to save to SQLite.",
                )
            else:
                messages.error(request, 'CSV validation found errors. Please review below.')
        elif parsed['is_valid']:
            try:
                summary = import_validated_rows(parsed['rows'])
                context['import_summary'] = summary
                context['existing_count'] = Dish.objects.count()
                context['restaurant_count'] = Restaurant.objects.count()
                messages.success(
                    request,
                    f"Imported {summary['imported_dishes']} dishes across "
                    f"{summary['restaurants_total']} restaurants into SQLite.",
                )
            except ValueError as exc:
                parsed['errors'].append(str(exc))
                parsed['is_valid'] = False
                messages.error(request, str(exc))
        else:
            messages.error(request, 'Import aborted because CSV validation failed.')

    return render(request, 'tagging/upload_dataset.html', context)


@require_POST
def clear_dataset(request):
    dish_count = Dish.objects.count()
    Dish.objects.all().delete()
    Restaurant.objects.all().delete()
    messages.info(request, f'Cleared {dish_count} dishes and associated restaurants from SQLite.')
    return redirect('tagging:upload')


@require_POST
def run_ai_tagging(request):
    if not Dish.objects.exists():
        messages.warning(request, 'No dishes found in SQLite. Please upload menu.csv first.')
        return redirect('tagging:upload')

    stats = process_all_dishes()
    _, export_validation = generate_tags_csv_bytes(write_to_disk=True)
    messages.success(
        request,
        f"Processed {stats['total']} dishes: {stats['auto_tagged']} auto-tagged, "
        f"{stats['needs_review']} routed to human review. tags.csv updated "
        f"(valid={export_validation['is_valid']}).",
    )
    return redirect('tagging:results')


def tagging_results(request):
    qs = Dish.objects.select_related('restaurant', 'prediction').order_by('source_order', 'pk')
    filter_mode = request.GET.get('filter', '').strip()
    if filter_mode == 'auto':
        qs = qs.filter(prediction__needs_review=False)
    elif filter_mode == 'review':
        qs = qs.filter(processing_status='review')
    elif filter_mode == 'reviewed':
        qs = qs.filter(processing_status='reviewed')

    paginator = Paginator(qs, 50)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'tagging/tagging_results.html',
        {
            'page_obj': page_obj,
            'dishes': page_obj.object_list,
            'total_dishes': Dish.objects.count(),
            'pending_count': Dish.objects.filter(processing_status='pending').count(),
            'auto_count': Dish.objects.filter(processing_status='processed').count(),
            'review_count': Dish.objects.filter(processing_status='review').count(),
            'reviewed_count': Dish.objects.filter(processing_status='reviewed').count(),
            'thresholds': get_thresholds(),
            'filter_mode': filter_mode,
        },
    )
