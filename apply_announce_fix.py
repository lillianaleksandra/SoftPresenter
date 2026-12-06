#!/usr/bin/env python3
"""Step 4: fixes Announce so media only goes to the Announcements layer while Announce is on
(green), and puts a slide and media on the layer together.
Run AFTER apply_announce_what_shows.py, apply_announce_mode.py and apply_announce_playlist.py,
from the repo root:  python3 apply_announce_fix.py     (matches text; LF/CRLF; safe twice)

  - Announce off: media goes to the Media layer, as normal.
  - Announce on (the light, or right-click a media playlist > Play on Announcements Layer):
    green; media you click, and slides you put on screen, go on the Announcements layer.
    A slide and a picture/video are shown together there (words over the media), and the
    Media layer underneath is left alone, so clearing Announcements leaves your background.
  - Clear All switches Announce off. Clear on the Announcements layer empties it (Announce
    stays on until you click the light)."""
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

H, S, A, M = SRC/"home.rs", SRC/"studio.rs", SRC/"announcements.rs", SRC/"main.rs"

# home.rs: the slide Announce is holding
edit(H, "    pub announce_mode: bool,\n",
        "    pub announce_mode: bool,\n"
        "    /// The slide (presentation, slide) Announce holds on the Announcements layer, drawn over\n"
        "    /// any picture or video playing there.\n"
        "    pub announce_overlay: Option<(usize, usize)>,\n", "pub announce_overlay:")
edit(H, "            announce_mode: false,\n",
        "            announce_mode: false,\n            announce_overlay: None,\n", "announce_overlay: None,")

# studio.rs: clicking media no longer switches Announce on by itself (that made it stick)
edit(S, "        Some(click) => {\n            state.announcement_click = Some(click);\n            state.announce_mode = true;\n        }\n        None => commands.push(Command::ShowMedia(index)),",
        "        Some(click) => state.announcement_click = Some(click),\n        None => commands.push(Command::ShowMedia(index)),",
        "        Some(click) => state.announcement_click = Some(click),\n        None => commands.push(Command::ShowMedia(index)),")
edit(S, "        Some(click) => {\n            state.announcement_click = Some(click);\n            state.announce_mode = true;\n        }\n        None => state.media_request = Some(crate::home::MediaRequest::PlayPlaylist(Some(id))),",
        "        Some(click) => state.announcement_click = Some(click),\n        None => state.media_request = Some(crate::home::MediaRequest::PlayPlaylist(Some(id))),",
        "        Some(click) => state.announcement_click = Some(click),\n        None => state.media_request = Some(crate::home::MediaRequest::PlayPlaylist(Some(id))),")

# announcements.rs: media goes to the layer only while Announce is on (or the layer plays)
edit(A, "    of_media(item, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n        .or_else(",
        "    if !(state.announce_mode || state.announcement_live.is_some()) {\n        return None;\n    }\n"
        "    of_media(item, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n        .or_else(",
        "    }\n    of_media(item, state.announced_last")
edit(A, "    of_playlist(id, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n        .or_else(",
        "    if !(state.announce_mode || state.announcement_live.is_some()) {\n        return None;\n    }\n"
        "    of_playlist(id, state.announced_last, &state.macros, &state.media_playlists, &canva_folder())\n        .or_else(",
        "    }\n    of_playlist(id, state.announced_last")

# a slide goes on the layer together with any media there
edit(A, "        if let Some(at) = self.show.live() {\n            self.announcing = None;\n            self.show_announcement_slide(at.presentation, at.slide);\n            if let Some(on) = self.announcing.as_mut() {\n                on.held = true;\n            }\n            return;\n        }",
        "        if let Some(at) = self.show.live() {\n            self.announce_slide(at.presentation, at.slide);\n            return;\n        }",
        "            self.announce_slide(at.presentation, at.slide);\n            return;")
