from auth.passwords import meets_policy, strength_score

POLICY = {"required_classes": ["lower", "upper", "digit"], "min_length": 8}


def test_strength_score_partial():
    assert strength_score("abcdefgh", POLICY) == 0.33


def test_meets_policy():
    assert meets_policy("Abcdefg1", POLICY)
    assert not meets_policy("abcdefg1", POLICY)
