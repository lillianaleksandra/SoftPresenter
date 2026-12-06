//! Timers: counting down from a length of time, counting down to a time of day, or counting
//! up. Their settings are kept in `timers.json`; whether each is running is not kept.

use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};
use sp_model::Uuid;

use crate::i18n::{t, tf};

/// What a timer counts.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum Kind {
    /// Down from this many seconds.
    Countdown { seconds: u32 },
    /// Down to this time of day, on a 24-hour clock.
    CountdownTo { hour: u8, minute: u8, second: u8 },
    /// Up from `start` seconds, stopping at `end` if there is one.
    Elapsed { start: u32, end: Option<u32> },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Timer {
    pub id: Uuid,
    pub name: String,
    pub kind: Kind,
    /// Keep counting past the end (shown with a minus sign), rather than stopping there.
    #[serde(default)]
    pub allow_overrun: bool,
    /// For a countdown that stops at zero: how many seconds after it gets there it clears, being
    /// put back to its start and taken off the screens (the message that shows it comes down).
    /// `None` leaves it at zero until it is cleared. A timer that runs over never clears itself.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub clear_after: Option<u32>,
    /// For a countdown to a time of day: the days of the week it repeats on, a bit for each with
    /// Monday the lowest. None chosen is the one time today, as it always was. With some chosen it
    /// counts to the next of those times, however many hours away, and then to the one after.
    #[serde(default, skip_serializing_if = "is_no_days")]
    pub days: u8,
    /// Running or not, and the time counted so far. Not kept between runs.
    #[serde(skip)]
    pub run: Run,
}

/// Whether a timer is running, and how much it has counted.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Run {
    /// When it was last started, while it is running.
    pub started: Option<Instant>,
    /// What it had counted before it was last started.
    pub banked: Duration,
}

impl Timer {
    /// A new timer, as the + adds one: a five-minute countdown named "Timer".
    pub fn new(name: String) -> Timer {
        Timer {
            id: Uuid::new_v4(),
            name,
            kind: Kind::Countdown { seconds: 5 * 60 },
            allow_overrun: false,
            clear_after: None,
            days: 0,
            run: Run::default(),
        }
    }

    pub fn running(&self) -> bool {
        self.run.started.is_some()
    }

    /// The time counted at `now`.
    fn counted(&self, now: Instant) -> Duration {
        self.run.banked + self.run.started.map_or(Duration::ZERO, |started| now.saturating_duration_since(started))
    }

    pub fn start(&mut self, now: Instant) {
        if self.run.started.is_none() {
            self.run.started = Some(now);
        }
    }

    pub fn stop(&mut self, now: Instant) {
        self.run.banked = self.counted(now);
        self.run.started = None;
    }

    /// Back to the start, stopped.
    pub fn reset(&mut self) {
        self.run = Run::default();
    }

    /// How many whole seconds a running countdown that stops at zero has been at zero: `None`
    /// before it gets there, while it is not running, for one that runs over and for a count up.
    /// One that repeats on chosen days is at zero for as long as it was told to clear after, and
    /// that needs no start: it is always counting to the next time.
    pub fn seconds_at_zero(&self, now: Instant, seconds_into_week: u32) -> Option<u64> {
        if let Some((_, since)) = self.repeat_distances(seconds_into_week) {
            return (since <= self.hold()).then(|| u64::try_from(since).unwrap_or(0));
        }
        if !self.running() || self.allow_overrun {
            return None;
        }
        match self.kind {
            Kind::Countdown { seconds } => self.counted(now).as_secs().checked_sub(u64::from(seconds)),
            Kind::CountdownTo { hour, minute, second } => {
                let target = u32::from(hour) * 3600 + u32::from(minute) * 60 + u32::from(second);
                (seconds_into_week % DAY_SECONDS).checked_sub(target).map(u64::from)
            }
            Kind::Elapsed { .. } => None,
        }
    }

    /// How long a repeating countdown stays at zero once it gets there: as long as it clears
    /// after, or just that second.
    fn hold(&self) -> i64 {
        i64::from(self.clear_after.unwrap_or(0))
    }

    /// For a countdown to a time of day that repeats: the seconds to its next time and the
    /// seconds since its last. `None` for any other timer.
    fn repeat_distances(&self, seconds_into_week: u32) -> Option<(i64, i64)> {
        let Kind::CountdownTo { hour, minute, second } = self.kind else {
            return None;
        };
        let target = i64::from(hour) * 3600 + i64::from(minute) * 60 + i64::from(second);
        distances(self.days, target, i64::from(seconds_into_week))
    }