edit(A, "        self.announcing = None;\n        self.show_announcement_slide(at.presentation, at.slide);\n        if let Some(on) = self.announcing.as_mut() {\n            on.held = true;\n        }\n        self.show.apply(",
        "        self.announce_slide(at.presentation, at.slide);\n        self.show.apply(",
        "        self.announce_slide(at.presentation, at.slide);\n        self.show.apply(")
edit(A, "    /// While Announce is on, a slide that has just gone on screen",
'''    /// Puts a slide on the Announcements layer for Announce: over the picture or video playing
    /// there, if one is, else held on its own.
    fn announce_slide(&mut self, song: usize, slide: usize) {
        if let Some(running) = self.running.as_mut() {
            running.home_state.announce_overlay = Some((song, slide));
        }
        if self.announcing.as_ref().is_some_and(|on| on.song().is_none()) {
            self.refresh_overlay();
        } else {
            self.announcing = None;
            self.show_announcement_slide(song, slide);
            if let Some(on) = self.announcing.as_mut() {
                on.held = true;
            }
        }
    }

    /// The picture or video on the layer, drawn again with Announce's slide over it.
    fn refresh_overlay(&mut self) {
        let Some(on) = self.announcing.as_ref() else { return };
        let (what, video, on_slide_screens) = (on.what, on.shown.video.clone(), on.on_slide_screens);
        let Some(item) = on.item.and_then(|id| self.show.media().iter().find(|have| have.id == id)).cloned() else {
            return;
        };
        let base = Arc::new(media_slide(&shown_name(&item.path), &item.name, item.fit));
        let (slide, theme) = self.with_overlay(base);
        let shown = Announcement { slide, theme, video, on_slide_screens };
        let title = self.media_announcement_title(what, &item.name);
        self.send_announcement(what, &shown, title);
        if let Some(on) = self.announcing.as_mut() {
            on.shown = shown;
        }
    }

    /// A media slide for the layer with Announce's slide drawn over it (its words over the
    /// picture or video), and the theme to draw it with; the media slide alone, on black, when
    /// Announce holds no slide.
    fn with_overlay(&self, media: Arc<Slide>) -> (Arc<Slide>, Arc<Theme>) {
        let held = self.running.as_ref().filter(|running| running.home_state.announce_mode);
        let Some((song, at)) = held.and_then(|running| running.home_state.announce_overlay) else {
            return (media, media_theme());
        };
        let Some((_, over)) = self.show.presentations().get(song).and_then(|presentation| presentation.slide(at)) else {
            return (media, media_theme());
        };
        let mut slide = over.clone();
        slide.objects.splice(0..0, media.objects.iter().cloned());
        (Arc::new(slide), self.theme_of(song).clone())
    }

    /// While Announce is on, a slide that has just gone on screen''',
"fn with_overlay")
edit(A, "        let on_slide_screens = self.still_on_slide_screens(what);\n        let shown = Announcement {\n            slide,\n            theme: media_theme(),",
        "        let on_slide_screens = self.still_on_slide_screens(what);\n        let (slide, theme) = self.with_overlay(slide);\n        let shown = Announcement {\n            slide,\n            theme,",
        "let (slide, theme) = self.with_overlay(slide);")

# main.rs: Clear forgets the held slide; Clear All switches Announce off
edit(M, "            // Clear All, and Clear Announcements, take the Announcements layer off.\n",
        "            // Clear All, and Clear Announcements, also forget the slide Announce held; Clear All\n"
        "            // switches Announce off.\n"
        "            if matches!(command, Command::ClearAll | Command::Clear(sp_engine::Layer::Announcements)) {\n"
        "                running.home_state.announce_overlay = None;\n"
        "                if matches!(command, Command::ClearAll) {\n"
        "                    running.home_state.announce_mode = false;\n"
        "                }\n"
        "            }\n"
        "            // Clear All, and Clear Announcements, take the Announcements layer off.\n",
        "running.home_state.announce_overlay = None;")

if failed:
    print("\nCOULD NOT APPLY:"); [print("  " + f) for f in failed]; sys.exit(1)
print("\nDone.")
