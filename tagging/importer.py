"""CSV validation and SQLite import service for menu.csv."""
import csv
import io
from decimal import Decimal, InvalidOperation

import pandas as pd
from django.conf import settings
from django.db import transaction

from dishes.models import Dish
from restaurants.models import Restaurant
from tagging.services.normalizer import detect_language

REQUIRED_COLUMNS = ['id', 'restaurant', 'dish_name', 'description', 'price']


def validate_and_parse_csv(file_bytes: bytes, strict_dataset_counts: bool = False) -> dict:
    """
    Validate UTF-8 encoding, columns, prices, duplicates, and benchmark counts.

    Returns a dictionary containing parsed valid rows, row errors, warnings, and import statistics.
    """
    result = {
        'rows': [],
        'errors': [],
        'warnings': [],
        'stats': {
            'total_rows': 0,
            'valid_rows': 0,
            'failed_rows': 0,
            'duplicate_rows': 0,
            'restaurant_count': 0,
            'empty_description_count': 0,
            'mean_price': 0.0,
        },
        'is_valid': False,
    }

    if not file_bytes:
        result['errors'].append('Uploaded CSV file is empty.')
        return result

    try:
        text = file_bytes.decode('utf-8-sig')
    except UnicodeDecodeError:
        result['errors'].append('File must use UTF-8 encoding.')
        return result

    reader = csv.DictReader(io.StringIO(text, newline=''))
    if not reader.fieldnames:
        result['errors'].append('CSV header row is missing.')
        return result

    cleaned_headers = [h.strip() for h in reader.fieldnames]
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in cleaned_headers]
    if missing_cols:
        result['errors'].append(
            f"Missing required columns: {', '.join(missing_cols)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}."
        )
        return result

    # Map potentially whitespace-padded headers safely
    header_map = {h.strip(): h for h in reader.fieldnames}
    existing_ids = set(Dish.objects.values_list('original_dish_id', flat=True))

    seen_ids = set()
    valid_rows = []
    errors = []
    duplicate_rows = 0
    failed_rows = 0
    total_rows = 0
    empty_desc_count = 0
    restaurants_seen = set()

    for line_num, raw_row in enumerate(reader, start=2):
        total_rows += 1
        row_id = (raw_row.get(header_map['id']) or '').strip()
        restaurant_name = (raw_row.get(header_map['restaurant']) or '').strip()
        dish_name = (raw_row.get(header_map['dish_name']) or '').strip()
        description = (raw_row.get(header_map['description']) or '').strip()
        price_raw = (raw_row.get(header_map['price']) or '').strip()

        row_errors = []
        if not row_id:
            row_errors.append(f'Row {line_num}: Missing dish ID.')
        elif row_id in seen_ids:
            duplicate_rows += 1
            row_errors.append(f'Row {line_num}: Duplicate dish ID "{row_id}" in CSV.')
        elif row_id in existing_ids:
            duplicate_rows += 1
            row_errors.append(f'Row {line_num}: Dish ID "{row_id}" already exists in database.')

        if not restaurant_name:
            row_errors.append(f'Row {line_num}: Missing restaurant name.')
        if not dish_name:
            row_errors.append(f'Row {line_num}: Missing dish name.')

        parsed_price = None
        if not price_raw:
            row_errors.append(f'Row {line_num}: Missing price.')
        else:
            try:
                parsed_price = Decimal(price_raw)
                if not parsed_price.is_finite() or parsed_price < 0:
                    row_errors.append(f'Row {line_num}: Invalid negative or non-finite price "{price_raw}".')
            except (InvalidOperation, ValueError):
                row_errors.append(f'Row {line_num}: Invalid numeric price "{price_raw}".')

        if row_errors:
            failed_rows += 1
            errors.extend(row_errors)
            if row_id:
                seen_ids.add(row_id)
            continue

        seen_ids.add(row_id)
        restaurants_seen.add(restaurant_name)
        if not description:
            empty_desc_count += 1

        valid_rows.append({
            'id': row_id,
            'restaurant': restaurant_name,
            'dish_name': dish_name,
            'description': description,
            'price': parsed_price,
        })

    cfg = getattr(settings, 'TAGGING_CONFIG', {})
    expected_rows = int(cfg.get('EXPECTED_DATASET_ROWS', 300))
    expected_restaurants = int(cfg.get('EXPECTED_RESTAURANT_COUNT', 8))

    if total_rows == 0:
        errors.append('CSV file contains headers only and no dish rows.')

    if valid_rows:
        df_summary = pd.DataFrame(valid_rows)
        mean_price = round(float(df_summary['price'].astype(float).mean()), 2)
    else:
        mean_price = 0.0

    if len(valid_rows) != expected_rows:
        msg = f'Dataset contains {len(valid_rows)} valid rows (benchmark expectation: {expected_rows}).'
        if strict_dataset_counts:
            errors.append(msg)
        else:
            result['warnings'].append(msg)

    if len(restaurants_seen) != expected_restaurants:
        msg = f'Dataset contains {len(restaurants_seen)} restaurants (benchmark expectation: {expected_restaurants}).'
        if strict_dataset_counts:
            errors.append(msg)
        else:
            result['warnings'].append(msg)

    result['rows'] = valid_rows
    result['errors'] = errors
    result['stats'] = {
        'total_rows': total_rows,
        'valid_rows': len(valid_rows),
        'failed_rows': failed_rows,
        'duplicate_rows': duplicate_rows,
        'restaurant_count': len(restaurants_seen),
        'empty_description_count': empty_desc_count,
        'mean_price': mean_price,
    }
    result['is_valid'] = len(errors) == 0 and len(valid_rows) > 0
    return result


def import_validated_rows(rows: list[dict], start_order: int | None = None) -> dict:
    """Import validated CSV rows into SQLite while preserving original IDs and order."""
    if not rows:
        raise ValueError('No valid rows provided for import.')

    incoming_ids = [r['id'] for r in rows]
    collisions = set(
        Dish.objects.filter(original_dish_id__in=incoming_ids).values_list('original_dish_id', flat=True)
    )
    if collisions:
        sample = ', '.join(sorted(collisions)[:5])
        raise ValueError(f'Duplicate import blocked. Existing dish IDs found: {sample}.')

    if start_order is None:
        max_order = Dish.objects.order_by('-source_order').values_list('source_order', flat=True).first()
        start_order = 0 if max_order is None else max_order + 1

    created_restaurants = 0
    restaurant_map = {}

    with transaction.atomic():
        for row in rows:
            r_name = row['restaurant']
            if r_name not in restaurant_map:
                obj, created = Restaurant.objects.get_or_create(name=r_name)
                restaurant_map[r_name] = obj
                if created:
                    created_restaurants += 1

        dish_objects = []
        for idx, row in enumerate(rows):
            lang = detect_language(f"{row['dish_name']} {row['description']}")
            dish_objects.append(
                Dish(
                    original_dish_id=row['id'],
                    restaurant=restaurant_map[row['restaurant']],
                    dish_name=row['dish_name'],
                    description=row['description'],
                    price=row['price'],
                    language=lang,
                    processing_status='pending',
                    source_order=start_order + idx,
                )
            )
        Dish.objects.bulk_create(dish_objects)

    return {
        'imported_dishes': len(dish_objects),
        'restaurants_created': created_restaurants,
        'restaurants_total': len(restaurant_map),
    }
