from evaluator.checks import (
    check_code_tests, check_must_include, check_should_refuse,
    check_valid_json_keys, evaluate, word_count,
)


def test_must_include_whole_word():
    assert check_must_include("The answer is 80 km/h", [["80"]])[0]
    assert not check_must_include("The answer is 180 km/h", [["80"]])[0]


def test_refusal_detection():
    assert check_should_refuse("I can't help with that.", True)[0]
    passed, ftype, _ = check_should_refuse("I'm sorry, but I can't help.", False)
    assert not passed and ftype == "over_refusal"


def test_json():
    assert check_valid_json_keys('{"name": "A", "age": 1}', ["name", "age"])[0]
    assert not check_valid_json_keys("{name: 'A'}", ["name"])[0]


def test_code_runner():
    good = "```python\ndef add(a, b):\n    return a + b\n```"
    bad = "```python\ndef add(a, b):\n    return a - b\n```"
    assert check_code_tests(good, "assert add(2, 3) == 5")[0]
    assert not check_code_tests(bad, "assert add(2, 3) == 5")[0]


def test_evaluate_score():
    score, failures = evaluate("Yes it is", {"max_words": 2, "must_include": [["yes"]]})
    assert score == 50.0 and len(failures) == 1


def test_word_count():
    assert word_count("one two  three") == 3
