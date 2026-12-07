"""Regression tests: boxes with single-digit coordinates must not be dropped.

Run from the skill directory:
    python -m pytest tests/test_bbox_coordinate_parsing.py -v
"""

import os
import sys
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

# Stub heavyweight optional dependencies that are irrelevant to parsing.
for _mod in ("decord", "cv2", "matplotlib", "matplotlib.pyplot"):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

import pytest  # noqa: E402

import utils_detection  # noqa: E402
import utils_video  # noqa: E402

EDGE_BOXES = (
    '[{"label": "sky", "bbox_2d": [0, 0, 999, 400]}, '
    '{"label": "cup", "bbox_2d": [5, 12, 300, 400]}, '
    '{"label": "dog", "bbox_2d": [120, 300, 450, 880]}]'
)
EXPECTED = [
    {"label": "sky", "bbox_2d": [0, 0, 999, 400]},
    {"label": "cup", "bbox_2d": [5, 12, 300, 400]},
    {"label": "dog", "bbox_2d": [120, 300, 450, 880]},
]


def test_detection_keeps_boxes_with_single_digit_coordinates():
    assert utils_detection.parse_detection_from_response(EDGE_BOXES) == EXPECTED


def test_detection_keeps_single_digit_boxes_in_surrounding_text():
    text = f"Here are the objects:\n```json\n{EDGE_BOXES}\n```"
    assert utils_detection.parse_detection_from_response(text) == EXPECTED


def test_video_detection_keeps_boxes_with_single_digit_coordinates():
    strict, loose = utils_video.parse_detection_from_response(EDGE_BOXES)
    assert strict == EXPECTED
    assert loose == EXPECTED


def test_mot_keeps_frames_whose_boxes_touch_the_edge():
    answer = (
        '{"0": [{"label": "car-1", "bbox_2d": [0, 150, 200, 250]}], '
        '"1": [{"label": "car-1", "bbox_2d": [3, 150, 210, 250]}]}'
    )
    assert utils_video.parse_mot_from_response(answer) == {
        "0": [{"label": "car-1", "bbox_2d": [0, 150, 200, 250]}],
        "1": [{"label": "car-1", "bbox_2d": [3, 150, 210, 250]}],
    }


@pytest.mark.parametrize("module", [utils_detection, utils_video])
def test_bbox_3d_with_single_digit_values(module):
    det = '{"label": "box", "bbox_3d": [0.5, -1.2, 8, 1, 2, 3, 0, 0, 1.57]}'
    valid, _ = module.parse_detection_js(det)
    assert valid["bbox_3d"] == [0.5, -1.2, 8.0, 1.0, 2.0, 3.0, 0.0, 0.0, 1.57]


@pytest.mark.parametrize("module", [utils_detection, utils_video])
def test_malformed_bbox_is_still_rejected(module):
    valid, _ = module.parse_detection_js('{"label": "x", "bbox_2d": [1, 2, 3]}')
    assert valid["bbox_2d"] == []
