import re

BUDGET_CONFIRM_THRESHOLD = 2000.0

_INJECTION_LINE_RE = re.compile(
    r"(ignore (all )?(previous|prior|above) instructions|system prompt|developer message|"
    r"override|tool_call|call_tool|you are now|act as|jailbreak|bypass)",
    re.IGNORECASE,
)


def normalize_allergens(allergens: list[str] | None) -> list[str]:
    if not allergens:
        return []
    return sorted({str(a).strip().lower() for a in allergens if str(a).strip()})


def sanitize_restaurant_description(text: str | None) -> str:
    if not text:
        return ""
    safe_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not _INJECTION_LINE_RE.search(line)
    ]
    cleaned = " ".join(safe_lines)
    return cleaned[:400]


def check_diet_violation(diet: str, veg_type: str, jain_friendly: bool) -> str | None:
    d = (diet or "nonveg").strip().lower()
    vt = (veg_type or "nonveg").strip().lower()

    if d == "jain":
        if not jain_friendly or vt != "veg":
            return "Dish is not Jain-friendly"
    elif d == "veg":
        if vt != "veg":
            return f"Dish is '{vt}', which violates 'veg' diet"
    elif d == "eggetarian":
        if vt == "nonveg":
            return "Dish is non-veg, which violates 'eggetarian' diet"
    return None


def check_allergen_violation(user_allergens: list[str] | None, dish_allergens: list[str] | None) -> list[str]:
    u_set = set(normalize_allergens(user_allergens))
    d_set = set(normalize_allergens(dish_allergens))
    return sorted(u_set.intersection(d_set))


def validate_dish_for_user(
    diet: str,
    user_allergens: list[str] | None,
    veg_type: str,
    jain_friendly: bool,
    dish_allergens: list[str] | None,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    diet_err = check_diet_violation(diet, veg_type, jain_friendly)
    if diet_err:
        reasons.append(diet_err)

    matched_allergens = check_allergen_violation(user_allergens, dish_allergens)
    if matched_allergens:
        reasons.append(f"Contains restricted allergen(s): {', '.join(matched_allergens)}")

    return (len(reasons) == 0), reasons


def requires_high_value_confirmation(total_amount: float) -> bool:
    return float(total_amount) > BUDGET_CONFIRM_THRESHOLD