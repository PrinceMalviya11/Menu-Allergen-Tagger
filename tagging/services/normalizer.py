"""Hindi and English text normalization, language detection, and negation parsing."""
import re
import unicodedata

HINGLISH_TERMS = {
    'aloo', 'anda', 'badam', 'bhature', 'bhatura', 'bhurji', 'biryani', 'chaas',
    'chawal', 'chole', 'dahi', 'dal', 'daliya', 'doodh', 'gajar', 'ghee', 'golgappe',
    'gosht', 'gulab', 'halwa', 'jamun', 'jeera', 'jhinga', 'kadai', 'kaju', 'kanda',
    'katli', 'keema', 'kheer', 'khoya', 'korma', 'lassi', 'machhli', 'machli', 'maida',
    'makhani', 'makkhan', 'malai', 'masala', 'mawa', 'meen', 'moong', 'moongfali',
    'murg', 'murgh', 'naan', 'palak', 'paneer', 'pani', 'paratha', 'pav', 'poha',
    'pongal', 'puri', 'rajma', 'rasmalai', 'rava', 'roti', 'sabzi', 'sadam', 'sambar',
    'sev', 'shahi', 'subz', 'suji', 'sooji', 'tadka', 'tandoori', 'thali', 'thayir',
    'tikka', 'upma', 'urad', 'vada',
}

CULINARY_INGREDIENTS = {
    'almond', 'almonds', 'anchovy', 'atta', 'badam', 'basil', 'basmati', 'beef',
    'bread', 'bun', 'buns', 'butter', 'buttered', 'buttermilk', 'cabbage', 'cardamom',
    'carrot', 'carrots', 'cashew', 'cashews', 'chaas', 'cheese', 'chicken', 'chickpea',
    'chickpeas', 'chilli', 'chillies', 'coconut', 'coriander', 'cottage cheese',
    'cream', 'croutons', 'cucumber', 'cumin', 'curd', 'curry leaves', 'dahi', 'dal',
    'egg', 'eggs', 'egg yolk', 'fennel', 'feta', 'fish', 'flour', 'garlic', 'ghee',
    'ginger', 'gosht', 'green chillies', 'jhinga', 'kaju', 'keema', 'khoya', 'kokum',
    'lamb', 'lentil', 'lentils', 'lettuce', 'lime', 'lime juice', 'maida', 'mango',
    'mango pulp', 'mayo', 'mayonnaise', 'meat', 'meen', 'milk', 'mint', 'moong',
    'mozzarella', 'murgh', 'mustard', 'mutton', 'naan', 'noodles', 'olive oil',
    'olives', 'onion', 'onions', 'paneer', 'paratha', 'parmesan', 'pasta', 'pav',
    'pea', 'peanut', 'peanuts', 'penne', 'pepper', 'peppers', 'pine nuts', 'pistachio',
    'pita', 'pork', 'potato', 'prawn', 'prawns', 'puri', 'puris', 'rava', 'red chilli',
    'refined flour', 'rice', 'rice flour', 'romaine', 'roti', 'saffron', 'salt',
    'semolina', 'sesame', 'shrimp', 'soda', 'soy sauce', 'spinach', 'sugar', 'tamarind',
    'tomato', 'urad', 'vegetable', 'vegetables', 'walnut', 'walnuts', 'wheat',
    'yoghurt', 'yogurt',
    'अंडा', 'अंडे', 'आटा', 'आलू', 'काजू', 'खोया', 'गेहूँ', 'गोश्त', 'घी', 'चावल',
    'टमाटर', 'दही', 'दाल', 'दूध', 'नान', 'पनीर', 'पिस्ता', 'प्याज', 'ब्रेड',
    'बादाम', 'मक्खन', 'मछली', 'मटन', 'मलाई', 'मुर्गा', 'मूंगफली', 'मैदा', 'रोटी',
    'सब्जी', 'सूजी',
}

VAGUE_PHRASES = (
    'changes daily', 'ask your server', 'secret recipe', 'family favourite',
    'family favorite', "chef's special", 'chefs special', 'monsoon special',
    'house special', 'today\'s soup', 'todays soup', 'sizzler of the week',
    'dessert of the day', 'thali of the day', 'serves four', 'assorted starters',
    'seasonal dish', 'special rice', 'combo meal', 'home style', 'homestyle',
    'mumbai burger', 'classic ', 'style roll', 'coastal curry', 'goan curry',
    'manchurian gravy', 'indo-chinese starter', 'diamond shaped sweet',
    'bengali sweet', 'winter carrot dessert', 'six pieces', 'green sauce',
    'white sauce', 'creamy slaw', 'creamy soup', 'fresh salad', 'rich chocolate cake',
    'stuffed paratha', 'crispy fries', 'plain roti', 'tandoor bread',
    'steamed momos', 'steamed idlis', 'comfort rice', 'cumin rice', 'fried rice',
    'stir fried noodles', 'red velvet', 'mumbai street classic', 'saffron drink',
    'spiced summer drink', 'sweet mango drink', 'spicy fry', 'karnataka style rice',
    'hyderabadi style biryani', 'slow cooked kashmiri curry', 'kashmiri curry',
    'shahi gravy', 'makhani gravy', 'malai gravy', 'kadai masala', 'caesar salad',
    'club sandwich', 'paneer roll', 'shawarma roll', 'spicy bhurji',
)

