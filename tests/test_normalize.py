from plumbline.normalize import FUZZY_MIN, norm, score


def test_norm_strips_and_fixes_ocr():
    assert norm("cvhf-091O") == norm("CVHF 0910") == "CVHF0910"


def test_norm_keeps_letters_outside_digit_context():
    assert norm("ATC-0910-W") == "ATC0910W"
    assert norm("HP-G2500") == "HPG2500"


def test_score_exact_after_norm():
    assert score("CVHF-0910", "cvhf 0910") == 1.0


def test_different_model_below_threshold():
    assert score("CVHF-0910", "CVHF-0770") < FUZZY_MIN
    assert score("ATC-0910-W", "ATC-0640-W") < FUZZY_MIN
    assert score("BP-VS200", "BP-VS150") < FUZZY_MIN


def test_empty_scores_zero():
    assert score(None, "X") == 0.0
    assert score("", "X") == 0.0


def test_one_digit_difference_is_a_different_model():
    assert score("VP-PDU300", "VP-PDU350") < FUZZY_MIN


def test_letter_ocr_slip_still_links():
    assert score("HA-CW150", "HA-CW15O") == 1.0
    assert score("KE-SB4000", "KE SB 4OOO") == 1.0


def test_non_latin_letters_are_kept():
    assert norm("ВГС-375/49-28") == "ВГС3754928"
    assert score("ВГС-375/49-28", "375-49-28") < FUZZY_MIN


def test_label_word_around_model_still_links():
    assert score("FRAME MS 711-2", "MS 711-2") >= FUZZY_MIN
    assert score("(P) 1450758-01-E", "1450758-01-E") >= FUZZY_MIN


def test_containment_needs_same_digits_and_a_digit():
    assert score("MS 711-2 X", "MS 711-3") < FUZZY_MIN   # digits differ
    assert score("TSA TYPE", "TSA") < FUZZY_MIN           # no digit: exact read required
