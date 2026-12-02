from plumbline.evalscore import score_cases


def test_scores():
    rows = [
        (["MATCH"], ["MATCH"]),
        (["WRONG_LOCATION"], ["MATCH"]),           # dangerous: real problem called fine
        (["SHORT", "MATCH"], ["SHORT", "MATCH"]),
        (["NOT_APPROVED"], ["CANNOT_MATCH"]),      # safe miss: handed to a person
    ]
    s = score_cases(rows)
    assert s["per_code"]["MATCH"] == {"tp": 2, "fp": 1, "fn": 0, "precision": 2 / 3, "recall": 1.0}
    assert s["per_code"]["WRONG_LOCATION"]["recall"] == 0.0
    assert s["false_match"] == 1
    assert s["cannot_match_rate"] == 1 / 5
    assert s["exact_cases"] == 2 and s["cases"] == 4


def test_false_hold_review_and_errors_are_counted():
    s = score_cases([(["MATCH"], ["WRONG_LOCATION"]), (["MATCH"], ["CANNOT_MATCH"]), (["SHORT"], ["ERROR"]),
                     (["NOT_APPROVED"], ["SPEC_DEVIATION"])])
    assert (s["false_hold"], s["false_review"], s["errors"], s["false_match"]) == (1, 1, 1, 0)
