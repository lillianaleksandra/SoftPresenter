# This fork: what it adds, and how to build and share it

This is a fork of [SoftPresenter](https://github.com/esraell/SoftPresenter) (GPL-3.0-or-later),
kept on top of his newest version, with the changes below. The steps for using each are in
[CHANGELOG.md](CHANGELOG.md), under Unreleased. This page is for building the program and
sharing the fork.

## What it adds

- **What words a screen shows:** Settings › Screens › Look has Song translation, Bible 1 and
  Bible 2 ticks, so a lower third on NDI can leave out the translation of songs and still show two
  Bibles, whatever its theme has boxes for.
- **Repeat a countdown on chosen days:** Counts › Down to a time, on chosen days, with Days. It counts
  to the next of them, even a day or more away; the time can be typed as 9:55am.
- **Clear a timer after zero:** a countdown can clear itself some seconds after it gets to
  zero, taking its message off the screens.
- **Seconds per picture:** in a media playlist's menu, beside MEDIA. How long each picture stays
  up on the media layer or the Announcements layer.
- **Stage items:** a Current Slide or Next Slide object can show All, Main or Translation
  (Edit › Stage).
- **Shows: Main and Translation:** on the Text tab, a text box can show only the slide's main
  words or only its translation.
- **Songs found by number:** a number typed in the find box lists that song first, then the
  songs whose numbers begin with it, in number order.

The media bin in rows you can pull up is now done by the original (his dev.31), so this fork no
longer carries its own.

## A stream (NDI) screen with two Bibles and no song translation

1. Settings › Screens: open the NDI screen's card. Under Theme, pick the stream's theme. Set
   Background to See-through.
2. Under Look, untick **Song translation**. Tick **Bible 1** and **Bible 2** (or only Bible 1
   for one Bible).

The original's dev.32 way also works: give the stream a theme whose song templates keep only the
Main box and whose Bible template has a box for each Bible (with its reference).

## Build the Windows program

Install Git (git-scm.com) and Rust (rustup.rs, with the Visual Studio C++ Build Tools it asks
for), then restart the computer. In PowerShell:

    git clone https://github.com/YOURUSERNAME/SoftPresenter
    cd SoftPresenter
    git checkout dev32-mine
    cargo build --release --bin softpresenter

The first build takes a while. The program is `target\release\softpresenter.exe`. It runs on
its own; the first time a video plays it fetches FFmpeg by itself. The build needs the
`assets` and `third_party` folders that come with the repository, so copy the whole folder, or
clone again, rather than copying only some of it.

## Share the fork on GitHub

1. On github.com/esraell/SoftPresenter, click Fork, then Create fork.
2. In PowerShell, in your SoftPresenter folder (use your own name, email and username):

       git config --global user.name "Your Name"
       git config --global user.email "you@example.com"
       git remote add fork https://github.com/YOURUSERNAME/SoftPresenter.git
       git push -u fork dev32-mine

   A browser window may open to sign in to GitHub.
3. To share the program, don't put the EXE in the code. On your fork's page, go to Releases ›
   Draft a new release, type a tag such as `v0.9.0-dev.32-mine.1`, attach the EXE, and publish.
4. If GitHub offers to turn on Actions for your fork, leave them off.

## Updates

SoftPresenter's Check for Updates button looks at the original project's releases, not this
fork's, and installing an original build would replace these changes. To update another PC,
build again and copy the new EXE over the old one. To bring in the original's newer changes:

    git remote add upstream https://github.com/esraell/SoftPresenter.git
    git fetch upstream
    git merge upstream/master

Changes to the same lines may need fixing by hand first.

The GPL asks that people who get the program can also get its source. This fork on GitHub is
that source.

diff --git a/CHANGELOG.md b/CHANGELOG.md
index 5e610af..2949434 100644
--- a/CHANGELOG.md
+++ b/CHANGELOG.md
@@ -8,4 +8,5 @@