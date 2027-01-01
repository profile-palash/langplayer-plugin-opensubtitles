# OpenSubtitles add-on for LangPlayer

Find subtitles for a movie or TV show on
[OpenSubtitles](https://www.opensubtitles.com) without leaving
LangPlayer: open a video, choose **Subtitles → Find subtitles…**,
pick a result, and it loads into the player and transcript.

This is a LangPlayer add-on (plugin type `subtitle-search`). It is
installed from inside LangPlayer under **Settings → Add-ons →
Subtitle search**; there is nothing to install by hand. The
"Find subtitles…" entry only appears while this add-on is installed
and switched on. Loading a subtitle file from your computer always
works, with or without this add-on.

## Settings

No key is asked from you. LangPlayer's included OpenSubtitles key is
always used, so the daily download limit is shared by LangPlayer
users. In **All settings → Installed plugins** you can test the
connection and see how many downloads were left after your last
subtitle download.

## Privacy

Only the title you search for and the language you choose are sent
to OpenSubtitles, plus the chosen subtitle file is downloaded from
there. Nothing else about your video, saved words, or computer is
sent. This program runs only when you search or download, then
exits; it uses no memory while you watch.

## For developers

LangPlayer sends one JSON request on stdin and reads one JSON reply
on stdout (contract in the LangPlayer desktop repo, `docs/PLUGINS.md`,
"Subtitle search add-ons"):

```json
{"action": "setup"}
{"action": "search", "query": "Movie 2020", "language": "en"}
{"action": "download", "id": "12345", "name": "Movie 2020.srt"}
{"action": "test"}
```

Search replies `{"ok": true, "results": [{"id", "name", "language",
"downloads", "trusted", "hearingImpaired", "hd"}, ...]}`; download
replies `{"ok": true, "name", "text"}`. Failures reply
`{"ok": false, "error": "<plain text>", "message": "<same>"}`.

Run the tests (they use a local fake OpenSubtitles server, no
network and no real key):

```sh
python3 -m unittest test_plugin -v
```

Build the release zip and `latest.json`:

```sh
python3 make_release.py
```

## Licence

MIT — see `LICENSE`. Subtitles themselves belong to their uploaders
and OpenSubtitles; this add-on only searches and downloads the file
you choose.

## Add-on contract

`plugin.json` declares this add-on's category, capabilities,
languages/hosts, sign-in needs, setup and settings schema version 2
for LangPlayer's pluggable add-on core. The older fields stay, so
LangPlayer 0.1.16 keeps working with it.
