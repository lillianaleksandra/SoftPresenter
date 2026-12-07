#!/usr/bin/env python3
"""Step 5: the Announcements layer works in lanes, each cleared on its own.
Run AFTER apply_all_announce.py, from the repo root:  python3 apply_announce_model.py
(matches text; LF/CRLF; safe to run twice)

  - The light is a plain switch: Output (orange/grey) or Announce (green, ringed, and a green
    frame round the preview). Switching never clears anything.
  - Over the preview's picture: "x Slide" / "x Media" / "x All" keys take just that part off
    the Announcements layer (they show only when there is something to take off), and HOLD
    moves the live slide and media there and clears the slide and media layers.
  - Alt-click a slide, picture, video or playlist to send just that one to Announcements,
    whatever the switch says.
  - Slides put on screen no longer take the Announcements layer off while Announce is on or a
    slide is held there; only its own keys, Clear All or the switch's Stop do."""
import json, pathlib, sys

SRC = pathlib.Path(".") / "crates/sp-app/src"
LOC = pathlib.Path(".") / "crates/sp-app/locales"
failed = []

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
        failed.append(f"{path}: anchor found {s.count(old)} times: {old.strip()[:80]!r}"); return
    _write(path, s.replace(old, new), crlf)

def edit_between(path, start, end, new, marker):
    """Replaces everything from `start` to the end of `end` (both must occur once)."""
    s, crlf = _read(path)
    if marker in s:
        print(f"already done: {pathlib.Path(path).name} ({marker[:40]!r})"); return
    if s.count(start) != 1 or s.count(end) != 1 or s.index(start) > s.index(end):
        failed.append(f"{path}: start/end anchors not found once, in order: {start.strip()[:60]!r} .. {end.strip()[:60]!r}"); return
    a = s.index(start); b = s.index(end) + len(end)
    _write(path, s[:a] + new + s[b:], crlf)

H, S, A, M = SRC/"home.rs", SRC/"studio.rs", SRC/"announcements.rs", SRC/"main.rs"

# ---- home.rs: what the preview's keys ask for, and whether Alt is down
edit(H, "    pub announce_overlay: Option<(usize, usize)>,\n",
        "    pub announce_overlay: Option<(usize, usize)>,\n"
        "    /// A key over the preview asked for this to be done to the Announcements layer.\n"
        "    pub announce_action: Option<crate::announcements::AnnounceAction>,\n"
        "    /// Whether Alt is held as the window draws: an Alt-click sends just that one thing to\n"
        "    /// the Announcements layer.\n"
        "    pub alt_down: bool,\n", "pub announce_action:")
edit(H, "            announce_overlay: None,\n",
        "            announce_overlay: None,\n            announce_action: None,\n            alt_down: false,\n",
        "announce_action: None,")
edit(H, "    crate::quick_help::set_on(ui.ctx(), state.quick_help);\n    let commands = home_view(",
        "    crate::quick_help::set_on(ui.ctx(), state.quick_help);\n    state.alt_down = ui.input(|input| input.modifiers.alt);\n    let commands = home_view(",
        "state.alt_down = ui.input")

# ---- announcements.rs
edit(A, "impl crate::App {\n    /// The light beside the preview's Audience and Stage keys was clicked",
'''/// What a key over the preview's picture asks of the Announcements layer.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AnnounceAction {
    /// Move the live slide and media there, clearing the slide and media layers.
    Hold,
    /// Take just the slide off it.
    ClearSlide,
    /// Take just the picture or video off it.
    ClearMedia,
    /// Empty it.
    ClearAll,
}

impl crate::App {
    /// The light beside the preview's Audience and Stage keys was clicked''', "pub enum AnnounceAction")

