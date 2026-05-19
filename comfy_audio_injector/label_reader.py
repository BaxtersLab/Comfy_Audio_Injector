"""
label_reader.py — AudacityLabelReader ComfyUI node.
Reads Audacity label export (.txt) files and returns injection marker data.
Replaces the Electron GUI from ComfyAudioinjectorpart1.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class AudacityLabelReader:
    """
    Read an Audacity label export file and return the start/end timestamps
    for a selected marker. Use this instead of launching the Electron GUI.

    How to create a label file in Audacity:
      1. Open your audio file.
      2. Select a region (click-drag) then press Ctrl+B to add a region label.
      3. File → Export → Export Labels → save as .txt
      The file will contain tab-separated: start_time  end_time  label_name
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "labels_file": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "Path to the Audacity label export .txt file."
                }),
            },
            "optional": {
                "label_index": ("INT", {
                    "default": 0, "min": 0, "max": 999,
                    "tooltip": "Which label to use (0 = first). Clamped to last if out of range."
                }),
                "label_name_filter": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "If set, select the first label whose name contains this string."
                }),
            }
        }

    RETURN_TYPES = ("FLOAT", "FLOAT", "STRING", "STRING")
    RETURN_NAMES = ("start_seconds", "end_seconds", "label_name", "metadata_json")
    FUNCTION = "read_labels"
    CATEGORY = "audio/injection"

    def read_labels(self, labels_file: str, label_index: int = 0,
                    label_name_filter: str = "") -> tuple:
        path = Path(labels_file.strip()).expanduser()

        if not path.exists():
            return (0.0, 0.0, "", json.dumps({"error": f"File not found: {path}"}))

        try:
            labels = []
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split("\t")
                    if len(parts) < 2:
                        continue
                    try:
                        start = float(parts[0])
                        end = float(parts[1])
                        name = parts[2].strip() if len(parts) > 2 else ""
                        labels.append({"start": start, "end": end, "name": name})
                    except ValueError:
                        continue

            if not labels:
                return (0.0, 0.0, "", json.dumps({"error": "No valid labels found in file"}))

            # Filter by name substring if provided
            name_filter = label_name_filter.strip()
            if name_filter:
                filtered = [lb for lb in labels if name_filter.lower() in lb["name"].lower()]
                if filtered:
                    labels = filtered
                else:
                    logger.warning(f"Label name filter '{name_filter}' matched nothing; using all labels.")

            # Clamp index to valid range
            idx = min(label_index, len(labels) - 1)
            label = labels[idx]

            metadata = {
                "start_time": label["start"],
                "end_time": label["end"],
                "label_name": label["name"],
                "label_index": idx,
                "total_labels": len(labels),
                "source": "audacity_labels",
                "file": str(path),
            }

            return (
                float(label["start"]),
                float(label["end"]),
                label["name"],
                json.dumps(metadata, indent=2),
            )

        except Exception as e:
            logger.error(f"AudacityLabelReader failed: {e}")
            return (0.0, 0.0, "", json.dumps({"error": str(e)}))
