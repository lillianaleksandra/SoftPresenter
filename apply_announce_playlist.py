#!/usr/bin/env python3
"""Step 3 (run after apply_announce_what_shows.py and apply_announce_mode.py).
  - Anything playing on the Announcements layer lights the green Announce light (a media
    playlist, a song, a picture or video sent there), and the light switches it all off.
  - Playing a media playlist, picture or video on the Announcements layer from the window
    turns Announce on, and Stop Announcements turns it off.
  - While Announce is on, a picture, video or media playlist you click goes on the
    Announcements layer, not the Media layer, so the Media layer keeps its background.
Run from the repo root:  python3 apply_announce_playlist.py   (matches text; LF/CRLF; safe twice)"""
import pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
failed = []

def edit(path, old, new, marker):
    p = pathlib.Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if marker in s:
        print(f"already done: {p.name} ({marker[:40]!r})"); return
    if s.count(old) != 1:
        failed.append(f"{p}: anchor found {s.count(old)} times: {old.strip()[:80]!r}"); return
    s = s.replace(old, new)
    if crlf: s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8")); print(f"edited: {p.name}")

S, A = SRC/"studio.rs", SRC/"announcements.rs"

# The light: green for Announce on, or anything playing on the Announcements layer.
edit(S, "    if state.announce_mode {\n        // Announce is on: green, ringed, whatever shows.",
        "    let announcing = state.announce_mode || state.announcement_live.is_some();\n"
        "    if announcing {\n        // Announce is on, or something plays on the layer: green, ringed, whatever shows.",
        "let announcing = state.announce_mode ||")
edit(S, "light_key.hint(if state.announce_mode {", "light_key.hint(if announcing {", "light_key.hint(if announcing {")

# Playing on the layer from the window turns Announce on; Stop turns it off.
edit(S, "        state.announcement_request = Some((!announcing).then_some(what));\n        ui.close();",
        "        state.announcement_request = Some((!announcing).then_some(what));\n"
        "        state.announce_mode = !announcing;\n        ui.close();",
        "state.announce_mode = !announcing;")
edit(S, "        Some(click) => state.announcement_click = Some(click),\n        None => commands.push(Command::ShowMedia(index)),",
        "        Some(click) => {\n            state.announcement_click = Some(click);\n            state.announce_mode = true;\n        }\n"
        "        None => commands.push(Command::ShowMedia(index)),",
        "state.announce_mode = true;\n        }\n        None => commands.push(Command::ShowMedia(index))")
edit(S, "        Some(click) => state.announcement_click = Some(click),\n        None => state.media_request = Some(crate::home::MediaRequest::PlayPlaylist(Some(id))),",
        "        Some(click) => {\n            state.announcement_click = Some(click);\n            state.announce_mode = true;\n        }\n"
        "        None => state.media_request = Some(crate::home::MediaRequest::PlayPlaylist(Some(id))),",
        "state.announce_mode = true;\n        }\n        None => state.media_request")

# While Announce is on, media clicked goes on the Announcements layer, not the Media layer.
edit(A, "    of_media(item, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n}",
        "    of_media(item, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n"
        "        .or_else(|| state.announce_mode.then_some((Announce::Media(item.id), Some(item.id))))\n}",
        ".or_else(|| state.announce_mode.then_some((Announce::Media(item.id)")
edit(A, "    of_playlist(id, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n}",
        "    of_playlist(id, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n"
        "        .or_else(|| state.announce_mode.then_some((Announce::MediaPlaylist(id), None)))\n}",
        ".or_else(|| state.announce_mode.then_some((Announce::MediaPlaylist(id), None)))")

# The light switches Announce off whenever it is on or anything plays on the layer.
edit(A, "        let on = !running.home_state.announce_mode;\n        running.home_state.announce_mode = on;\n        running.home_window.request_redraw();\n        if on {",
        "        let on = !(running.home_state.announce_mode || self.announcing.is_some());\n        running.home_state.announce_mode = on;\n        running.home_window.request_redraw();\n        if on {",
        "let on = !(running.home_state.announce_mode ||")

if failed:
    print("\nCOULD NOT APPLY:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