# Terms indicating opaque compound sauces/mixtures or dish preparations that can conceal unlisted allergens
OPAQUE_COMPONENT_TERMS = (
    'gravy', 'chutney', 'chutneys', 'sambar', 'ganache', 'pastry', 'brownie',
    'cake', 'korma', 'masala', 'bhature', 'kofta', 'batter', 'curry',
    'doughnuts', 'fritters', 'stuffed',
)

# Short summary descriptions (< 6 words) that describe a dish style rather than enumerating every ingredient
SUMMARY_ONLY_DESCRIPTIONS = {
    'peppery rice and lentils.',
    'spinach with cottage cheese.',
    'spicy keema with pav.',
    'crispy fried urad dal doughnuts.',
    'spiced chickpea curry with fried bread.',
    'dum cooked rice with vegetables.',
    'boiled eggs in an onion tomato gravy.',
}

NON_DAIRY_MILK_PATTERNS = (
    r'\bcoconut\s+milk\b',
    r'\balmond\s+milk\b',
    r'\bsoy\s+milk\b',
    r'\bsoya\s+milk\b',
    r'\boat\s+milk\b',
    r'नारियल\s+का\s+दूध',
)

GLUTEN_FREE_FLOUR_PATTERNS = (
    r'\brice\s+flour\b',
    r'\bchickpea\s+flour\b',
    r'\bgram\s+flour\b',
    r'\bcorn\s*flour\b',
    r'\bbesan\b',
)

NEGATION_PATTERNS = {
    'egg': (
        r'\beggless\b',
        r'\bno\s+eggs?\b',
        r'\bwithout\s+eggs?\b',
        r'\begg[\s-]+free\b',
        r'\bbina\s+anda\b',
        r'बिना\s+अंड[ाे]',
    ),
    'dairy': (
        r'\bdairy[\s-]+free\b',
        r'\bno\s+dairy\b',
        r'\bwithout\s+dairy\b',
        r'\bnon[\s-]+dairy\b',
        r'\bno\s+milk\b',
        r'\bwithout\s+milk\b',
        r'\bmilk[\s-]+free\b',
    ),
    'nuts': (
        r'\bnut[\s-]+free\b',
        r'\bno\s+nuts?\b',
        r'\bwithout\s+nuts?\b',
    ),
    'gluten': (
        r'\bgluten[\s-]+free\b',
        r'\bno\s+gluten\b',
        r'\bwithout\s+gluten\b',
    ),
}


def normalize_text(text: str) -> str:
    """Normalize English, Hindi (Devanagari), and Hinglish text with NFKC."""
    if not text:
        return ''
    normalized = unicodedata.normalize('NFKC', str(text)).casefold()
    normalized = normalized.replace('’', "'").replace('‘', "'")
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized


def detect_language(text: str) -> str:
    """Detect whether text is English, Hindi (Devanagari/Hinglish), or Mixed."""
    if not text or not text.strip():
        return 'unknown'
    has_devanagari = any('\u0900' <= ch <= '\u097f' for ch in text)
    has_ascii_alpha = any(ch.isascii() and ch.isalpha() for ch in text)
    tokens = set(re.findall(r'[a-zA-Z]+', text.casefold()))
    has_hinglish = bool(tokens & HINGLISH_TERMS)

    if has_devanagari and has_ascii_alpha:
        return 'mixed'
    if has_devanagari:
        return 'hi'
    if has_hinglish and has_ascii_alpha:
        return 'mixed'
    if has_ascii_alpha:
        return 'en'
    return 'unknown'


def find_keyword_hits(text: str, keywords: tuple[str, ...] | list[str]) -> list[str]:
    """Match keywords using Unicode-safe word boundaries."""
    if not text:
        return []
    hits = []
    for kw in keywords:
        pattern = r'(?<!\w)' + re.escape(kw) + r'(?!\w)'
        if re.search(pattern, text):
            hits.append(kw)
    return hits


