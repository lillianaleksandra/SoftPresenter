# This fork: what it adds, and how to build and share it

This is a fork of [SoftPresenter](https://github.com/esraell/SoftPresenter) (GPL-3.0-or-later).
It adds a way to choose which words go where, for a stream (NDI), a stage screen and Bible
slides with two Bibles. The steps for using each change are in [CHANGELOG.md](CHANGELOG.md),
under Unreleased. This page is for building the program and sharing the fork.

## What it adds

- **Stage items:** a Current Slide or Next Slide object can show All, Main or Translation
  (Edit › Stage, the Text tab).
- **Linked Text:** Main and Translation, in the Shows row of the Text tab.
- **Screens:** Settings › Screens › Look has Song translation, Bible 1 and Bible 2 ticks, so a
  lower third on NDI can leave out the translation of songs and still show two Bibles.
- **Media bin:** a grip on the Media strip's top edge pulls it up to show more rows, and the
  rows scroll when they don't all fit.
- **Media playlists:** Seconds per picture, in the playlist's menu beside MEDIA.

## Set up a stream (NDI) screen with two Bibles and no song translation

1. Edit › Themes: make a theme for the stream (a lower third), with a Main box and a
   Translation box for songs.
2. In the same theme, add a template with the boxes the stream shows for a Bible slide, such as
   the first Bible's verse and reference (and the second Bible's, for two Bibles). Give each
   box its job with Holds in the Text tab: Main and Reference for the first Bible, Translation
   and Translation reference for the second. Right-click the template and make it the Bible
   template.
3. Settings › Screens: open the NDI screen's card. Under Theme, pick the stream's theme. Set
   Background to See-through.
4. Under Look, untick **Song translation**. Tick **Bible 1** and **Bible 2** (or only Bible 1
   for one Bible).
5. Do the same in your main theme if you want the Bible page to offer all four boxes
   ("Verse in", "Reference in"): a theme with no Bible template makes the Bible page use a
   song template, which has only one translation and one reference.

## Build the Windows program

Install Git (git-scm.com) and Rust (rustup.rs, with the Visual Studio C++ Build Tools it asks
for), then restart the computer. In PowerShell:

    git clone https://github.com/YOURUSERNAME/SoftPresenter
    cd SoftPresenter
    git checkout my-changes
    cargo build --release --bin softpresenter

The first build takes a while. The program is `target\release\softpresenter.exe`. To run it
straight away, use `cargo run --release --bin softpresenter`.

To check the code first (also slow the first time): `cargo test -p sp-model -p sp-app`.

## A copy to carry to another PC

The official Windows download is a zip: `SoftPresenter.exe` with FFmpeg, the sample backgrounds
and the licences beside it. There is no installer.

1. Download the latest Windows zip from the original project's releases page and unzip it.
2. Replace its `SoftPresenter.exe` with your built `softpresenter.exe`, renamed to
   `SoftPresenter.exe`.
3. Right-click the folder, Send to › Compressed folder.
4. On the other PC, unzip it, keep the folder together, and run `SoftPresenter.exe`. Windows
   warns the first time, as it does for the official build ("More info", then "Run anyway").

Try it on the other PC before a service. A newer official zip may carry files this build does
not expect.

## Share the fork on GitHub

1. On github.com/esraell/SoftPresenter, click Fork, then Create fork.
2. In PowerShell, in your SoftPresenter folder (use your own name, email and username):

       git config --global user.name "Your Name"
       git config --global user.email "you@example.com"
       git remote rename origin upstream
       git remote add origin https://github.com/YOURUSERNAME/SoftPresenter.git
       git checkout -b my-changes
       git add CHANGELOG.md FORK.md crates
       git commit -m "Choose which words go to NDI, stage and Bible slides"
       git push -u origin my-changes

   A browser window may open to sign in to GitHub.
3. To share the program, don't put the EXE in the code. On your fork's page, go to Releases ›
   Draft a new release, type a tag such as `v0.9.0-mine.1`, attach your zip, and publish.
4. If GitHub offers to turn on Actions for your fork, leave them off. The project's release
   builds are heavy and need things set up that a fork does not have.

The GPL asks that people who get the program can also get its source. Your fork on GitHub is
that source.

## Updates

SoftPresenter's Check for Updates button looks at the original project's releases, not your
fork's. It may say a newer official version exists, and installing that would replace this
fork's changes. To update another PC, build again and copy the new EXE over the old one.

To bring in the original project's newer changes later:

    git fetch upstream
    git merge upstream/master

Changes to the same lines (the Look settings, the inspector, the changelog) may need fixing by
hand first.
