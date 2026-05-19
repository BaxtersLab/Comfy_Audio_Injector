"""
merge_injector.py — AudioCraftMergeInjector ComfyUI node.
Splices an injection audio clip into a base track at a specified time.
Three modes: overlay (mix), replace (overwrite segment), insert (splice in).
"""

import logging

import torch
import torch.nn.functional as F

logger = logging.getLogger(__name__)

try:
    import torchaudio
    def _resample(wf: torch.Tensor, orig_sr: int, target_sr: int) -> torch.Tensor:
        if orig_sr == target_sr:
            return wf
        return torchaudio.functional.resample(wf.float(), orig_sr, target_sr)
    _TORCHAUDIO = True
except ImportError:
    def _resample(wf: torch.Tensor, orig_sr: int, target_sr: int) -> torch.Tensor:
        if orig_sr == target_sr:
            return wf
        new_len = max(1, int(wf.shape[-1] * target_sr / orig_sr))
        return F.interpolate(wf.float(), size=new_len, mode="linear", align_corners=False)
    _TORCHAUDIO = False


def _extract(audio: dict) -> tuple:
    """Return (waveform [B,C,T] float32, sample_rate int)."""
    wf = audio["waveform"]
    sr = int(audio["sample_rate"])
    if wf.dim() == 2:
        wf = wf.unsqueeze(0)
    return wf.float(), sr


def _match_channels(wf: torch.Tensor, target_C: int) -> torch.Tensor:
    C = wf.shape[1]
    if C == target_C:
        return wf
    if C == 1 and target_C == 2:
        return wf.expand(-1, 2, -1).contiguous()
    if C == 2 and target_C == 1:
        return wf.mean(dim=1, keepdim=True)
    # General: repeat or truncate
    if C < target_C:
        reps = (target_C + C - 1) // C
        return wf.repeat(1, reps, 1)[:, :target_C, :]
    return wf[:, :target_C, :]


def _broadcast_batch(wf: torch.Tensor, target_B: int) -> torch.Tensor:
    B = wf.shape[0]
    if B == target_B:
        return wf
    if B == 1:
        return wf.expand(target_B, -1, -1).contiguous()
    return wf[:target_B]


class AudioCraftMergeInjector:
    """
    Inject an audio clip into a base track at a specific time.

    Modes:
      overlay — mix injection on top of base (base length preserved unless injection extends beyond)
      replace — overwrite base audio from start to end_seconds with injection
      insert  — splice injection in at start_seconds, shifting the rest forward
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "base_audio": ("AUDIO",),
                "injection_audio": ("AUDIO",),
                "start_seconds": ("FLOAT", {
                    "default": 0.0, "min": 0.0, "max": 3600.0, "step": 0.01,
                    "tooltip": "Time in the base track where injection begins."
                }),
                "mode": (["overlay", "replace", "insert"], {
                    "default": "overlay",
                    "tooltip": "overlay: mix on top; replace: overwrite segment; insert: splice in"
                }),
            },
            "optional": {
                "end_seconds": ("FLOAT", {
                    "default": 0.0, "min": 0.0, "max": 3600.0, "step": 0.01,
                    "tooltip": "End time for replace mode. Ignored in overlay/insert."
                }),
                "injection_gain": ("FLOAT", {
                    "default": 1.0, "min": 0.0, "max": 4.0, "step": 0.05,
                    "tooltip": "Gain multiplier applied to injection audio before mixing."
                }),
            }
        }

    RETURN_TYPES = ("AUDIO", "STRING")
    RETURN_NAMES = ("merged_audio", "status")
    FUNCTION = "inject_sample"
    CATEGORY = "audio/merge"

    def inject_sample(self, base_audio: dict, injection_audio: dict,
                      start_seconds: float, mode: str,
                      end_seconds: float = 0.0,
                      injection_gain: float = 1.0) -> tuple:
        try:
            base_wf, base_sr = _extract(base_audio)
            inj_wf, inj_sr = _extract(injection_audio)

            # Normalize injection to match base sample rate and channels
            inj_wf = _resample(inj_wf, inj_sr, base_sr)
            inj_wf = _match_channels(inj_wf, base_wf.shape[1])
            inj_wf = _broadcast_batch(inj_wf, base_wf.shape[0])
            inj_wf = (inj_wf * injection_gain).clamp(-1.0, 1.0)

            sr = base_sr
            B, C, base_len = base_wf.shape
            inj_len = inj_wf.shape[-1]
            start_s = max(0, min(int(start_seconds * sr), base_len))

            if mode == "overlay":
                end_s = start_s + inj_len
                out_len = max(base_len, end_s)
                out = torch.zeros(B, C, out_len, dtype=torch.float32)
                out[:, :, :base_len] = base_wf
                out[:, :, start_s:end_s] += inj_wf
                out.clamp_(-1.0, 1.0)
                status = (f"Overlay: injection at {start_seconds:.3f}s, "
                          f"output {out_len / sr:.3f}s")

            elif mode == "replace":
                if end_seconds > start_seconds:
                    end_s = min(int(end_seconds * sr), base_len)
                else:
                    end_s = min(start_s + inj_len, base_len)
                seg_len = end_s - start_s
                out = base_wf.clone()
                copy_len = min(inj_len, seg_len)
                out[:, :, start_s:start_s + copy_len] = inj_wf[:, :, :copy_len]
                if copy_len < seg_len:
                    out[:, :, start_s + copy_len:end_s] = 0.0
                out.clamp_(-1.0, 1.0)
                status = (f"Replace: {start_seconds:.3f}s–{end_s / sr:.3f}s overwritten, "
                          f"output {base_len / sr:.3f}s")

            elif mode == "insert":
                before = base_wf[:, :, :start_s]
                after = base_wf[:, :, start_s:]
                out = torch.cat([before, inj_wf, after], dim=-1)
                out.clamp_(-1.0, 1.0)
                status = (f"Insert: injection at {start_seconds:.3f}s, "
                          f"output {out.shape[-1] / sr:.3f}s")

            else:
                return (base_audio, f"Unknown mode: {mode!r}")

            return ({"waveform": out, "sample_rate": sr}, status)

        except Exception as e:
            logger.error(f"AudioCraftMergeInjector failed: {e}")
            return (base_audio, f"Merge failed: {e}")
