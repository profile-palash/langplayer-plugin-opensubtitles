# Changelog

## 1.1.1 - 2027-01-01

- Manifest-only update for LangPlayer's pluggable add-on core: this
  add-on now declares its category, capabilities, languages/hosts,
  sign-in needs, setup and settings schema version 2 in `plugin.json`.
  No behaviour change; it still works with LangPlayer 0.1.16.

## 1.1.0 - 2026-12-31

- Remaining-downloads counter (desktop issue #165): download answers
  carry OpenSubtitles' remaining/used/reset counter for LangPlayer's
  Installed plugins settings, a daily-limit refusal (HTTP 406) says so
  plainly with the reset time instead of looking like broken search,
  and a test action checks the connection without using a download.
- No API key is asked from the user: the optional own-key setting is
  removed, LangPlayer's included key is always used (so the daily
  download limit is shared), and any key stored by an older version
  is ignored.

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
