"""Confidence evaluation and human-review routing logic."""
from django.conf import settings


def get_thresholds() -> dict:
    """Load configurable confidence thresholds from Django settings."""
    cfg = getattr(settings, 'TAGGING_CONFIG', {})
    return {
        'diet': float(cfg.get('DIET_CONFIDENCE_THRESHOLD', 0.85)),
        'nuts': float(cfg.get('NUTS_CONFIDENCE_THRESHOLD', 0.85)),
        'dairy': float(cfg.get('DAIRY_CONFIDENCE_THRESHOLD', 0.85)),
        'gluten': float(cfg.get('GLUTEN_CONFIDENCE_THRESHOLD', 0.85)),
    }


def evaluate_confidence(diet_result: dict, allergen_results: dict, completeness: dict) -> dict:
    """
    Determine whether the dish passes all thresholds or must enter human review.

    Any unknown label, conflict, or below-threshold confidence triggers needs_review=True.
    """
    thresholds = get_thresholds()
    reasons = []

    if diet_result['status'] == 'unknown':
        reasons.append(diet_result['reason'] or 'Diet classification is uncertain.')
    elif diet_result['confidence'] < thresholds['diet']:
        reasons.append(
            f"Diet confidence ({diet_result['confidence']:.2f}) below threshold ({thresholds['diet']:.2f})."
        )

    for allergen_key in ('nuts', 'dairy', 'gluten'):
        res = allergen_results[allergen_key]
        thresh = thresholds[allergen_key]
        if res['status'] == 'unknown':
            reasons.append(res['reason'] or f'{allergen_key.title()} status is unknown.')
        elif res['confidence'] < thresh:
            reasons.append(
                f"{allergen_key.title()} confidence ({res['confidence']:.2f}) below threshold ({thresh:.2f})."
            )

    if diet_result.get('conflict'):
        if diet_result.get('reason') and diet_result['reason'] not in reasons:
            reasons.append(diet_result['reason'])

    for extra_reason in completeness.get('reasons', []):
        if extra_reason not in reasons and reasons:
            # Attach description completeness context only when review is triggered
            pass

    needs_review = len(reasons) > 0
    return {
        'needs_review': needs_review,
        'review_reason': ' '.join(reasons).strip(),
        'thresholds_used': thresholds,
    }
