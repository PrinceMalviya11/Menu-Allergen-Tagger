import json
from pathlib import Path

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import render

from dishes.models import Dish
from restaurants.models import Restaurant
from tagging.exporter import generate_tags_csv_bytes, resolve_final_dish_row, validate_export_rows


def _compute_resolved_metrics():
    """Aggregate resolved metrics from SQLite combining AI predictions and human approvals."""
    dishes = list(
        Dish.objects.select_related('restaurant', 'prediction')
        .prefetch_related('reviews')
        .order_by('source_order', 'pk')
    )
    resolved = []
    counts = {
        'total_dishes': len(dishes),
        'total_restaurants': Restaurant.objects.count(),
        'processed_dishes': 0,
        'pending_dishes': 0,
        'auto_tagged': 0,
        'needs_review': 0,
        'human_approved': 0,
        'veg': 0,
        'egg': 0,
        'non_veg': 0,
        'unknown_diet': 0,
        'nuts_positive': 0,
        'dairy_positive': 0,
        'gluten_positive': 0,
    }

    for dish in dishes:
        row = resolve_final_dish_row(dish)
        resolved.append({'dish': dish, **row})

        if dish.processing_status != 'pending':
            counts['processed_dishes'] += 1
        else:
            counts['pending_dishes'] += 1

        if row['source'] == 'ai':
            counts['auto_tagged'] += 1
        elif row['source'] == 'human':
            counts['human_approved'] += 1

        if row['needs_review'] == 'yes':
            counts['needs_review'] += 1

        if row['diet'] == 'veg':
            counts['veg'] += 1
        elif row['diet'] == 'egg':
            counts['egg'] += 1
        elif row['diet'] == 'non-veg':
            counts['non_veg'] += 1
        else:
            counts['unknown_diet'] += 1

        if row['nuts'] == 'yes':
            counts['nuts_positive'] += 1
        if row['dairy'] == 'yes':
            counts['dairy_positive'] += 1
        if row['gluten'] == 'yes':
            counts['gluten_positive'] += 1

    return dishes, resolved, counts


def dashboard(request):
    _, _, counts = _compute_resolved_metrics()

    restaurant_stats = list(
        Restaurant.objects.annotate(dish_count=Count('dishes'))
        .order_by('-dish_count', 'name')
        .values('name', 'dish_count')
    )

    chart_data = {
        'diet': {
            'labels': ['Veg', 'Egg', 'Non-Veg', 'Uncertain / Pending'],
            'values': [
                counts['veg'],
                counts['egg'],
                counts['non_veg'],
                counts['unknown_diet'],
            ],
        },
        'allergens': {
            'labels': ['Nuts (Yes)', 'Dairy (Yes)', 'Gluten (Yes)'],
            'values': [
                counts['nuts_positive'],
                counts['dairy_positive'],
                counts['gluten_positive'],
            ],
        },
        'review_split': {
            'labels': ['Auto-Tagged', 'Human Review Queue', 'Human Approved', 'Pending'],
            'values': [
                counts['auto_tagged'],
                counts['needs_review'],
                counts['human_approved'],
                counts['pending_dishes'],
            ],
        },
        'restaurants': {
            'labels': [r['name'] for r in restaurant_stats],
            'values': [r['dish_count'] for r in restaurant_stats],
        },
    }

    return render(
        request,
        'reports/dashboard.html',
        {
            'stats': counts,
            'chart_data_json': json.dumps(chart_data),
        },
    )


def final_report(request):
    dishes, resolved, counts = _compute_resolved_metrics()
    validation = validate_export_rows(dishes, resolved)
    unresolved = [r for r in resolved if r['needs_review'] == 'yes']

    output_file = Path(getattr(settings, 'OUTPUT_DIR', Path(settings.BASE_DIR) / 'output')) / 'tags.csv'
    csv_exists = output_file.exists()

    tab = request.GET.get('tab', 'all').strip()
    display_rows = unresolved if tab == 'unresolved' else resolved

    paginator = Paginator(display_rows, 50)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'reports/reports.html',
        {
            'stats': counts,
            'validation': validation,
            'unresolved_count': len(unresolved),
            'csv_exists': csv_exists,
            'output_path': str(output_file),
            'page_obj': page_obj,
            'rows': page_obj.object_list,
            'tab': tab,
        },
    )


def download_tags_csv(request):
    csv_bytes, validation = generate_tags_csv_bytes(write_to_disk=True)
    if not validation['is_valid']:
        return HttpResponse(
            'Export validation failed: ' + '; '.join(validation['errors']),
            status=400,
            content_type='text/plain; charset=utf-8',
        )
    response = HttpResponse(csv_bytes, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="tags.csv"'
    return response