edit_between(A, "    pub(crate) fn toggle_announce_mode(&mut self) {\n", "            self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);\n        }\n    }\n",
'''    pub(crate) fn toggle_announce_mode(&mut self) {
        // The light is a switch between the screens and the Announcements layer, and only that:
        // nothing already on either is moved or cleared.
        if let Some(running) = self.running.as_mut() {
            running.home_state.announce_mode = !running.home_state.announce_mode;
            running.home_window.request_redraw();
        }
    }

    /// Whether a slide going on screen leaves the Announcements layer alone: Announce is on, a
    /// slide is held there, or Alt is down for a one-off.
    pub(crate) fn keeps_announcements(&self) -> bool {
        self.running.as_ref().is_some_and(|running| {
            running.home_state.announce_mode
                || running.home_state.announce_overlay.is_some()
                || running.home_state.alt_down
        })
    }

    /// A key over the preview's picture: Hold, or a part of the layer to take off.
    pub(crate) fn announce_action(&mut self, action: AnnounceAction) {
        match action {
            AnnounceAction::Hold => self.hold_what_shows(),
            AnnounceAction::ClearSlide => self.clear_announced_slide(),
            AnnounceAction::ClearMedia => self.clear_announced_media(),
            AnnounceAction::ClearAll => {
                self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);
            }
        }
    }

    /// Hold: the live slide and the picture or video on the media layer go on the Announcements
    /// layer (the slide over the media), and come off the slide and media layers.
    fn hold_what_shows(&mut self) {
        let slide = self.show.live();
        let media = self.show.live_media().and_then(|index| self.show.media().get(index)).map(|item| item.id);
        if slide.is_none() && media.is_none() {
            return;
        }
        if let Some(at) = slide {
            self.announce_slide(at.presentation, at.slide);
        }
        if let Some(id) = media {
            self.start_announcement(Announce::Media(id));
        }
        let mut cleared = Vec::new();
        if slide.is_some() {
            cleared.push(sp_engine::Command::Clear(sp_engine::Layer::Slides));
        }
        if media.is_some() {
            cleared.push(sp_engine::Command::Clear(sp_engine::Layer::Media));
        }
        self.apply(cleared);
    }

    /// Takes just the slide off the Announcements layer; a picture or video there stays.
    fn clear_announced_slide(&mut self) {
        if let Some(running) = self.running.as_mut() {
            running.home_state.announce_overlay = None;
        }
        let (media_there, held) = self.announcing.as_ref().map_or((false, false), |on| (on.song().is_none(), on.held));
        if media_there {
            self.refresh_overlay();
        } else if held {
            self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);
        }
    }

    /// Takes just the picture or video off the Announcements layer; the slide there stays.
    fn clear_announced_media(&mut self) {
        if !self.announcing.as_ref().is_some_and(|on| on.song().is_none()) {
            return;
        }
        let slide = self.running.as_ref().and_then(|running| running.home_state.announce_overlay);
        // Clearing the layer forgets the slide, so it is put back on its own.
        self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);
        if let Some((song, at)) = slide {
            self.announce_slide(song, at);
        }
    }
''', "fn hold_what_shows")

edit(A, "        let held = self.running.as_ref().filter(|running| running.home_state.announce_mode);\n",
        "        let held = self.running.as_ref();\n", "        let held = self.running.as_ref();\n")
edit(A, "        if !self.running.as_ref().is_some_and(|running| running.home_state.announce_mode) {\n            return;\n        }\n        let Some(at) = self.show.live() else { return };",
        "        if !self.running.as_ref().is_some_and(|running| running.home_state.announce_mode || running.home_state.alt_down) {\n            return;\n        }\n        let Some(at) = self.show.live() else { return };",
        "running.home_state.announce_mode || running.home_state.alt_down) {")
edit(A, "    pub(crate) fn announce_what_shows(&mut self) {", "    #[allow(dead_code)]\n    pub(crate) fn announce_what_shows(&mut self) {", "#[allow(dead_code)]\n    pub(crate) fn announce_what_shows")
edit(A, "        let what_shows = std::mem::take(&mut state.announce_live_request);\n",
        "        let what_shows = std::mem::take(&mut state.announce_live_request);\n        let action = state.announce_action.take();\n", "let action = state.announce_action.take();")
