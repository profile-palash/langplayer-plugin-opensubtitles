#!/usr/bin/env python3
"""OpenSubtitles add-on for LangPlayer (plugin type "subtitle-search").

LangPlayer sends one JSON request on stdin and reads one JSON reply on
stdout, then this program exits -- nothing stays running and no memory
is used while you watch:

    {"action": "setup"}
    {"action": "search", "query": "Movie 2020", "language": "en"}
    {"action": "download", "id": "12345", "name": "Movie 2020.srt"}
    {"action": "test"}

Search asks the OpenSubtitles.com REST API for subtitles matching the
title and language; download fetches the chosen subtitle file and
returns its text. LangPlayer validates and parses the text itself and
applies it to the player -- this add-on never touches the video, the
saved words, or any file on this computer.

No key is asked from the user. This add-on always uses LangPlayer's
included app key (OpenSubtitles issues one key per application, not
per user), so its daily download limit is shared by LangPlayer users.
Any key stored by an older version is ignored.

Replies: {"ok": true, ...} or, on failure,
{"ok": false, "error": "<plain-language text>", "message": "<same>"}.
The "message" copy is what LangPlayer's plugin runner shows the user.
"""

import gzip
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.opensubtitles.com"
# LangPlayer's app consumer key (one key per application, not per
# user). It moved here from the LangPlayer core in issue #141 so a
# key or API change needs only an add-on update. Users are never
# asked for a key; a key stored by an older version is ignored.
APP_API_KEY = "eEGp9oF6tgzZRG4pi8Bw748WHWXvSltO"
USER_AGENT = "LangPlayer OpenSubtitles add-on v1.1.0"
TIMEOUT_SECONDS = 20
MAX_RESULTS = 100
# Subtitle text is small; refuse anything huge before returning it.
MAX_SUBTITLE_BYTES = 4 * 1024 * 1024


class SubtitleError(Exception):
    """A failure whose text is plain language and safe to show the user.

    quota, when known, is {"remaining": int, "used": int,
    "resetTimeUtc": str} from OpenSubtitles' download answer, so
    LangPlayer can show the remaining-downloads counter even on a
    quota refusal (#165)."""

    def __init__(self, message, quota=None):
        super().__init__(message)
        self.quota = quota


def _settings(request):
    settings = request.get("settings")
    return settings if isinstance(settings, dict) else {}




def _base_url(settings):
    # Test hook only: LangPlayer passes just the declared settings
    # fields, so a real install always uses the official API address.
    base = settings.get("baseUrl")
    base = base.strip().rstrip("/") if isinstance(base, str) else ""
    return base or API_BASE


def _quota(answer):
    """Remaining-downloads counter from a download answer (#165).

    OpenSubtitles only reports it there (and on the 406 refusal):
    {"remaining": 99, "requests": 1, "reset_time_utc": "..."}.
    Returns None when the answer carries no usable counter."""
    if not isinstance(answer, dict):
        return None
    try:
        remaining = int(answer.get("remaining"))
    except (TypeError, ValueError):
        return None
    try:
        used = int(answer.get("requests") or 0)
    except (TypeError, ValueError):
        used = 0
    return {
        "remaining": max(0, remaining),
        "used": max(0, used),
        "resetTimeUtc": str(answer.get("reset_time_utc") or "")[:40],
    }


def _quota_message(quota):
    reset = (quota or {}).get("resetTimeUtc") or ""
    when = f" It resets at {reset}." if reset else " It resets tomorrow."
    return (
        "OpenSubtitles daily download limit reached: 0 downloads left "
        f"today.{when} Searching still works; try downloading again "
        "after the reset."
    )


def _request(settings, path, query=None, body=None):
    url = _base_url(settings) + path
    if query:
        # OpenSubtitles wants query parameters sorted and lower-cased.
        items = sorted((k, str(v).lower()) for k, v in query.items() if str(v).strip())
        if items:
            url += "?" + urllib.parse.urlencode(items)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data)
    request.add_header("Api-Key", APP_API_KEY)
    request.add_header("Accept", "application/json")
    request.add_header("User-Agent", USER_AGENT)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as reply:
            return reply.read()
    except urllib.error.HTTPError as error:
        message = ""
        answer = {}
        try:
            answer = json.loads(error.read().decode("utf-8", "replace"))
            message = answer.get("message", "") if isinstance(answer, dict) else ""
        except Exception:
            pass
        if error.code == 406:
            # Daily download quota used up (#165): name it plainly so
            # it never looks like broken search, and carry the counter.
            quota = _quota(answer) or {"remaining": 0, "used": 0, "resetTimeUtc": ""}
            raise SubtitleError(_quota_message(quota), quota=quota) from error
        if error.code in (401, 403):
            raise SubtitleError(
                "OpenSubtitles refused the request. The shared daily limit "
                "may be reached, or LangPlayer's included key needs an update."
            ) from error
        if error.code == 429:
            raise SubtitleError(
                "OpenSubtitles limit reached for now. Try again later."
            ) from error
        raise SubtitleError(message or "OpenSubtitles could not answer. Try again.") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise SubtitleError(
            "Could not reach OpenSubtitles. Check your internet and try again."
        ) from error


