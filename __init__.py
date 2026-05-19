"""
ComfyAudioInjector — ComfyUI node pack for audio injection workflows.
Nodes: AudacityLabelReader, AudioCraftMergeInjector
"""

try:
    from .comfy_audio_injector import AudacityLabelReader, AudioCraftMergeInjector
    _LOADED = True
except Exception as e:
    import logging
    logging.getLogger(__name__).error(f"ComfyAudioInjector import failed: {e}")
    _LOADED = False

if _LOADED:
    NODE_CLASS_MAPPINGS = {
        "AudacityLabelReader": AudacityLabelReader,
        "AudioCraftMergeInjector": AudioCraftMergeInjector,
    }
    NODE_DISPLAY_NAME_MAPPINGS = {
        "AudacityLabelReader": "Audacity Label Reader",
        "AudioCraftMergeInjector": "AudioCraft Merge Injector",
    }
else:
    NODE_CLASS_MAPPINGS = {}
    NODE_DISPLAY_NAME_MAPPINGS = {}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