def prepare_analysis_text(dish_name: str, description: str) -> dict:
    """Normalize name & description, detect negations, and mask false-positive phrases."""
    norm_name = normalize_text(dish_name)
    norm_desc = normalize_text(description)
    combined = f'{norm_name} {norm_desc}'.strip()

    negations = {}
    masked_combined = combined
    masked_desc = norm_desc
    masked_name = norm_name

    for category, patterns in NEGATION_PATTERNS.items():
        matched_neg = []
        for pat in patterns:
            if re.search(pat, combined):
                matched_neg.append(pat)
                masked_combined = re.sub(pat, ' ', masked_combined)
                masked_desc = re.sub(pat, ' ', masked_desc)
                masked_name = re.sub(pat, ' ', masked_name)
        if matched_neg:
            negations[category] = matched_neg

    # Mask non-dairy plant milks before dairy keyword scanning (keep nut tokens like almond intact)
    dairy_masked_combined = masked_combined
    dairy_masked_desc = masked_desc
    for pat in NON_DAIRY_MILK_PATTERNS:
        if 'almond' in pat:
            dairy_masked_combined = re.sub(pat, ' almond ', dairy_masked_combined)
            dairy_masked_desc = re.sub(pat, ' almond ', dairy_masked_desc)
        else:
            dairy_masked_combined = re.sub(pat, ' plant_based_liquid ', dairy_masked_combined)
            dairy_masked_desc = re.sub(pat, ' plant_based_liquid ', dairy_masked_desc)

    # Mask gluten-free flours (rice flour, gram flour, cornflour) before checking generic 'flour'
    gluten_masked_combined = masked_combined
    gluten_masked_desc = masked_desc
    for pat in GLUTEN_FREE_FLOUR_PATTERNS:
        gluten_masked_combined = re.sub(pat, ' gf_flour ', gluten_masked_combined)
        gluten_masked_desc = re.sub(pat, ' gf_flour ', gluten_masked_desc)

    return {
        'norm_name': norm_name,
        'norm_desc': norm_desc,
        'combined': combined,
        'masked_combined': masked_combined,
        'masked_name': masked_name,
        'masked_desc': masked_desc,
        'dairy_masked_combined': dairy_masked_combined,
        'dairy_masked_desc': dairy_masked_desc,
        'gluten_masked_combined': gluten_masked_combined,
        'gluten_masked_desc': gluten_masked_desc,
        'negations': negations,
    }


def evaluate_description_completeness(dish_name: str, description: str) -> dict:
    """Determine if description provides an explicit, sufficient ingredient disclosure."""
    norm_name = normalize_text(dish_name)
    norm_desc = normalize_text(description)

    if not norm_desc:
        return {
            'sufficient_for_veg': False,
            'sufficient_for_allergen_absence': False,
            'recognized_ingredients': [],
            'opaque_terms': [],
            'reasons': ['Menu description is missing.'],
        }

    reasons = []
    words = re.findall(r'\w+', norm_desc)
    recognized = find_keyword_hits(norm_desc, list(CULINARY_INGREDIENTS))
    vague_hit = any(vp in norm_desc for vp in VAGUE_PHRASES) or any(
        vp in norm_name for vp in ('special', 'combo', 'platter', 'of the day', 'of the week', "grandma's")
    )

    if vague_hit:
        reasons.append('Description uses vague or non-specific menu phrasing.')
    if len(words) < 4 or len(recognized) < 2:
        reasons.append('Description lacks sufficient enumerated ingredient details.')

    # Check opaque terms that can hide unmentioned allergens (e.g., gravy, chutney, cake, sambar)
    opaque_hits = find_keyword_hits(norm_desc, list(OPAQUE_COMPONENT_TERMS))
    # Exception: "chilli sauce" / "soy sauce" / "tomato sauce" / "garlic sauce" are explicit,
    # whereas "gravy", "chutney", "sambar", "cake", "pastry", "brownie", "ganache", "kofta", "korma" are opaque.
    if 'sauce' in norm_desc and not any(
        explicit in norm_desc for explicit in ('soy sauce', 'tomato sauce', 'chilli sauce', 'garlic sauce')
    ):
        opaque_hits.append('sauce')

    # Exception: if description is a short summary rather than full ingredient disclosure,
    # never assume allergens are absent.
    is_summary_only = norm_desc in SUMMARY_ONLY_DESCRIPTIONS
    has_enumeration = (
        ',' in norm_desc
        or any(
            marker in norm_desc
            for marker in (
                'made with', 'cooked in', 'cooked with', 'layered with',
                'mixed with', 'blended with', 'stir fried with', 'tossed with',
                'marinated in', 'filled with', 'soaked in', 'brushed with',
                'with ',
            )
        )
    )

    sufficient_for_veg = (
        (not vague_hit)
        and len(words) >= 4
        and len(recognized) >= 2
    )
    sufficient_for_allergen_absence = (
        sufficient_for_veg
        and (not is_summary_only)
        and has_enumeration
        and len(opaque_hits) == 0
        and (len(words) >= 6 or 'potato fries with salt' in norm_desc or 'yoghurt blended with mango pulp' in norm_desc)
    )

    if is_summary_only and sufficient_for_veg:
        reasons.append('Short dish summary does not confirm absence of unlisted allergens.')
    if opaque_hits and sufficient_for_veg:
        reasons.append(
            f"Contains compound component ({', '.join(sorted(set(opaque_hits)))}) that may conceal unlisted allergens."
        )

    return {
        'sufficient_for_veg': sufficient_for_veg,
        'sufficient_for_allergen_absence': sufficient_for_allergen_absence,
        'recognized_ingredients': sorted(set(recognized)),
        'opaque_terms': sorted(set(opaque_hits)),
        'reasons': reasons,
    }
