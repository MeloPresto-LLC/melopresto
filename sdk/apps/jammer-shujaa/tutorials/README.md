# Practice key-change video

This is a silent recording of the actual MeloPresto™ Jammer Volume/preset/release gesture, captured on the Android emulator on 10 September 2026. The phone retains Do0 / Do mode while the selected Re-mode preset is pending, commits Re0 / Re mode on the original Volume release, then plays a note. The screen source contains no audio. The final video crops the lower registers to keep the preset, state and played note readable beside the captions; it does not replace or reconstruct the button-field geometry.

Run the project virtual environment’s Python interpreter on tools/build_shujaa_gesture_clip.py to render the captioned, offline MP4 resource using FFmpeg with its drawtext filter. Set FFMPEG_BIN to that executable when the default build lacks text rendering; on this Mac the generator uses /opt/homebrew/opt/ffmpeg-full/bin/ffmpeg (9.0.1). This is a generation dependency only, not a game runtime dependency. Run it with --check to validate the source/output hashes, dimensions, duration, frame rate and absence of audio or metadata tracks. The source and captions are retained here for reproducibility. The generated media and its integrity manifest are packaged under desktop/src/desktopMain/resources/tutorials.

FFPROBE_BIN may select the corresponding ffprobe executable for media verification when it is not on PATH.

The recording teaches the hand movement. During a song, follow the game’s announced preset and commit it at the indicated musical time. This clip does not demonstrate physical touch-to-ear latency or a correctly timed scored performance.
