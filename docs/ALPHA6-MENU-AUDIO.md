# Duo Lite Alpha.6 menu sound worker

Alpha.5's device log recorded 1–50 ms opening the PCM but 701–962 ms inside
ALSA setup. The recorded time until ALSA accepts the first sample is not
speaker latency. No codec, mixer, kernel, game audio, or EQ policy is changed.

- Duo menu cues use one 48 kHz stereo stream for normal mono and stereo WAVs.
  The worker keeps it warm for a bounded 60-second menu idle window; a real
  suspend/undim/game return may prime it again. Alternate multichannel theme
  WAVs still use the previous fallback.
- Startup waits up to 1.5 seconds for bananad to publish a non-null output,
  keeping only the latest cue. Identical rewrites of the ALSA configuration no
  longer reopen the stream; actual output changes re-prime the new route.
- ALSA setup, drop, and close never hold the cue queue lock. A late setup can't
  replay a superseded cue or write a queued cue after the game/mic handoff.
  Existing game handoff waits up to 500 ms for audio ownership. An in-flight
  kernel call is not interruptible; no claim is made about latency on that path.
- Device logs distinguish config, open, setup, drop and close on the audio
  worker. Only a hardware trial can verify audible speaker delay and power use.

Run `sh tests/test-duolite-menu-audio-worker.sh build/source` after `make prepare`.
The test drives production Sound entry points, mocks a 700 ms setup and a
300 ms close, and never touches a sound device.
