"""AI Diet Classification Engine supporting English, Hindi, and Hinglish menus."""
from functools import lru_cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .normalizer import find_keyword_hits

MEAT_FISH_KEYWORDS = (
    'chicken', 'murgh', 'murg', 'mutton', 'gosht', 'lamb', 'keema', 'fish',
    'machhli', 'machli', 'meen', 'anchovy', 'anchovies', 'prawn', 'prawns',
    'jhinga', 'shrimp', 'meat', 'beef', 'pork', 'bacon', 'crab', 'seafood',
    'मुर्गा', 'मुर्ग', 'मटन', 'गोश्त', 'कीमा', 'मछली', 'झींगा', 'मांस',
)

EGG_KEYWORDS = (
    'egg', 'eggs', 'egg yolk', 'anda', 'omelette', 'omelet',
    'अंडा', 'अंडे',
)

AMBIGUOUS_EGG_KEYWORDS = (
    'mayonnaise', 'mayo',
)

VEG_EVIDENCE_KEYWORDS = (
    'paneer', 'cottage cheese', 'aloo', 'potato', 'dal', 'lentil', 'lentils',
    'moong', 'urad', 'rice', 'basmati', 'vegetable', 'vegetables', 'sabzi',
    'gobi', 'chana', 'chickpea', 'chickpeas', 'rajma', 'doodh', 'milk',
    'dahi', 'curd', 'yogurt', 'yoghurt', 'ghee', 'butter', 'cheese',
    'mozzarella', 'parmesan', 'feta', 'cream', 'malai', 'khoya', 'carrot',
    'carrots', 'spinach', 'palak', 'cucumber', 'tomato', 'olives', 'olive oil',
    'peanut', 'peanuts', 'almond', 'almonds', 'cashew', 'cashews', 'pine nuts',
    'walnut', 'sesame', 'basil', 'lime', 'mango', 'flour', 'semolina', 'wheat',
    'maida', 'atta', 'noodles', 'pasta', 'penne', 'cabbage', 'onion', 'onions',
    'poha', 'flattened rice', 'tamarind', 'coconut', 'kokum', 'soda', 'sugar',
    'salt', 'spices', 'cumin', 'mustard', 'curry leaves', 'saffron', 'cardamom',
    'पनीर', 'आलू', 'दाल', 'सब्जी', 'दूध', 'दही', 'चावल', 'टमाटर', 'मक्खन', 'घी',
)

PROTOTYPE_CORPUS = [
    ('non-veg', 'chicken murgh mutton gosht keema fish machhli meen prawn jhinga anchovy meat seafood'),
    ('egg', 'egg eggs egg yolk anda omelette bhurji scrambled boiled eggs'),
    ('veg', 'paneer aloo dal lentils rice vegetables spinach palak curd yoghurt milk ghee butter cheese flour'),
]


@lru_cache(maxsize=1)
def _get_tfidf_prototypes():
    labels = [label for label, _ in PROTOTYPE_CORPUS]
    docs = [doc for _, doc in PROTOTYPE_CORPUS]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(docs)
    return vectorizer, matrix, labels


def _sklearn_similarity_signal(text: str) -> dict:
    """Compute TF-IDF cosine similarity against curated diet prototypes (auxiliary check only)."""
    if not text:
        return {'top_label': 'unknown', 'scores': {}}
    vectorizer, proto_matrix, labels = _get_tfidf_prototypes()
    vec = vectorizer.transform([text])
    sims = cosine_similarity(vec, proto_matrix)[0]
    scores = {label: round(float(score), 4) for label, score in zip(labels, sims)}
    best_idx = int(sims.argmax())
    best_score = float(sims[best_idx])
    top_label = labels[best_idx] if best_score >= 0.15 else 'unknown'
    return {'top_label': top_label, 'scores': scores}


