#!/usr/bin/env python3
"""Step 2 (run after apply_announce_what_shows.py): the orange light becomes a two-way
Announce switch. Run from the repo root:  python3 apply_announce_mode.py
  - click: on (green). What is live goes on the Announcements layer, and every slide you put
    on screen afterwards goes there too (nothing clears it) until you click again.
  - click again: off, and the Announcements layer is cleared.
Matches text, not line numbers; handles LF and CRLF; safe to run twice."""
import json, pathlib, sys

ROOT = pathlib.Path(".")
SRC = ROOT / "crates/sp-app/src"
LOC = ROOT / "crates/sp-app/locales"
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

# home.rs: the switch's state
edit(SRC/"home.rs",
"    pub announce_live_request: bool,\n",
"    pub announce_live_request: bool,\n"
"    /// Announce is on (the green light): slides put on screen go on the Announcements layer\n"
"    /// instead, until it is switched off.\n"
"    pub announce_mode: bool,\n",
"pub announce_mode: bool,")
edit(SRC/"home.rs",
"            announce_live_request: false,\n",
"            announce_live_request: false,\n            announce_mode: false,\n",
"announce_mode: false,")

# studio.rs: the light, green while Announce is on, orange when only live, always clickable
edit(SRC/"studio.rs",
"""    if on_screen {
        let grown = if light_key.hovered() { 8.0 } else { 6.5 };
        ui.painter().circle_filled(light, grown, TALLY.gamma_multiply(0.3));
        ui.painter().circle_filled(light, 3.5, TALLY);
    } else {
        ui.painter().circle_filled(light, 3.5, Color32::from_rgb(0x3a, 0x3a, 0x3a));
    }
    let light_hint = light_key.hint_or_greyed(
        t("right.preview.announce.hint", "Put what is on screen on the Announcements layer"),
        (!on_screen).then_some(t("right.preview.announce.idle", "Nothing is showing to announce")),
    );
    if on_screen && light_hint.clicked() {
        state.announce_live_request = true;
    }
""",
"""    let hovered = light_key.hovered();
    if state.announce_mode {
        // Announce is on: green, ringed, whatever shows.
        ui.painter().circle_filled(light, if hovered { 8.5 } else { 7.0 }, READY.gamma_multiply(0.3));
        ui.painter().circle_filled(light, 3.5, READY);
        ui.painter().circle_stroke(light, 7.0, Stroke::new(1.0, READY));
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
    let light_hint = light_key.hint(if state.announce_mode {
        t(
            "right.preview.announce.on",
            "Announce is on: slides you put on screen go on the Announcements layer. Click to stop",
        )
    } else {
        t(
            "right.preview.announce.hint",
            "Announce: put what is on screen on the Announcements layer, and keep new slides there until clicked again",
        )
    });
    if light_hint.clicked() {
        state.announce_live_request = true;
    }
""", "right.preview.announce.on")

edit(SRC/"studio.rs",
"""    // The light is also a key: it puts whatever is on screen on the Announcements layer (the
    // slide when one shows, else the picture or video), where it stays when the layers it
    // came from are cleared. It acts only while something shows.
""",
"""    // The light is also a key, Announce: on (green), what is live goes on the Announcements
    // layer and so does every slide put on screen after it, until it is clicked again (off).
""", "The light is also a key, Announce")

