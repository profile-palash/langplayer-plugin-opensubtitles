# Changelog

## 1.0.0 - 2026-12-30

- First release: OpenSubtitles add-on for LangPlayer (plugin type
  `subtitle-search`). Search OpenSubtitles by movie or TV show title
  and language from the player's Subtitles menu, then download the
  chosen subtitle straight into the player and transcript.
- Moved out of the LangPlayer core (desktop issue #141): an
  OpenSubtitles API or key change now needs only an add-on update,
  not a LangPlayer release. The "Find subtitles…" entry shows only
  while this add-on is installed and switched on; loading a subtitle
  file from your computer stays built in.
- Optional own API key in the add-on's settings (masked, stored on
  this computer only, never in backups); empty uses LangPlayer's app
  key, as before.
- Plain messages for daily-limit, key, and connection failures;
  playback is never affected.
