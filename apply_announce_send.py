#!/usr/bin/env python3
"""The Announce button on a song or media playlist sends it to the Announcements layer when it
is switched on, and takes it off when it is switched off.

Run from the repo root, after apply_announce_buttons.py:   python3 apply_announce_send.py

  - On (green): a song goes on the layer now (round its slides, as an announcement song does),
    a media playlist plays round on it; and the slides or pictures you click in that item
    after that go there too. Only one item is green at a time.
  - Off: the item comes off the layer (when it is what is there).
  - Clear on the layer, the light turned off, or Clear All, switch the green buttons off too.
If any step cannot be applied, every file is put back as it was."""
import json, pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
LOC = pathlib.Path(".") / "crates/sp-app/locales"
M, SL = SRC/"main.rs", SRC/"home/slides.rs"
LANGS = ("de", "es", "ru", "uk")
FILES = [M, SL] + [LOC/l/"slides.json" for l in LANGS]
failed = []

try:
    SNAPSHOT = {p: p.read_bytes() for p in FILES}
except OSError as why:
    sys.exit(f"Run this from the repo root (cannot read {why.filename}).")

def _read(p):
    raw = pathlib.Path(p).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw

def _write(p, s, crlf):
    if crlf: s = s.replace("\n", "\r\n")
    pathlib.Path(p).write_bytes(s.encode("utf-8")); print(f"edited: {pathlib.Path(p).name}")

def edit(path, old, new, marker):
    s, crlf = _read(path)
    if marker in s:
        print(f"already done: {pathlib.Path(path).name} ({marker[:40]!r})"); return
    if s.count(old) != 1:
        failed.append(f"{path}: anchor found {s.count(old)} times: {old.strip()[:90]!r}"); return
    _write(path, s.replace(old, new), crlf)

if "slides.announce.song.on" not in _read(SL)[0]:
    sys.exit("apply_announce_buttons.py has not been applied here, so nothing was changed. Run it first.")

# ---- main.rs: whatever empties the layer switches the green buttons off
edit(M, "                running.home_state.announce_overlay = None;\n            }\n",
        "                running.home_state.announce_overlay = None;\n"
        "                running.home_state.announce_songs.clear();\n"
        "                running.home_state.announce_playlists.clear();\n            }\n",
        "running.home_state.announce_songs.clear();")

# ---- slides.rs: the song's button
edit(SL, """            match state.announce_songs.iter().position(|have| *have == song.id) {
                Some(held) => {
                    state.announce_songs.remove(held);
                }
                None => state.announce_songs.push(song.id),
            }
""", """            match state.announce_songs.iter().position(|have| *have == song.id) {
                Some(held) => {
                    // Off: the song comes off the layer too, when it is what is there.
                    state.announce_songs.remove(held);
                    if state.announcement_live.as_ref().is_some_and(|(what, _)| matches!(what, crate::announcements::Announce::Song(playing) if *playing == at)) {
                        state.announcement_request = Some(None);
                    }
                }
                None => {
                    // On: the song goes on the Announcements layer now, and the slides clicked in
                    // it after. One item is green at a time.
                    state.announce_playlists.clear();
                    state.announce_songs = vec![song.id];
                    state.announcement_request = Some(Some(crate::announcements::Announce::Song(at)));
                }
            }
""", "Announce::Song(playing) if *playing == at")
edit(SL, "t(\"slides.announce.song\", \"Announce: send the slides you click in this song to the Announcements layer\")",
         "t(\n                \"slides.announce.song\",\n                \"Announce: send this song to the Announcements layer; slides you click in it go there too\",\n            )",
         "send this song to the Announcements layer; slides you click in it go there too")
edit(SL, """                "Announcing: slides you click in this song go on the Announcements layer. Click to stop",""",
         """                "On the Announcements layer. Click to take it off",""",
         "On the Announcements layer. Click to take it off")

