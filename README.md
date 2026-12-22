# Homewave for Home Assistant

Adds [Homewave](https://github.com/patrickdsp/Homewave) to Home Assistant as a media player.

## What you get
- **Media player:** song, artist, album and cover, play/pause, next/previous, seek, volume, shuffle, repeat,
  radio on/off, and your stations as the source list: Plex music, podcasts, internet radio and folder stations.
  Stations with the same name show their group behind it.
- **Speaker:** pick the speaker or AirPlay 2 group it plays on.
- **Night mode:** a switch.
- **Buttons:** Favourite, Similar albums and Similar songs. Similar songs needs Homewave 2.0.1 or newer. They work
  while a song from Plex plays.

- **Says why:** when something can't be done, such as a speaker that is off, Home Assistant shows Homewave's reason. Needs
  Homewave 2.5 or newer; everything else also works with older versions.

Use them in dashboards and automations, for example to start a station on a speaker in the morning.

## Install
With [HACS](https://hacs.xyz): **HACS > ⋮ > Custom repositories**, add `https://github.com/patrickdsp/homewave-ha`
as an Integration, install **Homewave**, and restart Home Assistant.

Without HACS: copy `custom_components/homewave` into your Home Assistant `config/custom_components` folder and
restart Home Assistant.

## Set up
Home Assistant finds Homewave on the network by itself and shows it under **Settings > Devices & services**.
Press **Add**.

If it doesn't show, add it by hand: **Add integration > Homewave**, then enter the address shown in Homewave's
web player under **Settings > Connections > Home Assistant** (your server's address, port `7682` by default).

Finding it by itself needs **Home Assistant** turned on in Homewave's **Settings > Connections** (it is by default) and Homewave 1.3.13
or newer. Exact volume needs 1.3.13 too; older versions change volume in steps of 5%.

## PIN lock
With a PIN set in Homewave, Home Assistant needs it too for what you locked there. At first that is picking a speaker
and the Favourite button; everything else works without it.

Open **Settings > Devices & services > Homewave**, press the gear and enter the PIN. A wrong PIN is refused, and the
PIN is sent encrypted. When you change the PIN in Homewave, enter the new one here as well.
