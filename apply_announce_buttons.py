#!/usr/bin/env python3
"""The Announce button on every song and media playlist.

Run from the repo root, on a tree that has the earlier Announce steps (apply_all_announce.py),
but NOT apply_announce_model.py:      python3 apply_announce_buttons.py

  - A green megaphone button on each song's bar (after Notes) and each media playlist's bar
    (after the chevron). While it is on, the slides you click in that song, and the pictures and
    videos you click in that playlist, go on the Announcements layer instead of the screens.
    Click it again to stop. A slide there is drawn over any picture or video on the layer.
  - The preview's light is green when anything is on the Announcements layer, orange when not.
    Click it when green to clear the layer; click it when orange to put what is on screen there.
  - While any of those buttons is on, or a slide is held there, a slide put on screen leaves
    the Announcements layer alone. With none on, it behaves as it always did.
If any step cannot be applied, every file is put back as it was."""
import json, pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
LOC = pathlib.Path(".") / "crates/sp-app/locales"
H, S, A, M, SL = SRC/"home.rs", SRC/"studio.rs", SRC/"announcements.rs", SRC/"main.rs", SRC/"home/slides.rs"
LANGS = ("de", "es", "ru", "uk")
FILES = [H, S, A, M, SL] + [LOC/l/f for l in LANGS for f in ("right.json", "slides.json")]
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

def edit_between(path, start, end, new, marker):
    s, crlf = _read(path)
    if marker in s:
        print(f"already done: {pathlib.Path(path).name} ({marker[:40]!r})"); return
    if s.count(start) != 1 or s.count(end) != 1 or s.index(start) > s.index(end):
        failed.append(f"{path}: start/end not found once, in order: {start.strip()[:60]!r} .. {end.strip()[:60]!r}"); return
    a = s.index(start); b = s.index(end) + len(end)
    _write(path, s[:a] + new + s[b:], crlf)

# ---- what must be there already
needs = [(H, "pub announce_overlay:"), (A, "fn with_overlay"), (A, "fn announce_slide"),
         (A, "fn toggle_announce_mode"), (S, "right.preview.announce.on")]
missing = [f"{p.name}: {t}" for p, t in needs if t not in _read(p)[0]]
if missing or "fn hold_what_shows" in _read(A)[0]:
    why = "The earlier Announce steps are not all here (run apply_all_announce.py first)" if missing else \
          "apply_announce_model.py was applied: undo it first (git stash / git restore)"
    print(why + ", so nothing was changed.")
    for m in missing: print("  missing " + m)
    sys.exit(1)

# ---- home.rs: which songs and playlists announce
edit(H, "    pub announce_overlay: Option<(usize, usize)>,\n",
        "    pub announce_overlay: Option<(usize, usize)>,\n"
        "    /// The songs (by id) whose Announce button is on: a slide clicked in one goes on the\n"
        "    /// Announcements layer.\n    pub announce_songs: Vec<sp_model::Uuid>,\n"
        "    /// The media playlists (by id) whose Announce button is on: a picture or video clicked\n"
        "    /// in one goes on the Announcements layer.\n    pub announce_playlists: Vec<sp_model::Uuid>,\n",
        "pub announce_songs:")
edit(H, "            announce_overlay: None,\n",
        "            announce_overlay: None,\n            announce_songs: Vec::new(),\n            announce_playlists: Vec::new(),\n",
        "announce_songs: Vec::new(),")

# ---- main.rs
edit(M, """            // Clear All, and Clear Announcements, also forget the slide Announce held; Clear All
            // switches Announce off.
            if matches!(command, Command::ClearAll | Command::Clear(sp_engine::Layer::Announcements)) {
                running.home_state.announce_overlay = None;
                if matches!(command, Command::ClearAll) {
                    running.home_state.announce_mode = false;
                }
            }
""", """            // Clear All, and Clear Announcements, also forget the slide held on the layer.
            if matches!(command, Command::ClearAll | Command::Clear(sp_engine::Layer::Announcements)) {
                running.home_state.announce_overlay = None;
            }
""", "also forget the slide held on the layer.")
edit(M, "        if self.show.live().is_some() && self.show.live() != live_before {\n            self.announcements_off_for_slide();",
        "        if self.show.live().is_some() && self.show.live() != live_before && !self.keeps_announcements() {\n            self.announcements_off_for_slide();",
        "&& !self.keeps_announcements()")

