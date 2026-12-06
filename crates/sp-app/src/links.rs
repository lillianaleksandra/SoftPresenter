//! Filling in linked text: each text box linked to something (the time, a timer, the song's
//! title…) shows its value now in place of its words, on the screens and in the preview.

use std::borrow::Cow;
use std::time::Instant;

use sp_model::{Slide, TextLink};

use crate::timers::Timer;

/// What linked text can show, as it is now.
#[derive(Clone, Copy, Debug, Default)]
pub struct Values<'a> {
    pub timers: &'a [Timer],
    pub title: Option<&'a str>,
    pub group: Option<&'a str>,
    pub next: Option<&'a Slide>,
    pub stage_message: Option<&'a str>,
    pub copyright: Option<&'a str>,
}

/// The words of a slide's main language or of its translation, each box's on its own lines.
/// Linked boxes are left out, with one exception: a box linked to Main or Translation that has
/// words of its own is those words (the slide's own main box, linked to Main, still shows its
/// lyrics), while one that only says "[Main]" takes them from the others and never reads itself.
fn words_of(slide: &Slide, which: sp_model::StageWords) -> String {
    slide
        .objects
        .iter()
        .filter(|object| match object.link {
            None => true,
            Some(link @ (TextLink::Main | TextLink::Translation)) => {
                object.as_text().is_some_and(|text| text.trim() != placeholder(link, None))
            }
            Some(_) => false,
        })
        .filter(|object| which.includes(object.role.as_ref()))
        .filter_map(|object| object.as_text())
        .filter(|text| !text.trim().is_empty())
        .collect::<Vec<_>>()
        .join("\n")
}

/// What a link shows now, on a slide.
pub fn value(link: TextLink, slide: &Slide, values: &Values) -> String {
    let owned = |text: Option<&str>| text.unwrap_or("").to_owned();
    match link {
        TextLink::Main => words_of(slide, sp_model::StageWords::Main),
        TextLink::Translation => words_of(slide, sp_model::StageWords::Translation),
        TextLink::Clock => chrono::Local::now().format("%-I:%M").to_string(),
        TextLink::Date => chrono::Local::now().format("%A, %-d %B %Y").to_string(),
        TextLink::Timer { id } => values
            .timers
            .iter()
            .find(|timer| timer.id == id)
            .map_or_else(String::new, |timer| timer.text(Instant::now(), crate::timers::seconds_into_week())),
        TextLink::SongTitle => owned(values.title),
        TextLink::Group => owned(values.group),
        TextLink::SlideLabel => owned(slide.label.as_deref()),
        TextLink::NextSlide => values.next.map_or_else(String::new, |next| {
            next.texts()
                .into_iter()
                .map(|(_, text)| text)
                .filter(|text| !text.trim().is_empty())
                .collect::<Vec<_>>()
                .join("\n")
        }),
        TextLink::Notes => owned(slide.notes.as_deref()),
        TextLink::StageMessage => owned(values.stage_message),
        TextLink::Copyright => owned(values.copyright),
    }
}

/// The slide with each linked text box showing its value now. A slide with no links is
/// handed back as it is.
pub fn fill<'s>(slide: &'s Slide, values: &Values) -> Cow<'s, Slide> {
    if !slide.objects.iter().any(|object| object.link.is_some()) {
        return Cow::Borrowed(slide);
    }
    let mut filled = slide.clone();
    for object in &mut filled.objects {
        if let Some(link) = object.link {
            object.set_text(&value(link, slide, values));
        }
    }
    Cow::Owned(filled)
}

/// True when a slide has linked text that changes as time passes.
pub fn ticks(slide: &Slide) -> bool {
    slide.objects.iter().any(|object| object.link.is_some_and(TextLink::ticks))
}

/// The words a linked box is given in the editor, so its picture says what it shows.
pub fn placeholder(link: TextLink, timer_name: Option<&str>) -> String {
    match (link, timer_name) {
        (TextLink::Timer { .. }, Some(name)) => format!("[Timer: {name}]"),
        (link, _) => format!("[{}]", link.name()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use sp_model::{Object, Role};

    #[test]
    fn linked_main_and_translation_show_only_those_words_and_never_themselves() {
        let song = sp_model::parse_song_text("S", "One\n--\nОдин\n");
        let mut slide = song.slide(0).unwrap().1.clone();
        let mut main = Object::text(Role("copy-a".to_owned()), "[Main]");
        main.link = Some(TextLink::Main);
        let mut translation = Object::text(Role("copy-b".to_owned()), "[Translation]");
        translation.link = Some(TextLink::Translation);
        slide.objects.push(main);
        slide.objects.push(translation);
        let filled = fill(&slide, &Values::default());
        let words: Vec<&str> = filled.objects.iter().filter_map(|object| object.as_text()).collect();
        assert_eq!(words, ["One", "Один", "One", "Один"]);

        // A slide's own main and translation boxes, linked to Main and Translation, keep
        // their lyrics: the screen must not go blank.
        let mut own = song.slide(0).unwrap().1.clone();
        for object in &mut own.objects {
            object.link = match object.role.as_ref() {
                Some(role) if *role == Role::translation() => Some(TextLink::Translation),
                _ => Some(TextLink::Main),
            };
        }
        let filled = fill(&own, &Values::default());
        let words: Vec<&str> = filled.objects.iter().filter_map(|object| object.as_text()).collect();
        assert_eq!(words, ["One", "Один"]);
    }

    #[test]
    fn linked_boxes_show_their_values_and_others_keep_their_words() {
        let mut timer = Timer::new("Sermon".to_owned());
        timer.start(Instant::now());
        let mut clock = Object::text(Role::primary(), "[Clock]");
        clock.link = Some(TextLink::Clock);
        let mut countdown = Object::text(Role::translation(), "[Timer]");
        countdown.link = Some(TextLink::Timer { id: timer.id });
        let mut title = Object::text(Role("title".to_owned()), "[Song Title]");
        title.link = Some(TextLink::SongTitle);
        let plain = Object::text(Role("words".to_owned()), "Welcome");
        let slide = Slide::new(vec![clock, countdown, title, plain]);
        let timers = [timer];
        let values = Values { timers: &timers, title: Some("Amazing Grace"), ..Values::default() };
        let filled = fill(&slide, &values);
        let words: Vec<&str> = filled.objects.iter().filter_map(|o| o.as_text()).collect();
        assert!(words[0].contains(':') && !words[0].contains('['), "{}", words[0]);
        assert!(words[1].starts_with("00:"), "{}", words[1]);
        assert_eq!(&words[2..], ["Amazing Grace", "Welcome"]);
        assert!(ticks(&slide));
        // A slide with no links is not copied.
        let unlinked = Slide::new(vec![Object::text(Role::primary(), "Hi")]);
        assert!(matches!(fill(&unlinked, &values), Cow::Borrowed(_)));
        assert!(!ticks(&unlinked));
        assert_eq!(placeholder(TextLink::Timer { id: sp_model::Uuid::nil() }, Some("Sermon")), "[Timer: Sermon]");
    }
}
