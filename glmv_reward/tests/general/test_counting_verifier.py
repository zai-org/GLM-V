# python3 -m pytest tests/verifiers/test_counting_verifier.py
import pytest

from glmv_reward.verifiers import CountingVerifier


@pytest.mark.parametrize(
    "answer, label, expected",
    [
        ("001", "1.00", 1.0),
        ("２.0", "2", 1.0),
        ("①", "1", 0.0),
        ("2", "²", 0.0),
        ("0" * 5000 + "3", "3", 1.0),
        ("1.25", "1", 0.0),
        ("1e2", "100", 0.0),
    ],
)
def test_count_comparison_without_llm(answer: str, label: str, expected: float) -> None:
    verifier = CountingVerifier(enable_llm_judge_fallback=False)
    assert verifier.judge(answer, label) == expected


def test_extract_correct_format_strict(counting_verifier):
    response = "<think>The answer is 1+x.</think><|begin_of_box|>1+x<|end_of_box|>"
    assert counting_verifier.extract_answer(response) == "1+x"


def test_extract_no_box_strict(counting_verifier):
    response = "<think>The answer is 1+x.</think>1+x"
    assert counting_verifier.extract_answer(response) is None


def test_extract_multiple_boxes_strict(counting_verifier):
    response = "<think>...</think><|begin_of_box|>1<|end_of_box|><|begin_of_box|>2<|end_of_box|>"
    assert counting_verifier.extract_answer(response) is None


def test_extract_no_think_tag(counting_verifier):  # Behavior is same for non-strict
    response = "<|begin_of_box|>1+x<|end_of_box|>"
    assert counting_verifier.extract_answer(response) is None


def test_extract_malformed_think_tag_strict(counting_verifier):
    response_nested = "<think><answer>Nested <think>...</think></think><|begin_of_box|>1+x<|end_of_box|>"
    assert counting_verifier.extract_answer(response_nested) is None


def test_judge_badcase(counting_verifier):
    assert counting_verifier.judge("two.", "22") == 0.0
    assert counting_verifier.judge("2", "22") == 0.0
    assert counting_verifier.judge("one", "11") == 0.0
    assert counting_verifier.judge("one", "11.") == 0.0
    assert counting_verifier.judge("one", "11.0") == 0.0
    assert counting_verifier.judge("one", "11.0") == 0.0