edit(A, "        if what_shows {\n            self.toggle_announce_mode();\n        }\n",
        "        if what_shows {\n            self.toggle_announce_mode();\n        }\n        if let Some(action) = action {\n            self.announce_action(action);\n        }\n", "self.announce_action(action);")
# Alt-click or Announce on sends a click on media to the layer
edit(A, "    if !(state.announce_mode || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_media(",
        "    let sending = state.announce_mode || state.alt_down;\n    if !(sending || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_media(", "let sending = state.announce_mode || state.alt_down;\n    if !(sending || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_media(")
edit(A, "        .or_else(|| state.announce_mode.then_some((Announce::Media(item.id), Some(item.id))))",
        "        .or_else(|| sending.then_some((Announce::Media(item.id), Some(item.id))))", "sending.then_some((Announce::Media(item.id)")
edit(A, "    if !(state.announce_mode || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_playlist(",
        "    let sending = state.announce_mode || state.alt_down;\n    if !(sending || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_playlist(", "let sending = state.announce_mode || state.alt_down;\n    if !(sending || state.announcement_live.is_some()) {\n        return None;\n    }\n    of_playlist(")
edit(A, "        .or_else(|| state.announce_mode.then_some((Announce::MediaPlaylist(id), None)))",
        "        .or_else(|| sending.then_some((Announce::MediaPlaylist(id), None)))", "sending.then_some((Announce::MediaPlaylist(id)")

# ---- main.rs: a slide going on screen leaves the layer alone while it is kept
edit(M, "        if self.show.live().is_some() && self.show.live() != live_before {\n            self.announcements_off_for_slide();",
        "        if self.show.live().is_some() && self.show.live() != live_before && !self.keeps_announcements() {\n            self.announcements_off_for_slide();",
        "&& !self.keeps_announcements()")

# ---- studio.rs: the light, the green frame, the keys over the picture
edit_between(S, "    let hovered = light_key.hovered();\n",
    "    if light_hint.clicked() {\n        state.announce_live_request = true;\n    }\n",
'''    let hovered = light_key.hovered();
    let sending = state.announce_mode;
    if sending {
        // Clicks go to the Announcements layer: green, ringed, whatever shows.
        ui.painter().circle_filled(light, if hovered { 8.5 } else { 7.0 }, READY.gamma_multiply(0.3));
        ui.painter().circle_filled(light, 3.5, READY);
        ui.painter().circle_stroke(light, 7.0, Stroke::new(1.0, READY));
    } else if state.announcement_live.is_some() {
        // Something plays on the layer but clicks still go to the screens: a green dot, no ring.
        ui.painter().circle_filled(light, 3.5, READY);
        if hovered {
            ui.painter().circle_stroke(light, 7.0, Stroke::new(1.0, READY.gamma_multiply(0.6)));
        }
    } else if on_screen {
        let grown = if hovered { 8.0 } else { 6.5 };
        ui.painter().circle_filled(light, grown, TALLY.gamma_multiply(0.3));
        ui.painter().circle_filled(light, 3.5, TALLY);
    } else {
        ui.painter().circle_filled(light, 3.5, Color32::from_rgb(0x3a, 0x3a, 0x3a));
        if hovered {
            ui.painter().circle_stroke(light, 7.0, Stroke::new(1.0, Color32::from_rgb(0x3a, 0x3a, 0x3a)));
        }
    }
    let light_hint = light_key.hint(if sending {
        t(
            "right.preview.announce.on",
            "Sending to Announcements: slides and media you click go on the Announcements layer. Click to send to the screens again",
        )
    } else {
        t(
            "right.preview.announce.hint",
            "Send to Announcements: what you click next goes on the Announcements layer (Alt-click sends just one)",
        )
    });
    if light_hint.clicked() {
        state.announce_live_request = true;
    }
''', "Sending to Announcements: slides and media")

