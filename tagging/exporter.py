"""CSV export and validation service for generating output/tags.csv."""
import csv
import io
from pathlib import Path

from django.conf import settings

from dishes.models import Dish

OUTPUT_COLUMNS = ['id', 'diet', 'nuts', 'dairy', 'gluten', 'needs_review']
ALLOWED_DIET = {'veg', 'egg', 'non-veg'}
ALLOWED_ALLERGEN = {'yes', 'no'}
ALLOWED_REVIEW = {'yes', 'no'}


def resolve_final_dish_row(dish: Dish) -> dict:
    """
    Resolve final export values for a dish.

    Human-approved reviews take precedence over AI predictions.
    Any unapproved dish that needs review or lacks complete high-confidence labels
    must export empty label fields with needs_review='yes'.
    """
    approved_review = (
        dish.reviews.filter(review_status='approved').order_by('-reviewed_at', '-pk').first()
    )
    if approved_review:
        return {
            'id': dish.original_dish_id,
            'diet': approved_review.approved_diet,
            'nuts': approved_review.approved_nuts,
            'dairy': approved_review.approved_dairy,
            'gluten': approved_review.approved_gluten,
            'needs_review': 'no',
            'source': 'human',
        }

    pred = getattr(dish, 'prediction', None)
    if (
        pred
        and not pred.needs_review
        and pred.predicted_diet in ALLOWED_DIET
        and pred.nuts_status in ALLOWED_ALLERGEN
        and pred.dairy_status in ALLOWED_ALLERGEN
        and pred.gluten_status in ALLOWED_ALLERGEN
    ):
        return {
            'id': dish.original_dish_id,
            'diet': pred.predicted_diet,
            'nuts': pred.nuts_status,
            'dairy': pred.dairy_status,
            'gluten': pred.gluten_status,
            'needs_review': 'no',
            'source': 'ai',
        }

    return {
        'id': dish.original_dish_id,
        'diet': '',
        'nuts': '',
        'dairy': '',
        'gluten': '',
        'needs_review': 'yes',
        'source': 'review_queue',
    }


def validate_export_rows(dishes: list[Dish], resolved_rows: list[dict]) -> dict:
    """Validate that exported rows match input dishes 1:1 with allowed labels."""
    errors = []
    expected_ids = [d.original_dish_id for d in dishes]
    output_ids = [r['id'] for r in resolved_rows]

    if len(output_ids) != len(expected_ids):
        errors.append(
            f'Row count mismatch: expected {len(expected_ids)} rows, got {len(output_ids)}.'
        )
    if len(set(output_ids)) != len(output_ids):
        errors.append('Duplicate dish IDs detected in export output.')
    if output_ids != expected_ids:
        errors.append('Output ID sequence does not match input dish order.')

    for row in resolved_rows:
        nr = row['needs_review']
        if nr not in ALLOWED_REVIEW:
            errors.append(f"{row['id']}: invalid needs_review value '{nr}'.")
            continue
        if nr == 'yes':
            if any(row[k] != '' for k in ('diet', 'nuts', 'dairy', 'gluten')):
                errors.append(f"{row['id']}: needs_review=yes must have empty prediction columns.")
        else:
            if row['diet'] not in ALLOWED_DIET:
                errors.append(f"{row['id']}: invalid diet '{row['diet']}'.")
            for alg in ('nuts', 'dairy', 'gluten'):
                if row[alg] not in ALLOWED_ALLERGEN:
                    errors.append(f"{row['id']}: invalid {alg} value '{row[alg]}'.")

    return {
        'is_valid': len(errors) == 0,
        'errors': errors,
        'input_count': len(expected_ids),
        'output_count': len(output_ids),
        'classified_count': sum(1 for r in resolved_rows if r['needs_review'] == 'no'),
        'needs_review_count': sum(1 for r in resolved_rows if r['needs_review'] == 'yes'),
    }


def generate_tags_csv_bytes(write_to_disk: bool = True) -> tuple[bytes, dict]:
    """Generate UTF-8 tags.csv content, validate it, and optionally persist to output/tags.csv."""
    dishes = list(
        Dish.objects.select_related('prediction')
        .prefetch_related('reviews')
        .order_by('source_order', 'pk')
    )
    resolved_rows = [resolve_final_dish_row(dish) for dish in dishes]
    validation = validate_export_rows(dishes, resolved_rows)

    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(OUTPUT_COLUMNS)
    for row in resolved_rows:
        writer.writerow([
            row['id'],
            row['diet'],
            row['nuts'],
            row['dairy'],
            row['gluten'],
            row['needs_review'],
        ])

    csv_bytes = buffer.getvalue().encode('utf-8')

    if write_to_disk:
        output_dir = Path(getattr(settings, 'OUTPUT_DIR', Path(settings.BASE_DIR) / 'output'))
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / 'tags.csv').write_bytes(csv_bytes)

    return csv_bytes, validation