def _request_json(settings, path, query=None, body=None):
    try:
        return json.loads(_request(settings, path, query, body).decode("utf-8", "replace"))
    except (ValueError, AttributeError) as error:
        raise SubtitleError("OpenSubtitles sent an answer LangPlayer could not read.") from error


def search(request):
    settings = _settings(request)
    query = request.get("query")
    query = query.strip() if isinstance(query, str) else ""
    if not query:
        raise SubtitleError("Enter a movie or TV show title.")
    language = request.get("language")
    language = language.strip() if isinstance(language, str) else ""
    root = _request_json(
        settings, "/api/v1/subtitles", query={"query": query, "languages": language}
    )
    results = []
    for item in root.get("data") or []:
        if len(results) >= MAX_RESULTS:
            break
        attrs = item.get("attributes") or {}
        files = attrs.get("files") or []
        if not files:
            continue
        first = files[0] or {}
        file_id = first.get("file_id")
        if not isinstance(file_id, int) or file_id <= 0:
            continue
        name = first.get("file_name") or attrs.get("release") or ""
        if not name:
            name = (attrs.get("feature_details") or {}).get("title") or ""
        try:
            downloads = int(attrs.get("download_count") or 0)
        except (TypeError, ValueError):
            downloads = 0
        results.append(
            {
                "id": str(file_id),
                "name": str(name),
                "language": str(attrs.get("language") or ""),
                "downloads": max(0, downloads),
                "trusted": bool(attrs.get("from_trusted")),
                "hearingImpaired": bool(attrs.get("hearing_impaired")),
                "hd": bool(attrs.get("hd")),
            }
        )
    return {"ok": True, "results": results}


def download(request):
    settings = _settings(request)
    raw_id = request.get("id")
    try:
        file_id = int(str(raw_id).strip())
    except (TypeError, ValueError):
        raise SubtitleError("That subtitle is no longer available. Search again.") from None
    if file_id <= 0:
        raise SubtitleError("That subtitle is no longer available. Search again.")
    answer = _request_json(
        settings, "/api/v1/download", body={"file_id": file_id, "sub_format": "srt"}
    )
    link = answer.get("link") or ""
    name = answer.get("file_name") or request.get("name") or "opensubtitles.srt"
    if not str(name).count("."):
        name = str(name) + ".srt"
    if not link:
        raise SubtitleError("OpenSubtitles did not return a download link.")
    if not str(link).startswith("https://") and not _base_url(settings).startswith("http://127."):
        raise SubtitleError("OpenSubtitles returned an unsafe download link.")
    try:
        fetch = urllib.request.Request(str(link), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(fetch, timeout=TIMEOUT_SECONDS) as reply:
            body = reply.read(MAX_SUBTITLE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise SubtitleError(
            "Could not download that subtitle. Check your internet and try again."
        ) from error
    if len(body) > MAX_SUBTITLE_BYTES:
        raise SubtitleError("That subtitle file is too large.")
    if body[:2] == b"\x1f\x8b":
        try:
            body = gzip.decompress(body)
        except OSError as error:
            raise SubtitleError("Couldn't decode the subtitle file.") from error
        if len(body) > MAX_SUBTITLE_BYTES:
            raise SubtitleError("That subtitle file is too large.")
    text = _decode(body)
    if not text.strip():
        raise SubtitleError("No subtitles found in the downloaded file.")
    reply = {"ok": True, "name": str(name), "text": text}
    quota = _quota(answer)
    if quota:
        reply["quota"] = quota
    return reply


def _decode(body):
    """Subtitle files are usually UTF-8, sometimes UTF-16 or a legacy
    Windows encoding. Decode the way LangPlayer core did before this
    add-on existed, so older files keep their letters."""
    if body.startswith((b"\xff\xfe", b"\xfe\xff")):
        return body.decode("utf-16", "replace")
    if body.startswith(b"\xef\xbb\xbf"):
        return body.decode("utf-8-sig", "replace")
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return body.decode("cp1252", "replace")


def test_connection(request):
    """Check the connection and included key without using a download
    (#165): one small search. The remaining-downloads counter is
    only reported by OpenSubtitles on download answers, so a test
    cannot refresh it; LangPlayer keeps showing the last known
    counter beside this test."""
    settings = _settings(request)
    _request_json(settings, "/api/v1/subtitles", query={"query": "test", "languages": "en"})
    return {"ok": True, "message": "Connected to OpenSubtitles."}


def main():
    try:
        request = json.load(sys.stdin)
    except ValueError:
        request = {}
    action = request.get("action") if isinstance(request, dict) else None
    try:
        if action == "setup":
            reply = {"ok": True}
        elif action == "search":
            reply = search(request)
        elif action == "download":
            reply = download(request)
        elif action == "test":
            reply = test_connection(request)
        else:
            raise SubtitleError("Unknown request.")
    except SubtitleError as error:
        reply = {"ok": False, "error": str(error), "message": str(error)}
        if error.quota:
            reply["quota"] = error.quota
    sys.stdout.write(json.dumps(reply) + "\n")


if __name__ == "__main__":
    main()
