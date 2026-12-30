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

- **OpenSubtitles API key (optional)** — leave empty to use
  LangPlayer's own app key. If you hit the daily limit, you can get
  your own free key from OpenSubtitles and paste it here to use your
  own limit. The key is stored on your computer only, shown masked,
  and never included in LangPlayer backup archives.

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
{"action": "search", "query": "Movie 2020", "language": "en", "settings": {"apiKey": ""}}
{"action": "download", "id": "12345", "name": "Movie 2020.srt", "settings": {"apiKey": ""}}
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