# ---- studio.rs
edit(S, "        state.announce_mode = !announcing;\n", "", "NEVER-PRESENT-MARKER-1") if "state.announce_mode = !announcing;" in _read(S)[0] else None
edit_between(S, "    let hovered = light_key.hovered();\n",
    "    if light_hint.clicked() {\n        state.announce_live_request = true;\n    }\n",
'''    let hovered = light_key.hovered();
    // Green when something is on the Announcements layer, orange when nothing is. A click on
    // green clears the layer; a click on orange puts what is on screen there.
    let announced = state.announcement_live.is_some() || state.announce_overlay.is_some();
    let colour = if announced { READY } else { TALLY };
    ui.painter().circle_filled(light, if hovered { 8.5 } else { 7.0 }, colour.gamma_multiply(0.3));
    ui.painter().circle_filled(light, 3.5, colour);
    if announced {
        ui.painter().circle_stroke(light, 7.0, Stroke::new(1.0, READY));
    }
    let light_hint = light_key.hint(if announced {
        t("right.preview.announce.on", "Something is on the Announcements layer. Click to clear it")
    } else {
        t(
            "right.preview.announce.hint",
            "Nothing is on the Announcements layer. Click to put what is on screen there",
        )
    });
    if light_hint.clicked() {
        state.announce_live_request = true;
    }
''', "Something is on the Announcements layer. Click to clear it")
edit(S, "/// The \"more\" button at the end of a row, a strip or a bar:",
'''/// The Announce button on a song's or a media playlist's bar: a megaphone, green while it is on.
pub fn announce_key(ui: &egui::Ui, rect: Rect, id: egui::Id, strength: f32, on: bool) -> egui::Response {
    let response = ui.interact(rect, id, Sense::click());
    if on {
        ui.painter().rect_filled(rect, RADIUS, READY.gamma_multiply(0.25));
    } else if response.hovered() {
        ui.painter().rect_filled(rect, RADIUS, BUTTON);
    }
    let ink = if on {
        READY
    } else if response.hovered() {
        TEXT
    } else {
        TEXT_DIM.gamma_multiply(strength)
    };
    icons::paint(ui.painter(), Icon::Megaphone, Rect::from_center_size(rect.center(), egui::Vec2::splat(14.0)), ink);
    response
}

/// The "more" button at the end of a row, a strip or a bar:''', "pub fn announce_key(")

# ---- announcements.rs
edit_between(A, "pub fn for_media(state: &crate::home::HomeState, item: &sp_model::MediaItem) -> Option<(Announce, Option<Uuid>)> {\n",
    "        .or_else(|| state.announce_mode.then_some((Announce::MediaPlaylist(id), None)))\n}\n",
'''pub fn for_media(state: &crate::home::HomeState, item: &sp_model::MediaItem) -> Option<(Announce, Option<Uuid>)> {
    state
        .media_playlists
        .iter()
        .find(|playlist| state.announce_playlists.contains(&playlist.id) && playlist.has(&item.path))
        .map(|playlist| (Announce::MediaPlaylist(playlist.id), Some(item.id)))
}

/// The same for a media playlist clicked in a playlist, or started by the keys: it plays round on
/// the Announcements layer while its Announce button is on; `None` for the media layer.
pub fn for_media_playlist(state: &crate::home::HomeState, id: Uuid) -> Option<(Announce, Option<Uuid>)> {
    state.announce_playlists.contains(&id).then_some((Announce::MediaPlaylist(id), None))
}
''', "state.announce_playlists.contains(&id).then_some")
for name in ("fn chosen<'a>(", "fn canva_folder()", "fn of_media(", "fn of_playlist("):
    edit(A, "\n" + name, "\n#[allow(dead_code)]\n" + name, "#[allow(dead_code)]\n" + name)

