"""Independent allergen detection services for Nuts, Dairy, and Gluten."""
from .normalizer import find_keyword_hits

NUTS_KEYWORDS = (
    'almond', 'almonds', 'badam', 'cashew', 'cashews', 'kaju', 'peanut', 'peanuts',
    'moongfali', 'walnut', 'walnuts', 'akhrot', 'pistachio', 'pistachios', 'pista',
    'pine nut', 'pine nuts', 'hazelnut', 'hazelnuts', 'pecan', 'pecans',
    'macadamia', 'nut', 'nuts',
    'बादाम', 'काजू', 'मूंगफली', 'अखरोट', 'पिस्ता',
)

DAIRY_KEYWORDS = (
    'milk', 'butter', 'buttered', 'buttermilk', 'chaas', 'lassi', 'cheese',
    'mozzarella', 'parmesan', 'feta', 'cream', 'creamy', 'malai', 'paneer',
    'cottage cheese', 'curd', 'dahi', 'yogurt', 'yoghurt', 'ghee', 'khoya',
    'mawa', 'milk solids',
    'दूध', 'मक्खन', 'दही', 'घी', 'पनीर', 'मलाई', 'खोया',
)

GLUTEN_KEYWORDS = (
    'wheat', 'maida', 'atta', 'refined flour', 'flour', 'semolina', 'rava',
    'suji', 'sooji', 'bread', 'naan', 'roti', 'paratha', 'pav', 'bun', 'buns',
    'pita', 'puri', 'puris', 'bhature', 'bhatura', 'croutons', 'noodles',
    'pasta', 'penne', 'spaghetti', 'macaroni', 'crust', 'soy sauce', 'sev',
    'गेहूँ', 'मैदा', 'आटा', 'रोटी', 'नान', 'सूजी', 'ब्रेड',
)

# Dishes that frequently include hidden nuts even when omitted from basic descriptions
HIDDEN_NUT_RISK_TERMS = ('biryani', 'korma', 'shahi', 'halwa', 'kheer', 'katli', 'barfi', 'pesto')


def _detect_single_allergen(
    allergen_key: str,
    keywords: tuple[str, ...],
    combined_text: str,
    desc_text: str,
    name_text: str,
    negations: dict,
    completeness: dict,
    raw_combined: str,
) -> dict:
    """Detect a single allergen independently with conservative absence rules."""
    desc_hits = find_keyword_hits(desc_text, keywords)
    name_hits = find_keyword_hits(name_text, keywords)
    all_hits = sorted(set(desc_hits + name_hits))

    negation_hits = negations.get(allergen_key, [])
    is_vegan_dairy_free = allergen_key == 'dairy' and (
        'vegan' in raw_combined and ('dairy' in negations or 'dairy free' in raw_combined)
    )

    if all_hits:
        confidence = 0.96 if desc_hits else 0.88
        return {
            'status': 'yes',
            'confidence': confidence,
            'evidence': all_hits,
            'reason': '',
        }

    if negation_hits or is_vegan_dairy_free:
        return {
            'status': 'no',
            'confidence': 0.92,
            'evidence': negation_hits or ['vegan/dairy-free'],
            'reason': '',
        }

    # Check if description explicitly enumerates all ingredients without opaque compounds
    if completeness['sufficient_for_allergen_absence']:
        if allergen_key == 'nuts' and any(term in raw_combined for term in HIDDEN_NUT_RISK_TERMS):
            return {
                'status': 'unknown',
                'confidence': 0.40,
                'evidence': [],
                'reason': f'Nuts cannot be ruled out for {allergen_key}-risk dish category without explicit confirmation.',
            }
        return {
            'status': 'no',
            'confidence': 0.88,
            'evidence': ['explicit_ingredient_list_without_' + allergen_key],
            'reason': '',
        }

    return {
        'status': 'unknown',
        'confidence': 0.0,
        'evidence': [],
        'reason': f'Insufficient evidence to confirm absence of {allergen_key}.',
    }


def detect_allergens(analysis: dict, completeness: dict) -> dict:
    """Run independent detectors for nuts, dairy, and gluten."""
    negations = analysis['negations']
    raw_combined = analysis['combined']

    nuts = _detect_single_allergen(
        allergen_key='nuts',
        keywords=NUTS_KEYWORDS,
        combined_text=analysis['masked_combined'],
        desc_text=analysis['masked_desc'],
        name_text=analysis['masked_name'],
        negations=negations,
        completeness=completeness,
        raw_combined=raw_combined,
    )

    dairy = _detect_single_allergen(
        allergen_key='dairy',
        keywords=DAIRY_KEYWORDS,
        combined_text=analysis['dairy_masked_combined'],
        desc_text=analysis['dairy_masked_desc'],
        name_text=analysis['masked_name'],
        negations=negations,
        completeness=completeness,
        raw_combined=raw_combined,
    )

    gluten = _detect_single_allergen(
        allergen_key='gluten',
        keywords=GLUTEN_KEYWORDS,
        combined_text=analysis['gluten_masked_combined'],
        desc_text=analysis['gluten_masked_desc'],
        name_text=analysis['masked_name'],
        negations=negations,
        completeness=completeness,
        raw_combined=raw_combined,
    )

    return {
        'nuts': nuts,
        'dairy': dairy,
        'gluten': gluten,
    }
