# This fork: what it adds, and how to build and share it

This is a fork of [SoftPresenter](https://github.com/esraell/SoftPresenter) (GPL-3.0-or-later),
kept on top of his newest version, with the changes below. The steps for using each are in
[CHANGELOG.md](CHANGELOG.md), under Unreleased. This page is for building the program and
sharing the fork.

## What it adds

- **Seconds per picture:** in a media playlist's menu, beside MEDIA. How long each picture stays
  up on the media layer or the Announcements layer.
- **Stage items:** a Current Slide or Next Slide object can show All, Main or Translation
  (Edit › Stage).
- **Shows: Main and Translation:** on the Text tab, a text box can show only the slide's main
  words or only its translation.

Two things this fork once added are now done by the original, so they are not here any more:
the media bin in rows you can pull up (his dev.31), and each screen showing only the boxes its
theme has (his dev.32, which is how a lower third for NDI leaves out a translation).

## A stream (NDI) screen with two Bibles and no song translation

This uses his dev.32 way of doing it:

1. Edit › Themes: make a theme for the stream. In its song templates, keep only the Main box.
2. In its Bible template, keep a box for each Bible the stream shows, each with its reference
   (give each box its job with Holds in the Text tab).
3. Settings › Screens: open the NDI screen's card. Under Theme, pick the stream's theme. Set
   Background to See-through.

Songs then go out in the main language only, and Bible slides with both.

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
