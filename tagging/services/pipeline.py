"""End-to-end AI tagging pipeline orchestrating normalization, diet, allergens, and confidence."""
from django.db import transaction

from dishes.models import Dish
from tagging.models import DishPrediction
from .allergen_detector import detect_allergens
from .confidence import evaluate_confidence
from .diet_classifier import classify_diet
from .normalizer import detect_language, evaluate_description_completeness, prepare_analysis_text


def classify_dish(dish_name: str, description: str) -> dict:
    """Run the full AI classification pipeline on a dish name and description."""
    analysis = prepare_analysis_text(dish_name, description)
    completeness = evaluate_description_completeness(dish_name, description)
    diet_result = classify_diet(analysis, completeness)
    allergen_results = detect_allergens(analysis, completeness)
    confidence_eval = evaluate_confidence(diet_result, allergen_results, completeness)

    evidence = {
        'language': detect_language(f'{dish_name} {description}'),
        'description_sufficient_for_veg': completeness['sufficient_for_veg'],
        'description_sufficient_for_allergen_absence': completeness['sufficient_for_allergen_absence'],
        'recognized_ingredients': completeness['recognized_ingredients'],
        'opaque_terms': completeness['opaque_terms'],
        'diet': diet_result['evidence'],
        'allergens': {
            'nuts': allergen_results['nuts']['evidence'],
            'dairy': allergen_results['dairy']['evidence'],
            'gluten': allergen_results['gluten']['evidence'],
        },
        'thresholds': confidence_eval['thresholds_used'],
    }

    return {
        'predicted_diet': diet_result['status'],
        'diet_confidence': diet_result['confidence'],
        'nuts_status': allergen_results['nuts']['status'],
        'nuts_confidence': allergen_results['nuts']['confidence'],
        'dairy_status': allergen_results['dairy']['status'],
        'dairy_confidence': allergen_results['dairy']['confidence'],
        'gluten_status': allergen_results['gluten']['status'],
        'gluten_confidence': allergen_results['gluten']['confidence'],
        'ingredient_evidence': evidence,
        'review_reason': confidence_eval['review_reason'],
        'needs_review': confidence_eval['needs_review'],
    }


def process_dish(dish: Dish) -> DishPrediction:
    """Classify a single Dish instance and persist its DishPrediction."""
    result = classify_dish(dish.dish_name, dish.description)
    prediction, _ = DishPrediction.objects.update_or_create(
        dish=dish,
        defaults=result,
    )

    has_approved_review = dish.reviews.filter(review_status='approved').exists()
    if has_approved_review:
        new_status = 'reviewed'
    elif result['needs_review']:
        new_status = 'review'
    else:
        new_status = 'processed'

    if dish.processing_status != new_status:
        dish.processing_status = new_status
        dish.save(update_fields=['processing_status', 'updated_at'])

    return prediction


def process_all_dishes(queryset=None) -> dict:
    """Run AI tagging across all dishes (or a supplied queryset) inside a transaction."""
    dishes = queryset if queryset is not None else Dish.objects.all().order_by('source_order', 'pk')
    stats = {'total': 0, 'auto_tagged': 0, 'needs_review': 0}

    with transaction.atomic():
        for dish in dishes:
            pred = process_dish(dish)
            stats['total'] += 1
            if pred.needs_review:
                stats['needs_review'] += 1
            else:
                stats['auto_tagged'] += 1

    return stats