edit(S, "    ui.painter().rect_stroke(picture, CORNER, ring, StrokeKind::Outside);\n",
'''    let ring = if state.announce_mode { Stroke::new(2.0, READY) } else { ring };
    ui.painter().rect_stroke(picture, CORNER, ring, StrokeKind::Outside);
    // The Announcements layer, part by part: a key for each part takes just it off, and Hold
    // moves what is on screen there.
    {
        use crate::announcements::{Announce, AnnounceAction};
        let announced_slide = state.announce_overlay.is_some();
        let announced_media = state
            .announcement_live
            .as_ref()
            .is_some_and(|(what, _)| !matches!(what, Announce::Song(_)));
        let announced_any = state.announcement_live.is_some();
        let y = picture.max.y - 14.0;
        let mut x = picture.min.x + 8.0;
        if announced_slide {
            let words = t("right.preview.announce.slide", "× Slide").to_uppercase();
            let (rect, key) = picture_chip(ui, "announced slide", Some(x), None, y, &words, READY);
            x = rect.max.x + 6.0;
            if key.hint(t("right.preview.announce.slide.hint", "Take just the slide off the Announcements layer")).clicked() {
                state.announce_action = Some(AnnounceAction::ClearSlide);
            }
        }
        if announced_media {
            let words = t("right.preview.announce.media", "× Media").to_uppercase();
            let (rect, key) = picture_chip(ui, "announced media", Some(x), None, y, &words, READY);
            x = rect.max.x + 6.0;
            if key
                .hint(t("right.preview.announce.media.hint", "Take just the picture or video off the Announcements layer"))
                .clicked()
            {
                state.announce_action = Some(AnnounceAction::ClearMedia);
            }
        }
        if announced_any {
            let words = t("right.preview.announce.all", "× All").to_uppercase();
            let (_, key) = picture_chip(ui, "announced all", Some(x), None, y, &words, READY);
            if key.hint(t("right.preview.announce.all.hint", "Empty the Announcements layer")).clicked() {
                state.announce_action = Some(AnnounceAction::ClearAll);
            }
        }
        if show.live().is_some() || show.live_media().is_some() {
            let words = t("right.preview.announce.hold", "Hold").to_uppercase();
            let (_, key) = picture_chip(ui, "hold", None, Some(picture.max.x - 8.0), y, &words, TEXT);
            if key
                .hint(t(
                    "right.preview.announce.hold.hint",
                    "Move what is on screen to the Announcements layer, and clear the slide and media layers",
                ))
                .clicked()
            {
                state.announce_action = Some(AnnounceAction::Hold);
            }
        }
    }
''', "picture_chip(ui, \"announced slide\"")

edit(S, "fn preview_block(\n",
'''/// A small key over the preview's picture: its words in a dark pill, outlined in `ink`. It is
/// set from `left`, or ending at `right`, centred on `y`; gives where it went, and its response.
fn picture_chip(
    ui: &mut egui::Ui,
    salt: &str,
    left: Option<f32>,
    right: Option<f32>,
    y: f32,
    words: &str,
    ink: Color32,
) -> (Rect, egui::Response) {
    let galley = ui.painter().layout_no_wrap(words.to_owned(), FontId::proportional(10.5), ink);
    let size = vec2(galley.size().x + 14.0, 18.0);
    let x = match (left, right) {
        (Some(x), _) => x,
        (None, Some(x)) => x - size.x,
        (None, None) => 0.0,
    };
    let rect = Rect::from_min_size(pos2(x, y - size.y / 2.0), size);
    let response = ui.interact(rect, ui.scope_id().with(("picture chip", salt)), Sense::click());
    let fill = Color32::from_black_alpha(if response.hovered() { 235 } else { 190 });
    ui.painter().rect_filled(rect, 9.0, fill);
    ui.painter().rect_stroke(rect, 9.0, Stroke::new(1.0, ink), StrokeKind::Inside);
    ui.painter().galley(rect.center() - galley.size() / 2.0, galley, ink);
    (rect, response)
}

fn preview_block(
''', "fn picture_chip(")

