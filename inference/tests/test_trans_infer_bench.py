"""Regression tests for the forced-continuation round in trans_infer_bench.py.

Run from the repository root:
    python -m pytest inference/tests/test_trans_infer_bench.py -v
"""

import importlib.util
import os

import torch

_SPEC = importlib.util.spec_from_file_location(
    "trans_infer_bench",
    os.path.join(os.path.dirname(__file__), "..", "trans_infer_bench.py"),
)
trans_infer_bench = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(trans_infer_bench)

THINK_START, THINK_END, ANSWER_START, ANSWER_END = 101, 102, 103, 104
MEDIA_TOKEN = 7


class _Inputs(dict):
    def to(self, device):
        return self


class _FakeProcessor:
    def __init__(self, inputs):
        self._inputs = inputs

    def apply_chat_template(self, *args, **kwargs):
        return _Inputs(self._inputs)

    def decode(self, ids, skip_special_tokens=False):
        return " ".join(str(i) for i in ids.tolist())


class _FakeModel:
    """Records generate() kwargs; never closes the <think> block in round 1."""

    device = torch.device("cpu")

    def __init__(self):
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        input_ids = kwargs["input_ids"]
        n = kwargs["max_new_tokens"]
        if len(self.calls) == 1:
            new = torch.full((1, n), 5)  # still thinking when the budget runs out
        else:
            new = torch.tensor([[9] * (n - 1) + [ANSWER_END]])
        return torch.cat([input_ids, new], dim=1)


def _runner(inputs):
    runner = trans_infer_bench.RobustInference.__new__(
        trans_infer_bench.RobustInference
    )
    runner.special_tokens = {
        "think_start": THINK_START,
        "think_end": THINK_END,
        "answer_start": ANSWER_START,
        "answer_end": ANSWER_END,
    }
    runner.processor = _FakeProcessor(inputs)
    runner.model = _FakeModel()
    return runner


def _prompt(n_media):
    ids = [1, 2] + [MEDIA_TOKEN] * n_media + [3, THINK_START]
    input_ids = torch.tensor([ids])
    mm_token_type_ids = (input_ids == MEDIA_TOKEN).long() * 2
    return input_ids, mm_token_type_ids


def test_video_inputs_are_kept_in_forced_round():
    input_ids, mm_types = _prompt(n_media=4)
    pixel_values_videos = torch.randn(16, 1176)
    video_grid_thw = torch.tensor([[2, 4, 2]])
    runner = _runner(
        {
            "input_ids": input_ids,
            "attention_mask": torch.ones_like(input_ids),
            "mm_token_type_ids": mm_types,
            "pixel_values_videos": pixel_values_videos,
            "video_grid_thw": video_grid_thw,
        }
    )

    result = runner.generate_with_force_completion(
        [], first_max_tokens=3, force_max_tokens=2
    )

    assert result["generation_rounds"] == 2
    assert result["complete"]
    forced = runner.model.calls[1]
    assert forced["pixel_values_videos"] is pixel_values_videos
    assert torch.equal(forced["video_grid_thw"], video_grid_thw)
    # Per-token types cover the whole re-fed sequence; appended tokens are text.
    force_len = forced["input_ids"].shape[1]
    assert forced["mm_token_type_ids"].shape == (1, force_len)
    assert torch.equal(forced["mm_token_type_ids"][:, : input_ids.shape[1]], mm_types)
    assert not forced["mm_token_type_ids"][:, input_ids.shape[1] :].any()
    # The forced round re-feeds prompt + first output + </think><answer>.
    assert forced["input_ids"][0, -2:].tolist() == [THINK_END, ANSWER_START]


def test_image_inputs_are_kept_in_forced_round():
    input_ids, mm_types = _prompt(n_media=2)
    pixel_values = torch.randn(8, 1176)
    image_grid_thw = torch.tensor([[1, 4, 2]])
    runner = _runner(
        {
            "input_ids": input_ids,
            "attention_mask": torch.ones_like(input_ids),
            "mm_token_type_ids": mm_types,
            "pixel_values": pixel_values,
            "image_grid_thw": image_grid_thw,
        }
    )

    runner.generate_with_force_completion([], first_max_tokens=3, force_max_tokens=2)

    forced = runner.model.calls[1]
    assert forced["pixel_values"] is pixel_values
    assert torch.equal(forced["image_grid_thw"], image_grid_thw)
    assert forced["mm_token_type_ids"].shape == forced["input_ids"].shape