    /// True when it was told to clear after it gets to zero and has been at zero that long.
    pub fn due_to_clear(&self, now: Instant, seconds_into_week: u32) -> bool {
        self.clear_after
            .is_some_and(|after| self.seconds_at_zero(now, seconds_into_week).is_some_and(|at| at >= u64::from(after)))
    }

    /// The timer's value in seconds at `now`: what is left for a countdown (below zero once it
    /// has run over, if it may), or what has passed for a count up. `seconds_into_week` is the
    /// wall clock, for counting down to a time of day.
    pub fn value(&self, now: Instant, seconds_into_week: u32) -> i64 {
        let counted = i64::try_from(self.counted(now).as_secs()).unwrap_or(i64::MAX);
        let value = match self.kind {
            Kind::Countdown { seconds } => i64::from(seconds) - counted,
            Kind::CountdownTo { hour, minute, second } => {
                if let Some((to, since)) = self.repeat_distances(seconds_into_week) {
                    // At zero for its hold, then on to the next time, which may be days away.
                    if since <= self.hold() { 0 } else { to }
                } else {
                    let target = i64::from(hour) * 3600 + i64::from(minute) * 60 + i64::from(second);
                    target - i64::from(seconds_into_week % DAY_SECONDS)
                }
            }
            Kind::Elapsed { start, end } => {
                let value = i64::from(start) + counted;
                return match end {
                    Some(end) if !self.allow_overrun => value.min(i64::from(end)),
                    _ => value,
                };
            }
        };
        if self.allow_overrun { value } else { value.max(0) }
    }

    /// The value as the timer shows it: `00:05:00`, or `-00:00:12` once run over.
    pub fn text(&self, now: Instant, seconds_into_week: u32) -> String {
        clock_text(self.value(now, seconds_into_week))
    }

    /// What the timer counts, in words, as the tooltip on its card says it: "Counts down from
    /// 30:00", "Counts down to 11:00 AM", "Counts up".
    pub fn describe(&self) -> String {
        // A length under an hour is said in minutes and seconds.
        let short = |seconds: u32| {
            let text = clock_text(i64::from(seconds));
            text.strip_prefix("00:").map_or(text.clone(), str::to_owned)
        };
        match self.kind {
            Kind::Countdown { seconds } => {
                tf("tools.timer.down_from", "Counts down from {time}", &[("time", &short(seconds))])
            }
            Kind::CountdownTo { hour, minute, .. } => {
                let (am, pm) = (t("tools.timer.am", "AM"), t("tools.timer.pm", "PM"));
                let (twelve, half) = match hour {
                    0 => (12, am),
                    1..=11 => (hour, am),
                    12 => (12, pm),
                    _ => (hour - 12, pm),
                };
                let time = format!("{twelve}:{minute:02} {half}");
                // One o'clock has a word of its own in some languages ("la 1:00", "las 11:00").
                let said = if twelve == 1 {
                    tf("tools.timer.down_to.one", "Counts down to {time}", &[("time", &time)])
                } else {
                    tf("tools.timer.down_to", "Counts down to {time}", &[("time", &time)])
                };
                if self.days == 0 {
                    said
                } else {
                    format!("{said}{}", tf("tools.timer.on_days", " ({days})", &[("days", &day_names(self.days))]))
                }
            }
            Kind::Elapsed { start: 0, end: None } => t("tools.timer.up", "Counts up").to_owned(),
            Kind::Elapsed { start, end: None } => {
                tf("tools.timer.up_from", "Counts up from {start}", &[("start", &short(start))])
            }
            Kind::Elapsed { start, end: Some(end) } => tf(
                "tools.timer.up_from_to",
                "Counts up from {start}, stopping at {end}",
                &[("start", &short(start)), ("end", &short(end))],
            ),
        }
    }
}

