# DEVNOTES — ComfyAudioInjector
> Carry this file into every future session. It is the handoff document.

---

## Current Status: ACTIVE — 2 nodes, tests passing

---

## What This Repo Is

Merged and redesigned replacement for **ComfyAudioinjectorpart1** (Electron GUI) and
**ComfyAudioinjectorpart2** (Python ComfyUI nodes that launched it).

### Original architecture (retired)
```
ComfyUI node (Part 2)
  → subprocess: npm run start (Part 1 Electron GUI)
  → user places markers in WaveSurfer GUI
  → Part 1 writes data/injection_metadata.json
  → Part 2 reads JSON, returns as string
  → AudioCraftMergeInjector was a stub (returned non-existent file path)
```

### New architecture
```
User opens audio in Audacity → places region label → File → Export → Export Labels
  → AudacityLabelReader node reads the .txt file → returns (start_s, end_s, name, meta_json)
  → AudioCraftMergeInjector node splices injection_audio into base_audio at that position
  → returns AUDIO type directly (no intermediate file)
```

**Why Audacity instead of Electron:**
- Audacity is free, open source (GPL), widely installed by audio producers
- Label export is a trivial tab-separated format — 10-line parser
- Eliminates Node.js/npm/Electron dependency chain entirely
- Audacity's precision timeline is strictly better than the custom WaveSurfer UI

---

## Nodes

### AudacityLabelReader (`audio/injection`)
- **In:** `labels_file` (STRING path), optional `label_index` (INT), `label_name_filter` (STRING)
- **Out:** `start_seconds` (FLOAT), `end_seconds` (FLOAT), `label_name` (STRING), `metadata_json` (STRING)
- Reads Audacity label export format (tab-separated: start\tend\tname)
- Never raises; returns error in metadata_json on any failure

### AudioCraftMergeInjector (`audio/merge`)
- **In:** `base_audio` (AUDIO), `injection_audio` (AUDIO), `start_seconds` (FLOAT), `mode` (overlay/replace/insert)
- **Optional:** `end_seconds` (FLOAT, replace mode), `injection_gain` (FLOAT)
- **Out:** `merged_audio` (AUDIO), `status` (STRING)
- Handles sample rate mismatch (torchaudio if available, linear interp fallback)
- Handles channel mismatch (mono↔stereo)
- Three modes: overlay (mix), replace (overwrite segment), insert (splice+shift)
- Never raises; returns original base_audio on failure

---

## Typical ComfyUI Workflow
```
[Load Audio] ──────────────────────────────────────┐
                                                    ↓
[AudacityLabelReader] → start_s, end_s → [AudioCraftMergeInjector] → merged AUDIO
                                                    ↑
[Load Audio (injection clip)] ─────────────────────┘
```

---

## What Changed

| File | Change |
|---|---|
| `comfy_audio_injector/label_reader.py` | **CREATED** — AudacityLabelReader; replaces Electron GUI launcher |
| `comfy_audio_injector/merge_injector.py` | **CREATED** — AudioCraftMergeInjector; real implementation replacing stub |
| `__init__.py` | **CREATED** — ComfyUI registration with guarded import |
| `tests/test_label_reader.py` | **CREATED** — 10 tests covering all edge cases |
| `tests/test_merge_injector.py` | **CREATED** — 11 tests covering all modes, channel/SR mismatch, clamp |
| `requirements.txt` | **CREATED** |

---

## Retired Repos

| Repo | Status | Reason |
|---|---|---|
| ComfyAudioinjectorpart1 | Archived — Electron GUI retired | Replaced by Audacity label workflow |
| ComfyAudioinjectorpart2 | Archived — merged here | Stub nodes replaced with real implementation |

---

## Session Log

| Date | What happened |
|---|---|
| 2026-05-18 | Initial build. Merged Part 1 + Part 2. Replaced Electron GUI with Audacity label reader. Implemented real merge injector with overlay/replace/insert modes. Full test suite written and passing. |