def classify_diet(analysis: dict, completeness: dict) -> dict:
    """
    Classify dish diet as 'veg', 'egg', 'non-veg', or 'unknown'.

    Rules:
    - Meat or fish takes highest precedence -> 'non-veg'.
    - Non-negated egg without meat/fish -> 'egg'.
    - Mayonnaise/mayo without eggless/vegan confirmation -> conflict ('unknown').
    - Never assume 'veg' based solely on dish name when description lacks evidence.
    """
    masked_combined = analysis['masked_combined']
    masked_desc = analysis['masked_desc']
    masked_name = analysis['masked_name']
    negations = analysis['negations']

    meat_desc_hits = find_keyword_hits(masked_desc, MEAT_FISH_KEYWORDS)
    meat_name_hits = find_keyword_hits(masked_name, MEAT_FISH_KEYWORDS)
    meat_hits = sorted(set(meat_desc_hits + meat_name_hits))

    egg_desc_hits = find_keyword_hits(masked_desc, EGG_KEYWORDS)
    egg_name_hits = find_keyword_hits(masked_name, EGG_KEYWORDS)
    egg_hits = sorted(set(egg_desc_hits + egg_name_hits))

    mayo_hits = find_keyword_hits(masked_combined, AMBIGUOUS_EGG_KEYWORDS)
    veg_desc_hits = find_keyword_hits(masked_desc, VEG_EVIDENCE_KEYWORDS)
    veg_name_hits = find_keyword_hits(masked_name, VEG_EVIDENCE_KEYWORDS)

    tfidf_signal = _sklearn_similarity_signal(masked_combined)
    evidence = {
        'meat_fish_hits': meat_hits,
        'egg_hits': egg_hits,
        'ambiguous_egg_hits': mayo_hits,
        'veg_description_hits': veg_desc_hits,
        'veg_name_hits': veg_name_hits,
        'negations': negations.get('egg', []),
        'tfidf_auxiliary': tfidf_signal,
    }

    # Rule 1: Meat or fish -> non-veg
    if meat_hits:
        confidence = 0.96 if meat_desc_hits else 0.91
        return {
            'status': 'non-veg',
            'confidence': confidence,
            'evidence': evidence,
            'conflict': False,
            'reason': '',
        }

    # Rule 2: Egg (not negated) and no meat/fish -> egg
    if egg_hits:
        confidence = 0.95 if egg_desc_hits else 0.90
        return {
            'status': 'egg',
            'confidence': confidence,
            'evidence': evidence,
            'conflict': False,
            'reason': '',
        }

    # Conflict check: mayonnaise / mayo without explicit eggless/vegan confirmation
    is_vegan = 'vegan' in analysis['combined']
    if mayo_hits and 'egg' not in negations and not is_vegan:
        return {
            'status': 'unknown',
            'confidence': 0.40,
            'evidence': evidence,
            'conflict': True,
            'reason': (
                f"Ambiguous ingredient ({', '.join(mayo_hits)}) may contain egg "
                f"without eggless/vegan confirmation."
            ),
        }

    # Rule 5 & 6: Do not assume vegetarian from dish name alone; require sufficient description
    if completeness['sufficient_for_veg'] and veg_desc_hits:
        # Auxiliary sklearn conflict check: if TF-IDF leans non-veg/egg strongly while rules say veg
        top_aux = tfidf_signal['top_label']
        if top_aux in ('non-veg', 'egg') and tfidf_signal['scores'].get(top_aux, 0) > 0.35:
            return {
                'status': 'unknown',
                'confidence': 0.55,
                'evidence': evidence,
                'conflict': True,
                'reason': f'Auxiliary NLP similarity flagged potential {top_aux} conflict.',
            }
        confidence = 0.92 if 'egg' in negations or is_vegan else 0.90
        return {
            'status': 'veg',
            'confidence': confidence,
            'evidence': evidence,
            'conflict': False,
            'reason': '',
        }

    # Insufficient evidence (empty or vague description, even if name has 'Veg' or 'Paneer')
    reason = (
        'Insufficient ingredient evidence in description for diet classification; '
        'never assuming vegetarian from dish name alone.'
    )
    if not analysis['norm_desc']:
        reason = 'Menu description is missing; diet cannot be safely confirmed.'

    return {
        'status': 'unknown',
        'confidence': 0.35 if veg_name_hits else 0.0,
        'evidence': evidence,
        'conflict': False,
        'reason': reason,
    }
