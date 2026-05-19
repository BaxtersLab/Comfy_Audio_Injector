"""
Tests for AudioCraftMergeInjector node.
Run: python tests/test_merge_injector.py
Requires: torch
"""

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

import torch
from comfy_audio_injector.merge_injector import AudioCraftMergeInjector

SR = 44100


def _audio(duration_s: float, sr: int = SR, channels: int = 1,
           value: float = 0.5) -> dict:
    samples = int(duration_s * sr)
    wf = torch.full((1, channels, samples), value, dtype=torch.float32)
    return {"waveform": wf, "sample_rate": sr}


def test_overlay_basic():
    base = _audio(5.0, value=0.3)
    inj = _audio(1.0, value=0.5)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=2.0, mode="overlay")
    assert isinstance(result, dict), "result should be dict"
    out_wf = result["waveform"]
    # Injection ends at 3s, base is 5s — output stays at 5s
    assert out_wf.shape[-1] == int(5.0 * SR), f"wrong length: {out_wf.shape[-1]}"
    # At 2.5s: base(0.3) + injection(0.5) = 0.8
    mid = int(2.5 * SR)
    assert abs(out_wf[0, 0, mid].item() - 0.8) < 0.01, f"wrong value at mid: {out_wf[0,0,mid]}"
    # Before injection point: base only
    pre = int(1.0 * SR)
    assert abs(out_wf[0, 0, pre].item() - 0.3) < 0.01
    print("PASS test_overlay_basic:", status)


def test_overlay_extends_base():
    base = _audio(3.0, value=0.2)
    inj = _audio(2.0, value=0.3)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=2.5, mode="overlay")
    out_wf = result["waveform"]
    expected_len = int(4.5 * SR)
    assert out_wf.shape[-1] == expected_len, f"expected {expected_len}, got {out_wf.shape[-1]}"
    print("PASS test_overlay_extends_base:", status)


def test_replace_mode():
    base = _audio(5.0, value=0.5)
    inj = _audio(0.5, value=0.9)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(
        base, inj, start_seconds=1.0, mode="replace", end_seconds=2.0
    )
    out_wf = result["waveform"]
    # Output length same as base
    assert out_wf.shape[-1] == int(5.0 * SR)
    # Inside injected region: injection value
    mid = int(1.2 * SR)
    assert abs(out_wf[0, 0, mid].item() - 0.9) < 0.01, f"wrong inject value: {out_wf[0,0,mid]}"
    # Zero-fill in the rest of the replaced segment (1.5s–2.0s, after injection ends)
    fill = int(1.7 * SR)
    assert abs(out_wf[0, 0, fill].item() - 0.0) < 0.01, f"expected zero-fill: {out_wf[0,0,fill]}"
    # Outside replaced region: base value unchanged
    after = int(3.0 * SR)
    assert abs(out_wf[0, 0, after].item() - 0.5) < 0.01
    print("PASS test_replace_mode:", status)


def test_insert_mode():
    base = _audio(4.0, value=0.3)
    inj = _audio(1.0, value=0.7)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=2.0, mode="insert")
    out_wf = result["waveform"]
    expected_len = int(5.0 * SR)
    assert out_wf.shape[-1] == expected_len, f"expected {expected_len}, got {out_wf.shape[-1]}"
    # At injection zone (2s–3s): injection value
    inj_s = int(2.5 * SR)
    assert abs(out_wf[0, 0, inj_s].item() - 0.7) < 0.01
    # Before injection: base value
    pre = int(1.0 * SR)
    assert abs(out_wf[0, 0, pre].item() - 0.3) < 0.01
    print("PASS test_insert_mode:", status)


def test_sample_rate_mismatch():
    base = _audio(3.0, sr=44100, value=0.4)
    inj = _audio(1.0, sr=22050, value=0.6)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=1.0, mode="overlay")
    out_wf = result["waveform"]
    assert result["sample_rate"] == 44100
    # Injection at 22050 resampled to 44100 is still ~1s, so output >= 3s
    assert out_wf.shape[-1] >= int(3.0 * 44100)
    print("PASS test_sample_rate_mismatch:", status)


def test_mono_injection_into_stereo_base():
    base = _audio(3.0, channels=2, value=0.3)
    inj = _audio(1.0, channels=1, value=0.5)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=1.0, mode="overlay")
    out_wf = result["waveform"]
    assert out_wf.shape[1] == 2, f"expected stereo output, got {out_wf.shape[1]} channels"
    print("PASS test_mono_injection_into_stereo_base:", status)


def test_stereo_injection_into_mono_base():
    base = _audio(3.0, channels=1, value=0.3)
    inj = _audio(1.0, channels=2, value=0.5)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=1.0, mode="overlay")
    out_wf = result["waveform"]
    assert out_wf.shape[1] == 1, f"expected mono output, got {out_wf.shape[1]} channels"
    print("PASS test_stereo_injection_into_mono_base:", status)


def test_injection_gain():
    base = _audio(3.0, value=0.0)
    inj = _audio(1.0, value=0.5)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(
        base, inj, start_seconds=0.0, mode="overlay", injection_gain=2.0
    )
    out_wf = result["waveform"]
    # 0.5 * 2.0 = 1.0, clamped to 1.0
    mid = int(0.5 * SR)
    assert abs(out_wf[0, 0, mid].item() - 1.0) < 0.01
    print("PASS test_injection_gain:", status)


def test_output_never_exceeds_clamp():
    """Even with high gain, output should be clamped to [-1, 1]."""
    base = _audio(2.0, value=0.9)
    inj = _audio(1.0, value=0.9)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(
        base, inj, start_seconds=0.0, mode="overlay", injection_gain=4.0
    )
    out_wf = result["waveform"]
    assert out_wf.max().item() <= 1.0 + 1e-5
    assert out_wf.min().item() >= -1.0 - 1e-5
    print("PASS test_output_never_exceeds_clamp:", status)


def test_unknown_mode_returns_base():
    """Unknown mode should return original base audio, not crash."""
    base = _audio(2.0, value=0.5)
    inj = _audio(1.0, value=0.5)
    node = AudioCraftMergeInjector()
    result, status = node.inject_sample(base, inj, start_seconds=0.0, mode="bad_mode")
    assert "Unknown mode" in status
    # result should be the original base_audio dict (pass-through)
    assert result is base
    print("PASS test_unknown_mode_returns_base:", status)


def test_never_raises():
    """Node must never raise an exception under any input."""
    node = AudioCraftMergeInjector()
    base = _audio(2.0)
    inj = _audio(1.0)
    try:
        result, status = node.inject_sample(base, inj, start_seconds=999.0, mode="insert")
        assert isinstance(status, str)
        print("PASS test_never_raises:", status)
    except Exception as e:
        raise AssertionError(f"Node raised exception: {e}")


if __name__ == "__main__":
    test_overlay_basic()
    test_overlay_extends_base()
    test_replace_mode()
    test_insert_mode()
    test_sample_rate_mismatch()
    test_mono_injection_into_stereo_base()
    test_stereo_injection_into_mono_base()
    test_injection_gain()
    test_output_never_exceeds_clamp()
    test_unknown_mode_returns_base()
    test_never_raises()
    print("\nAll AudioCraftMergeInjector tests passed.")