# ---- slides.rs: the playlist's button
edit(SL, """            match state.announce_playlists.iter().position(|have| have == playlist) {
                Some(held) => {
                    state.announce_playlists.remove(held);
                }
                None => state.announce_playlists.push(*playlist),
            }
""", """            match state.announce_playlists.iter().position(|have| have == playlist) {
                Some(held) => {
                    // Off: it stops on the layer too, when it is what is there.
                    state.announce_playlists.remove(held);
                    if state
                        .announcement_live
                        .as_ref()
                        .is_some_and(|(what, _)| *what == crate::announcements::Announce::MediaPlaylist(*playlist))
                    {
                        state.announcement_request = Some(None);
                    }
                }
                None if *count > 0 => {
                    // On: it plays round on the Announcements layer now, and the pictures and
                    // videos clicked in it after go there too. One item is green at a time.
                    state.announce_songs.clear();
                    state.announce_playlists = vec![*playlist];
                    state.announcement_request =
                        Some(Some(crate::announcements::Announce::MediaPlaylist(*playlist)));
                }
                None => {}
            }
""", "None if *count > 0 =>")
edit(SL, """                "Announce: send the pictures and videos you click in this playlist to the Announcements layer",""",
         """                "Announce: play this playlist on the Announcements layer; pictures and videos you click in it go there too",""",
         "play this playlist on the Announcements layer; pictures")
edit(SL, """                "Announcing: pictures and videos you click in this playlist go on the Announcements layer. Click to stop",""",
         """                "Playing on the Announcements layer. Click to stop",""",
         "Playing on the Announcements layer. Click to stop")

# ---- translations
SL_WORDS = {
 "de": ("Ankündigen: dieses Lied auf die Ankündigungsebene legen; angeklickte Folien daraus gehen ebenfalls dorthin",
        "Auf der Ankündigungsebene. Zum Abnehmen klicken",
        "Ankündigen: diese Wiedergabeliste auf der Ankündigungsebene abspielen; angeklickte Bilder und Videos daraus gehen ebenfalls dorthin",
        "Wird auf der Ankündigungsebene abgespielt. Zum Beenden klicken"),
 "es": ("Anunciar: poner esta canción en la capa de anuncios; las diapositivas que pulses en ella también irán allí",
        "En la capa de anuncios. Clic para quitarla",
        "Anunciar: reproducir esta lista en la capa de anuncios; las imágenes y vídeos que pulses en ella también irán allí",
        "Se reproduce en la capa de anuncios. Clic para parar"),
 "ru": ("Объявления: вывести эту песню на слой объявлений; нажатые в ней слайды тоже пойдут туда",
        "На слое объявлений. Нажмите, чтобы убрать",
        "Объявления: воспроизвести этот список на слое объявлений; нажатые в нём картинки и видео тоже пойдут туда",
        "Воспроизводится на слое объявлений. Нажмите, чтобы остановить"),
 "uk": ("Оголошення: вивести цю пісню в шар оголошень; натиснуті в ній слайди теж підуть туди",
        "У шарі оголошень. Натисніть, щоб прибрати",
        "Оголошення: відтворити цей список у шарі оголошень; натиснуті в ньому зображення й відео теж підуть туди",
        "Відтворюється в шарі оголошень. Натисніть, щоб зупинити"),
}
KEYS = ("slides.announce.song", "slides.announce.song.on", "slides.announce.playlist", "slides.announce.playlist.on")
for lang in LANGS:
    p = LOC/lang/"slides.json"
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    if SL_WORDS[lang][1] in raw:
        print(f"already done: {lang}/slides.json"); continue
    out, seen = [], set()
    for line in raw.split(nl):
        k = line.strip().split(":")[0].strip().strip('"') if line.strip().startswith('"') else ""
        if k in KEYS:
            line = f'  {json.dumps(k)}: {json.dumps(SL_WORDS[lang][KEYS.index(k)], ensure_ascii=False)},'
            seen.add(k)
        out.append(line)
    if len(seen) != 4:
        failed.append(f"{p}: the four slides.announce lines were not all found"); continue
    text = nl.join(out); json.loads(text); p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/slides.json")

if failed:
    for path, data in SNAPSHOT.items():
        path.write_bytes(data)
    print("\nCOULD NOT APPLY, so every file was put back as it was:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
