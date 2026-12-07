"""Regression tests: get_grounding_results must parse the model's answer text.

Run from the skill directory:
    python -m pytest tests/test_grounding_response_parsing.py -v
"""

import os
import sys
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

# Stub heavyweight optional dependencies that are irrelevant to parsing.
for _mod in ("decord", "cv2", "matplotlib", "matplotlib.pyplot"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

import glm_grounding_cli  # noqa: E402

DETECTION_ANSWER = (
    '[{"label": "dog", "bbox_2d": [120, 300, 450, 880]}, '
    '{"label": "cat", "bbox_2d": [500, 310, 760, 870]}]'
)
MOT_ANSWER = (
    '{"0": [{"label": "car-1", "bbox_2d": [100, 150, 200, 250]}], '
    '"1": [{"label": "car-1", "bbox_2d": [110, 150, 210, 250]}]}'
)


def _chat_response(content, reasoning=None):
    message = {"role": "assistant", "content": content}
    if reasoning is not None:
        message["reasoning_content"] = reasoning
    return {
        "id": "chatcmpl-test",
        "created": 1765000000,
        "model": "glm-5v-turbo",
        "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        "usage": {"prompt_tokens": 1024, "completion_tokens": 64, "total_tokens": 1088},
    }


def _run(monkeypatch, response, **kwargs):
    monkeypatch.setenv("ZHIPU_API_KEY", "test-key")
    monkeypatch.setattr(
        glm_grounding_cli, "_make_api_request", lambda *a, **k: response
    )
    return glm_grounding_cli.get_grounding_results(prompt="find objects", **kwargs)


def test_image_detection_json_answer_is_parsed(monkeypatch):
    result = _run(
        monkeypatch,
        _chat_response(DETECTION_ANSWER),
        image="https://example.com/pets.jpg",
    )
    assert result["ok"]
    assert result["grounding"] == [
        {"label": "dog", "bbox_2d": [120, 300, 450, 880]},
        {"label": "cat", "bbox_2d": [500, 310, 760, 870]},
    ]


def test_video_tracking_json_answer_is_parsed(monkeypatch):
    result = _run(
        monkeypatch,
        _chat_response(MOT_ANSWER),
        image=None,
        video="https://example.com/cars.mp4",
    )
    assert result["ok"]
    assert result["grounding"] == {
        "0": [{"label": "car-1", "bbox_2d": [100, 150, 200, 250]}],
        "1": [{"label": "car-1", "bbox_2d": [110, 150, 210, 250]}],
    }


def test_reasoning_content_boxes_are_ignored(monkeypatch):
    # Draft boxes in the thinking trace must not leak into the result.
    result = _run(
        monkeypatch,
        _chat_response(
            "The cup is at [[400, 410, 520, 600]].",
            reasoning="Maybe it is [[10, 20, 30, 40]]? No, look again.",
        ),
        image="https://example.com/cup.jpg",
    )
    assert result["ok"]
    assert result["grounding"] == [[400, 410, 520, 600]]


def test_content_parts_list_is_parsed(monkeypatch):
    result = _run(
        monkeypatch,
        _chat_response([{"type": "text", "text": DETECTION_ANSWER}]),
        image="https://example.com/pets.jpg",
    )
    assert result["ok"]
    assert [d["label"] for d in result["grounding"]] == ["dog", "cat"]