edit_between(A, "    pub(crate) fn toggle_announce_mode(&mut self) {\n",
    "            self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);\n        }\n    }\n",
'''    pub(crate) fn toggle_announce_mode(&mut self) {
        // Green (something is on the layer): clear it. Orange: put what is on screen there.
        let on_layer = self.announcing.is_some()
            || self.running.as_ref().is_some_and(|running| running.home_state.announce_overlay.is_some());
        if on_layer {
            self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);
        } else {
            self.announce_what_shows();
        }
    }

    /// Whether a slide going on screen leaves the Announcements layer alone: a song or media
    /// playlist has its Announce button on, or a slide is held on the layer.
    pub(crate) fn keeps_announcements(&self) -> bool {
        self.running.as_ref().is_some_and(|running| {
            let state = &running.home_state;
            state.announce_overlay.is_some() || !state.announce_songs.is_empty() || !state.announce_playlists.is_empty()
        })
    }
''', "fn keeps_announcements")
edit(A, "        let held = self.running.as_ref().filter(|running| running.home_state.announce_mode);\n",
        "        let held = self.running.as_ref();\n", "        let held = self.running.as_ref();\n")
edit(A, "        if !self.running.as_ref().is_some_and(|running| running.home_state.announce_mode) {\n            return;\n        }\n", "",
        "let announced = self.running.as_ref().is_some_and(|running| {")
edit(A, "        if Some(at) == live_before {\n            return;\n        }\n",
        "        if Some(at) == live_before {\n            return;\n        }\n"
        "        // Only a slide of a song whose Announce button is on.\n"
        "        let song = self.show.presentations().get(at.presentation).map(|song| song.id);\n"
        "        let announced = self.running.as_ref().is_some_and(|running| {\n"
        "            song.is_some_and(|song| running.home_state.announce_songs.contains(&song))\n"
        "        });\n"
        "        if !announced {\n            return;\n        }\n",
        "let announced = self.running.as_ref().is_some_and(|running| {")
edit(A, "    /// While Announce is on, a slide that has just gone on screen (a click, Next, a key, `sp`, a\n",
        "    /// While a song's Announce button is on, a slide of it that has just gone on screen (a click, Next, a key, `sp`, a\n",
        "While a song's Announce button is on, a slide")

# ---- slides.rs
edit(SL, "        if notes.clicked() {\n            state.show_notes = !state.show_notes;\n        }\n",
'''        if notes.clicked() {
            state.show_notes = !state.show_notes;
        }
        // Announce: the slides clicked in this song go on the Announcements layer.
        let announcing = state.announce_songs.contains(&song.id);
        let words = if announcing {
            t(
                "slides.announce.song.on",
                "Announcing: slides you click in this song go on the Announcements layer. Click to stop",
            )
        } else {
            t("slides.announce.song", "Announce: send the slides you click in this song to the Announcements layer")
        };
        if crate::studio::announce_key(ui, place(), id.with("announce"), strength, announcing).hint(words).clicked() {
            match state.announce_songs.iter().position(|have| *have == song.id) {
                Some(held) => {
                    state.announce_songs.remove(held);
                }
                None => state.announce_songs.push(song.id),
            }
        }
''', "slides.announce.song.on")
edit(SL, "        if icon_button(ui, place(), id.with(\"open loop\"), chevron, strength, *is_open).hint(hint).clicked() {\n            toggle_open_playlist(state, *playlist);\n        }\n",
'''        if icon_button(ui, place(), id.with("open loop"), chevron, strength, *is_open).hint(hint).clicked() {
            toggle_open_playlist(state, *playlist);
        }
        // Announce: the pictures and videos clicked in this playlist go on the Announcements layer.
        let announcing = state.announce_playlists.contains(playlist);
        let words = if announcing {
            t(
                "slides.announce.playlist.on",
                "Announcing: pictures and videos you click in this playlist go on the Announcements layer. Click to stop",
            )
        } else {
            t(
                "slides.announce.playlist",
                "Announce: send the pictures and videos you click in this playlist to the Announcements layer",
            )
        };
        if crate::studio::announce_key(ui, place(), id.with("announce loop"), strength, announcing).hint(words).clicked() {
            match state.announce_playlists.iter().position(|have| have == playlist) {
                Some(held) => {
                    state.announce_playlists.remove(held);
                }
                None => state.announce_playlists.push(*playlist),
            }
        }
''', "slides.announce.playlist.on")