# ---- translations
T = {
 "de": dict(hint="Alles, was du als Nächstes anklickst, geht auf die Ankündigungsebene (Alt-Klick: nur eines)",
            on="Senden an Ankündigungen ist an: Folien und Medien, die du anklickst, gehen auf die Ankündigungsebene. Zum Beenden klicken",
            slide="× Folie", media="× Medien", all="× Alles", hold="Halten",
            slide_hint="Nur die Folie von der Ankündigungsebene nehmen",
            media_hint="Nur Bild oder Video von der Ankündigungsebene nehmen",
            all_hint="Die ganze Ankündigungsebene leeren",
            hold_hint="Das Angezeigte auf die Ankündigungsebene verschieben und Folie und Medien leeren"),
 "es": dict(hint="Lo que pulses a continuación irá a la capa de anuncios (Alt-clic: solo una cosa)",
            on="Envío a anuncios activado: las diapositivas y medios que pulses van a la capa de anuncios. Clic para parar",
            slide="× Diapositiva", media="× Medios", all="× Todo", hold="Retener",
            slide_hint="Quitar solo la diapositiva de la capa de anuncios",
            media_hint="Quitar solo la imagen o el vídeo de la capa de anuncios",
            all_hint="Vaciar toda la capa de anuncios",
            hold_hint="Pasar lo que se muestra a la capa de anuncios y vaciar diapositiva y medios"),
 "ru": dict(hint="Всё, что вы нажмёте дальше, пойдёт на слой объявлений (Alt-щелчок: только одно)",
            on="Отправка на слой объявлений включена: слайды и медиа, которые вы нажимаете, идут на слой объявлений. Нажмите, чтобы выключить",
            slide="× Слайд", media="× Медиа", all="× Всё", hold="Удержать",
            slide_hint="Убрать со слоя объявлений только слайд",
            media_hint="Убрать со слоя объявлений только картинку или видео",
            all_hint="Очистить весь слой объявлений",
            hold_hint="Перенести показанное на слой объявлений и очистить слайд и медиа"),
 "uk": dict(hint="Усе, що ви натиснете далі, піде в шар оголошень (Alt-клацання: лише одне)",
            on="Надсилання в оголошення увімкнено: слайди й медіа, які ви натискаєте, йдуть у шар оголошень. Натисніть, щоб вимкнути",
            slide="× Слайд", media="× Медіа", all="× Усе", hold="Утримати",
            slide_hint="Прибрати з шару оголошень лише слайд",
            media_hint="Прибрати з шару оголошень лише зображення або відео",
            all_hint="Очистити весь шар оголошень",
            hold_hint="Перенести показане в шар оголошень і очистити слайд та медіа"),
}
for lang, w in T.items():
    p = LOC/lang/"right.json"
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    if '"right.preview.announce.hold"' in raw:
        print(f"already done: {lang}/right.json"); continue
    fresh = [("right.preview.announce.slide", w["slide"]), ("right.preview.announce.slide.hint", w["slide_hint"]),
             ("right.preview.announce.media", w["media"]), ("right.preview.announce.media.hint", w["media_hint"]),
             ("right.preview.announce.all", w["all"]), ("right.preview.announce.all.hint", w["all_hint"]),
             ("right.preview.announce.hold", w["hold"]), ("right.preview.announce.hold.hint", w["hold_hint"])]
    out, seen = [], set()
    for line in raw.split(nl):
        key = line.strip().split(":")[0].strip('"') if line.strip().startswith('"') else ""
        if key in ("right.preview.announce.hint", "right.preview.announce.on"):
            val = w["hint"] if key.endswith(".hint") else w["on"]
            out.append(f'  {json.dumps(key)}: {json.dumps(val, ensure_ascii=False)},')
            seen.add(key)
            if key == "right.preview.announce.on":
                out += [f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},' for k, v in fresh]
            continue
        out.append(line)
    if seen != {"right.preview.announce.hint", "right.preview.announce.on"}:
        failed.append(f"{p}: the earlier steps' announce.hint / announce.on lines are not there (run apply_all_announce.py first)")
        continue
    text = nl.join(out); json.loads(text)
    p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/right.json")

if failed:
    print("\nCOULD NOT APPLY:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
