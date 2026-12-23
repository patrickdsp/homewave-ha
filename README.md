# Homewave for Home Assistant

Adds [Homewave](https://github.com/patrickdsp/Homewave) to Home Assistant as a media player.

## What you get
- **Media player:** song, artist, album and cover, play/pause, next/previous, seek, volume, shuffle, repeat, radio on/off, and your
  stations as the source list. Stations with the same name show their group behind it.
- **Speaker:** the speaker or AirPlay 2 group it plays on.
- **Night mode:** a switch.
- **Buttons:** Favourite, Similar albums and Similar songs, while a song from Plex plays.

When something can't be done, such as a speaker that is off, it says why. Use it in dashboards and automations, for example to start
a station in the morning.

## Install
With [HACS](https://hacs.xyz): **HACS > ⋮ > Custom repositories**, add `https://github.com/patrickdsp/homewave-ha`
as an Integration, install **Homewave**, and restart Home Assistant.

Without HACS: copy `custom_components/homewave` into your Home Assistant `config/custom_components` folder and
restart Home Assistant.

## Set up
Home Assistant finds Homewave by itself, under **Settings > Devices & services**. Press **Add**.

If it doesn't show, see that **Home Assistant** is on in Homewave's **Settings > Connections**. Or choose
**Add integration > Homewave** and enter the address shown there (port `7682` by default).

Made for Homewave 2.5 and newer. Older versions work too, but give no reasons, have no Similar songs (before 2.0.1), and are not
found by themselves (before 1.3.13).

## Password
With a password set in Homewave, Home Assistant asks for it when you add Homewave, and by itself when you change it. It is sent
encrypted. Needs version 1.5.0 or newer of this integration.

## PIN lock
With a PIN set in Homewave, Home Assistant needs it for what you locked there. At first that is picking a speaker and the Favourite
button.

Open **Settings > Devices & services > Homewave**, press the gear and enter the PIN, also after you change it. It is sent encrypted.