# announcements.rs
A = SRC/"announcements.rs"
edit(A,
"        if what_shows {\n            self.announce_what_shows();\n        }\n",
"        if what_shows {\n            self.toggle_announce_mode();\n        }\n",
"self.toggle_announce_mode();")
# Announce on with only props or a message showing is fine now: it just waits for a slide.
edit(A,
"""        if let Some(running) = self.running.as_mut() {
            running.home_state.notices.refuse(t(
                "right.preview.announce.only",
                "Only a slide, a picture or a video can go on the Announcements layer.",
            ));
            running.home_window.request_redraw();
        }
""", "", "// (nothing to hand over: Announce just waits for a slide)")
edit(A,
"impl crate::App {\n    /// Starts something on the Announcements layer, or stops it",
'''impl crate::App {
    /// The light beside the preview's Audience and Stage keys was clicked: Announce goes on or
    /// off. On, what is live goes on the Announcements layer (see `announce_what_shows`) and
    /// slides put on screen from now on go there too; off, the layer is cleared.
    pub(crate) fn toggle_announce_mode(&mut self) {
        // (nothing to hand over: Announce just waits for a slide)
        let Some(running) = self.running.as_mut() else { return };
        let on = !running.home_state.announce_mode;
        running.home_state.announce_mode = on;
        running.home_window.request_redraw();
        if on {
            self.announce_what_shows();
        } else {
            self.apply(vec![sp_engine::Command::Clear(sp_engine::Layer::Announcements)]);
        }
    }

    /// While Announce is on, a slide that has just gone on screen (a click, Next, a key, `sp`, a
    /// macro) goes on the Announcements layer instead, held, and comes off the slide layer; the
    /// song's place is kept, so Next goes on from it. Nothing takes the layer off but the
    /// light being switched off, or Clear on the layer. `live_before` is the slide live before
    /// the commands that were just applied.
    pub(crate) fn send_slide_to_announcements(&mut self, live_before: Option<sp_engine::SlideRef>) {
        if !self.running.as_ref().is_some_and(|running| running.home_state.announce_mode) {
            return;
        }
        let Some(at) = self.show.live() else { return };
        if Some(at) == live_before {
            return;
        }
        self.announcing = None;
        self.show_announcement_slide(at.presentation, at.slide);
        if let Some(on) = self.announcing.as_mut() {
            on.held = true;
        }
        self.show.apply(sp_engine::Command::Clear(sp_engine::Layer::Slides));
    }
}

impl crate::App {
    /// Starts something on the Announcements layer, or stops it''',
"fn send_slide_to_announcements")

# main.rs: right after the commands are applied, before a live slide would take announcements off
edit(SRC/"main.rs",
"        // A slide going on screen takes the announcements off every screen that shows slides, until\n",
"        // With Announce on, a slide that went on screen goes on the Announcements layer instead.\n"
"        self.send_slide_to_announcements(live_before);\n"
"        // A slide going on screen takes the announcements off every screen that shows slides, until\n",
"self.send_slide_to_announcements(live_before);")

# translations
HINT = {
 "de": "Auf die Ankündigungsebene legen: was gerade angezeigt wird, und neue Folien, bis erneut geklickt wird",
 "es": "Pasar a la capa de anuncios lo que se muestra, y las diapositivas nuevas, hasta volver a hacer clic",
 "ru": "Вывести показанное на слой объявлений, и новые слайды тоже, пока снова не нажмёте",
 "uk": "Вивести показане в шар оголошень, і нові слайди теж, доки знову не натиснете",
}
ON = {
 "de": "Ankündigen ist an: Folien, die du anzeigst, gehen auf die Ankündigungsebene. Zum Beenden klicken",
 "es": "Anunciar está activo: las diapositivas que pongas en pantalla van a la capa de anuncios. Clic para parar",
 "ru": "Объявления включены: слайды, которые вы выводите на экран, попадают на слой объявлений. Нажмите, чтобы выключить",
 "uk": "Оголошення увімкнено: слайди, які ви виводите на екран, потрапляють у шар оголошень. Натисніть, щоб вимкнути",
}
for lang in HINT:
    p = LOC/lang/"right.json"
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    if '"right.preview.announce.on"' in raw:
        print(f"already done: {lang}/right.json"); continue
    out, hit = [], False
    for line in raw.split(nl):
        if line.strip().startswith('"right.preview.announce.hint"'):
            line = f'  {json.dumps("right.preview.announce.hint")}: {json.dumps(HINT[lang], ensure_ascii=False)},'
            out.append(line)
            out.append(f'  {json.dumps("right.preview.announce.on")}: {json.dumps(ON[lang], ensure_ascii=False)},')
            hit = True
            continue
        out.append(line)
    if not hit:
        failed.append(f"{p}: no right.preview.announce.hint line (run the first script first)"); continue
    text = nl.join(out); json.loads(text)
    p.write_bytes(text.encode("utf-8")); print(f"edited: {lang}/right.json")

if failed:
    print("\nCOULD NOT APPLY:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