/// Seconds as `HH:MM:SS`, with a minus sign before a negative value.
pub fn clock_text(seconds: i64) -> String {
    let sign = if seconds < 0 { "-" } else { "" };
    let s = seconds.unsigned_abs();
    format!("{sign}{:02}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60)
}

/// Reads `HH:MM:SS`, `MM:SS` or a number of seconds.
pub fn parse_clock(text: &str) -> Option<u32> {
    let parts: Vec<u32> = text.trim().split(':').map(|part| part.trim().parse().ok()).collect::<Option<_>>()?;
    match parts.as_slice() {
        [s] => Some(*s),
        [m, s] if *s < 60 => Some(m * 60 + s),
        [h, m, s] if *m < 60 && *s < 60 => Some(h * 3600 + m * 60 + s),
        _ => None,
    }
}

/// The seconds since Monday began on the computer's clock, for counting to a time of day.
pub fn seconds_into_week() -> u32 {
    use chrono::{Datelike, Timelike};
    let now = chrono::Local::now();
    now.weekday().num_days_from_monday() * DAY_SECONDS + now.num_seconds_from_midnight()
}

const DAY_SECONDS: u32 = 86_400;
const WEEK: i64 = 7 * 86_400;

fn is_no_days(days: &u8) -> bool {
    *days == 0
}

/// The days, Monday first, as the short names the cards and the tooltip give them.
pub fn day_names(days: u8) -> String {
    let names = [
        t("tools.timer.day.mon", "Mon"),
        t("tools.timer.day.tue", "Tue"),
        t("tools.timer.day.wed", "Wed"),
        t("tools.timer.day.thu", "Thu"),
        t("tools.timer.day.fri", "Fri"),
        t("tools.timer.day.sat", "Sat"),
        t("tools.timer.day.sun", "Sun"),
    ];
    names
        .iter()
        .enumerate()
        .filter(|&(bit, _)| days >> bit & 1 == 1)
        .map(|(_, name)| *name)
        .collect::<Vec<_>>()
        .join(", ")
}

/// How far on from `now` (seconds into the week, Monday's start being 0) is the next time the
/// clock reads `target` seconds into a day on one of `days`, and how far back was the last. Both
/// are zero at that second. `None` when no day is chosen.
fn distances(days: u8, target: i64, now: i64) -> Option<(i64, i64)> {
    let now = now.rem_euclid(WEEK);
    (0..7_u32)
        .filter(|&day| days >> day & 1 == 1)
        .map(|day| {
            let at = i64::from(day) * 86_400 + target;
            ((at - now).rem_euclid(WEEK), (now - at).rem_euclid(WEEK))
        })
        .fold(None, |best, (to, since)| match best {
            None => Some((to, since)),
            Some((nearest, latest)) => Some((nearest.min(to), latest.min(since))),
        })
}

/// Reads a time of day as typed: `22:30`, `9:55am`, `10:30pm`, `9am`.
pub fn parse_time_of_day(text: &str) -> Option<u32> {
    crate::make_cli::parse_time_of_day(text)
        .ok()
        .map(|(hour, minute, second)| u32::from(hour) * 3600 + u32::from(minute) * 60 + u32::from(second))
}

fn file() -> Option<std::path::PathBuf> {
    crate::bible_store::data_dir().map(|dir| dir.join("timers.json"))
}

/// The timers as last saved; and a file there that couldn't be read, kept aside (`whole_file`).
pub fn load() -> (Vec<Timer>, Option<crate::whole_file::Unread>) {
    file().map_or((Vec::new(), None), |path| load_from(&path))
}

fn load_from(path: &std::path::Path) -> (Vec<Timer>, Option<crate::whole_file::Unread>) {
    crate::whole_file::read_or_default(path, crate::whole_file::What::Timers, |text| {
        serde_json::from_str(text).map_err(|e| e.to_string())
    })
}

/// The timers' file and what goes in it, for the library's writer to write (`writer`), paced (`writer::Paced`). The
/// error is a plain sentence.
pub fn to_save(timers: &[Timer]) -> Result<crate::writer::Save, String> {
    let path = file()
        .ok_or_else(|| t("media.no_place", "Could not find where to keep settings on this computer.").to_owned())?;
    Ok(to_save_at(path, timers))
}

fn to_save_at(path: std::path::PathBuf, timers: &[Timer]) -> crate::writer::Save {
    crate::whole_file::settings_save(
        path,
        crate::whole_file::What::Timers,
        serde_json::to_string_pretty(timers).unwrap_or_default().into_bytes(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_timers_file_that_cant_be_read_is_kept_aside_and_never_saved_over() {
        let good = serde_json::to_string_pretty(&vec![Timer::new("Sermon".to_owned())]).unwrap();
        crate::whole_file::tests::check_loader(
            "timers.json",
            crate::whole_file::What::Timers,
            good.as_bytes(),
            |path| load_from(path).1,
            |path| crate::whole_file::tests::written(to_save_at(path.to_owned(), &[])),
        );
    }

    #[test]
    fn a_countdown_runs_pauses_resets_and_stops_at_zero_unless_it_may_run_over() {
        let t0 = Instant::now();
        let mut timer = Timer::new("Sermon".to_owned());
        assert_eq!(timer.text(t0, 0), "00:05:00");
        timer.start(t0);
        assert_eq!(timer.text(t0 + Duration::from_secs(61), 0), "00:03:59");
        timer.stop(t0 + Duration::from_secs(61));
        // Paused, it holds its value.
        assert_eq!(timer.text(t0 + Duration::from_secs(500), 0), "00:03:59");
        timer.start(t0 + Duration::from_secs(500));
        assert_eq!(timer.text(t0 + Duration::from_secs(1000), 0), "00:00:00");
        timer.allow_overrun = true;
        assert_eq!(timer.text(t0 + Duration::from_secs(500 + 239 + 12), 0), "-00:00:12");
        timer.reset();
        assert!(!timer.running());
        assert_eq!(timer.text(t0, 0), "00:05:00");
    }

    #[test]
    fn counting_down_to_a_time_of_day_and_counting_up() {
        let t0 = Instant::now();
        let mut to =
            Timer { kind: Kind::CountdownTo { hour: 11, minute: 0, second: 0 }, ..Timer::new("Start".to_owned()) };
        // At 10:58:30, an eleven o'clock countdown has a minute and a half left.
        assert_eq!(to.text(t0, 10 * 3600 + 58 * 60 + 30), "00:01:30");
        assert_eq!(to.text(t0, 11 * 3600 + 5), "00:00:00");
        to.allow_overrun = true;
        assert_eq!(to.text(t0, 11 * 3600 + 5), "-00:00:05");
        assert_eq!(to.describe(), "Counts down to 11:00 AM");
        assert_eq!(Timer::new("T".to_owned()).describe(), "Counts down from 05:00");
        assert_eq!(
            Timer { kind: Kind::Elapsed { start: 0, end: None }, ..Timer::new("U".to_owned()) }.describe(),
            "Counts up"
        );
        let mut up = Timer { kind: Kind::Elapsed { start: 0, end: Some(90) }, ..Timer::new("Up".to_owned()) };
        up.start(t0);
        assert_eq!(up.text(t0 + Duration::from_secs(75), 0), "00:01:15");
        assert_eq!(up.text(t0 + Duration::from_secs(200), 0), "00:01:30", "stops at its end");
    }

    #[test]
    fn a_countdown_clears_itself_once_it_has_been_at_zero_as_long_as_it_was_told() {
        let t0 = Instant::now();
        let mut timer = Timer { kind: Kind::Countdown { seconds: 10 }, ..Timer::new("T".to_owned()) };
        timer.start(t0);
        assert!(!timer.due_to_clear(t0 + Duration::from_secs(60), 0), "not told to clear: it stays at zero");
        timer.clear_after = Some(5);
        assert!(!timer.due_to_clear(t0 + Duration::from_secs(14), 0));
        assert!(timer.due_to_clear(t0 + Duration::from_secs(15), 0));
        timer.allow_overrun = true;
        assert!(!timer.due_to_clear(t0 + Duration::from_secs(60), 0), "one that runs over never clears itself");
        timer.allow_overrun = false;
        timer.stop(t0 + Duration::from_secs(12));
        assert!(!timer.due_to_clear(t0 + Duration::from_secs(90), 0), "a stopped timer is left alone");
        // Counting down to a time of day, and a count up, which has no zero.
        let to = Timer {
            kind: Kind::CountdownTo { hour: 11, minute: 0, second: 0 },
            clear_after: Some(30),
            ..Timer::new("To".to_owned())
        };
        let mut to = to;
        to.start(t0);
        assert!(!to.due_to_clear(t0, 10 * 3600 + 59 * 60));
        assert!(!to.due_to_clear(t0, 11 * 3600 + 29));
        assert!(to.due_to_clear(t0, 11 * 3600 + 30));
        let mut up = Timer { kind: Kind::Elapsed { start: 0, end: Some(5) }, clear_after: Some(1), ..Timer::new("U".to_owned()) };
        up.start(t0);
        assert!(!up.due_to_clear(t0 + Duration::from_secs(60), 0));
        // Kept in the file only when set; a file from before reads as none.
        let saved = serde_json::to_string(&Timer::new("Plain".to_owned())).unwrap();
        assert!(!saved.contains("clear_after"));
        let read: Timer = serde_json::from_str(&saved).unwrap();
        assert_eq!(read.clear_after, None);
        let with = serde_json::to_string(&Timer { clear_after: Some(7), ..Timer::new("Set".to_owned()) }).unwrap();
        assert_eq!(serde_json::from_str::<Timer>(&with).unwrap().clear_after, Some(7));
    }

    #[test]
    fn clock_text_reads_back() {
        assert_eq!(parse_clock("00:05:00"), Some(300));
        assert_eq!(parse_clock("5:00"), Some(300));
        assert_eq!(parse_clock("90"), Some(90));
        assert_eq!(parse_clock("1:75"), None);
        assert_eq!(parse_clock("words"), None);
        assert_eq!(clock_text(3725), "01:02:05");
        // Saved and read back, a timer keeps its settings but not whether it was running.
        let mut timer = Timer::new("T".to_owned());
        timer.start(Instant::now());
        let again: Vec<Timer> = serde_json::from_str(&serde_json::to_string(&vec![timer.clone()]).unwrap()).unwrap();
        assert_eq!((again[0].name.as_str(), again[0].kind), ("T", timer.kind));
        assert!(!again[0].running());
    }

    #[test]
    fn a_countdown_to_a_time_on_chosen_days_counts_to_the_next_one_however_far() {
        let t0 = Instant::now();
        let (mon, wed, sun) = (1 << 0, 1 << 2, 1 << 6);
        let day = 86_400;
        let mut sunday = Timer {
            kind: Kind::CountdownTo { hour: 10, minute: 0, second: 0 },
            days: sun,
            ..Timer::new("Service".to_owned())
        };
        // Saturday 09:59 is a day and a minute from Sunday at ten.
        assert_eq!(sunday.text(t0, 5 * day + 9 * 3600 + 59 * 60), "24:01:00");
        assert_eq!(sunday.text(t0, 6 * day + 9 * 3600 + 55 * 60), "00:05:00");
        assert_eq!(sunday.text(t0, 6 * day + 10 * 3600), "00:00:00");
        // A second after, it is on to the next Sunday.
        assert_eq!(sunday.text(t0, 6 * day + 10 * 3600 + 1), "167:59:59");
        // Whatever is started or stopped, it counts the same.
        sunday.start(t0);
        assert_eq!(sunday.text(t0, 5 * day + 9 * 3600 + 59 * 60), "24:01:00");
        // Several days: the nearest of them, across the end of the week.
        let two = Timer { days: mon | wed, ..sunday.clone() };
        assert_eq!(two.text(t0, day + 12 * 3600), "22:00:00");
        assert_eq!(two.text(t0, 6 * day + 12 * 3600), "22:00:00");
        // With none chosen it is the one time today, as before.
        let today = Timer { days: 0, ..sunday.clone() };
        assert_eq!(today.text(t0, 3 * day + 11 * 3600), "00:00:00");
        assert_eq!(today.text(t0, 3 * day + 9 * 3600), "01:00:00");
        assert_eq!(sunday.describe(), "Counts down to 10:00 AM (Sun)");
        assert_eq!(two.describe(), "Counts down to 10:00 AM (Mon, Wed)");
    }

    #[test]
    fn a_repeating_countdown_stays_at_zero_as_long_as_it_clears_after_then_goes_on() {
        let t0 = Instant::now();
        let day = 86_400;
        let sunday_ten = 6 * day + 10 * 3600;
        let timer = Timer {
            kind: Kind::CountdownTo { hour: 10, minute: 0, second: 0 },
            days: 1 << 6,
            clear_after: Some(5),
            ..Timer::new("Service".to_owned())
        };
        // Never started, it still counts and still clears.
        assert!(!timer.running());
        assert_eq!(timer.text(t0, sunday_ten + 5), "00:00:00");
        assert_eq!(timer.text(t0, sunday_ten + 6), "167:59:54");
        assert!(!timer.due_to_clear(t0, sunday_ten + 4));
        assert!(timer.due_to_clear(t0, sunday_ten + 5));
        assert!(!timer.due_to_clear(t0, sunday_ten + 6));
        // Kept in the file only when days are chosen.
        assert!(!serde_json::to_string(&Timer::new("Plain".to_owned())).unwrap().contains("days"));
        let saved = serde_json::to_string(&timer).unwrap();
        assert_eq!(serde_json::from_str::<Timer>(&saved).unwrap().days, 1 << 6);
    }

    #[test]
    fn a_time_of_day_reads_in_twelve_hours_or_twenty_four() {
        let nine_fifty_five = 9 * 3600 + 55 * 60;
        assert_eq!(parse_time_of_day("9:55am"), Some(nine_fifty_five));
        assert_eq!(parse_time_of_day("09:55"), Some(nine_fifty_five));
        assert_eq!(parse_time_of_day("09:55:00"), Some(nine_fifty_five));
        assert_eq!(parse_time_of_day("9:55 PM"), Some(nine_fifty_five + 12 * 3600));
        assert_eq!(parse_time_of_day("12am"), Some(0));
        assert_eq!(parse_time_of_day("24:00"), None);
        assert_eq!(parse_time_of_day("words"), None);
    }
}
