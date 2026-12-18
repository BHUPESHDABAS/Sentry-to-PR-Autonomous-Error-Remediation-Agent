"""Password strength scoring against an org's password policy."""
import string

CLASSES = {
    "lower": set(string.ascii_lowercase),
    "upper": set(string.ascii_uppercase),
    "digit": set(string.digits),
    "symbol": set(string.punctuation),
}


def strength_score(password, policy):
    """Fraction (0..1) of the policy's required character classes present.

    Orgs may configure a policy with an empty ``required_classes`` list.
    """
    required = policy["required_classes"]
    matched = sum(1 for cls in required if set(password) & CLASSES[cls])
    return round(matched / len(required), 2)


def meets_policy(password, policy):
    return len(password) >= policy.get("min_length", 8) and strength_score(password, policy) == 1.0