# ---- translations
R = {  # right.json: the light, green or orange
 "de": ("Auf der Ankündigungsebene liegt etwas. Zum Leeren klicken",
        "Auf der Ankündigungsebene liegt nichts. Klicken, um das Angezeigte dorthin zu legen"),
 "es": ("Hay algo en la capa de anuncios. Clic para vaciarla",
        "No hay nada en la capa de anuncios. Clic para poner ahí lo que se muestra"),
 "ru": ("На слое объявлений что-то есть. Нажмите, чтобы очистить",
        "На слое объявлений ничего нет. Нажмите, чтобы поместить туда показанное"),
 "uk": ("У шарі оголошень щось є. Натисніть, щоб очистити",
        "У шарі оголошень нічого немає. Натисніть, щоб помістити туди показане"),
}
Sl = {  # slides.json: the buttons on a song's and a playlist's bar
 "de": ("Ankündigen: Folien, die du in diesem Lied anklickst, gehen auf die Ankündigungsebene",
        "Ankündigen ist an: Folien, die du in diesem Lied anklickst, gehen auf die Ankündigungsebene. Zum Beenden klicken",
        "Ankündigen: Bilder und Videos, die du in dieser Wiedergabeliste anklickst, gehen auf die Ankündigungsebene",
        "Ankündigen ist an: Bilder und Videos dieser Wiedergabeliste gehen auf die Ankündigungsebene. Zum Beenden klicken"),
 "es": ("Anunciar: las diapositivas que pulses en esta canción van a la capa de anuncios",
        "Anunciar está activo: las diapositivas que pulses en esta canción van a la capa de anuncios. Clic para parar",
        "Anunciar: las imágenes y vídeos que pulses en esta lista van a la capa de anuncios",
        "Anunciar está activo: las imágenes y vídeos de esta lista van a la capa de anuncios. Clic para parar"),
 "ru": ("Объявления: слайды, которые вы нажимаете в этой песне, идут на слой объявлений",
        "Объявления включены: слайды, которые вы нажимаете в этой песне, идут на слой объявлений. Нажмите, чтобы выключить",
        "Объявления: картинки и видео, которые вы нажимаете в этом списке, идут на слой объявлений",
        "Объявления включены: картинки и видео этого списка идут на слой объявлений. Нажмите, чтобы выключить"),
 "uk": ("Оголошення: слайди, які ви натискаєте в цій пісні, йдуть у шар оголошень",
        "Оголошення увімкнено: слайди, які ви натискаєте в цій пісні, йдуть у шар оголошень. Натисніть, щоб вимкнути",
        "Оголошення: зображення й відео, які ви натискаєте в цьому списку, йдуть у шар оголошень",
        "Оголошення увімкнено: зображення й відео цього списку йдуть у шар оголошень. Натисніть, щоб вимкнути"),
}
def keyname(line):
    line = line.strip()
    return line.split(":")[0].strip().strip('"') if line.startswith('"') else ""
for lang in LANGS:
    # right.json: new words for the two states of the light
    p = LOC/lang/"right.json"
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    on, off = R[lang]
    if on in raw:
        print(f"already done: {lang}/right.json")
    else:
        out, seen = [], set()
        for line in raw.split(nl):
            k = keyname(line)
            if k in ("right.preview.announce.on", "right.preview.announce.hint"):
                line = f'  {json.dumps(k)}: {json.dumps(on if k.endswith(".on") else off, ensure_ascii=False)},'
                seen.add(k)
            out.append(line)
        if len(seen) != 2:
            failed.append(f"{p}: announce.on / announce.hint lines not found"); continue
        text = nl.join(out); json.loads(text); p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/right.json")
    # slides.json: four new keys after slides.notes
    p = LOC/lang/"slides.json"
    raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    if '"slides.announce.song"' in raw:
        print(f"already done: {lang}/slides.json"); continue
    keys = ("slides.announce.song", "slides.announce.song.on", "slides.announce.playlist", "slides.announce.playlist.on")
    out, hit = [], False
    for line in raw.split(nl):
        out.append(line)
        if keyname(line) == "slides.notes":
            hit = True
            out += [f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},' for k, v in zip(keys, Sl[lang])]
    if not hit:
        failed.append(f"{p}: slides.notes line not found"); continue
    text = nl.join(out); json.loads(text); p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/slides.json")

if failed:
    for path, data in SNAPSHOT.items():
        path.write_bytes(data)
    print("\nCOULD NOT APPLY, so every file was put back as it was:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
