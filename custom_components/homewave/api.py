"""The Homewave web player's API: /api/state to read, POST /api/<action> for every button."""

from __future__ import annotations

import base64
import re
from typing import Any
from urllib.parse import quote

import aiohttp


class HomewaveError(Exception):
    """Homewave could not be reached or answered wrongly."""


class HomewaveSignin(HomewaveError):
    """Homewave has a password, and it was missing or wrong."""


class HomewaveLocked(HomewaveError):
    """Homewave has a PIN, and it was missing or wrong."""


class HomewaveRefused(HomewaveError):
    """Homewave answered, but could not do it; the text says why."""


class HomewaveApi:
    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, pin: str = "", password: str = "") -> None:
        self._s = session
        self._h = {"X-Homewave-PIN": pin} if pin else {}
        self.base = f"http://{host}:{port}/api/"
        # The PIN and the password go over https, which Homewave answers on the same port. Its certificate is its own, so it is not checked
        self._to = f"https://{host}:{port}/api/" if pin or password else self.base
        self._sign = {"Authorization": "Basic " + base64.b64encode(f"homewave:{password}".encode()).decode()} if password else {}
        self._h |= self._sign
        self.signs_in = bool(password)

    async def state(self) -> dict[str, Any]:
        try:
            async with self._s.get((self._to if self.signs_in else self.base) + "state", headers=self._sign, ssl=False, timeout=aiohttp.ClientTimeout(total=10)) as r:
                await self._signed_in(r)
                r.raise_for_status()
                return await r.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            raise HomewaveError(str(e)) from e

    @staticmethod
    async def _signed_in(r: aiohttp.ClientResponse) -> None:
        if r.status == 401 and r.headers.get("X-Homewave-Signin"):
            why = (await r.json(content_type=None)).get("status") or "Sign in with the password"
            raise HomewaveError(why) if why.startswith("Too many") else HomewaveSignin(why)

    async def picture(self, url: str) -> tuple[bytes | None, str | None]:
        """A cover, from a Homewave with a password."""
        try:
            async with self._s.get(self._to + url.removeprefix(self.base), headers=self._sign, ssl=False, timeout=aiohttp.ClientTimeout(total=10)) as r:
                return (await r.read(), r.content_type) if r.status == 200 else (None, None)
        except (aiohttp.ClientError, TimeoutError):
            return None, None

    async def act(self, action: str) -> str:
        """Run one action; returns Homewave's status message. A 404 means this Homewave does not know it."""
        try:
            async with self._s.post(self._to + action, headers=self._h, ssl=False, timeout=aiohttp.ClientTimeout(total=90)) as r:
                await self._signed_in(r)
                if r.status == 403 and r.headers.get("X-Homewave-Locked"):
                    raise HomewaveLocked((await r.json(content_type=None)).get("status") or "Locked with a PIN")
                if r.status == 404:
                    raise HomewaveError("not supported")
                r.raise_for_status()
                d = await r.json(content_type=None)
                msg = d.get("status") or ""
                if d.get("ok") is False:  # Homewave 2.5 and newer say so; older ones only have the text
                    raise HomewaveRefused(msg or "That did not work")
                return msg
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            raise HomewaveError(str(e)) from e

    async def check_pin(self) -> None:
        """Raises HomewaveLocked when the PIN is wrong. Homewave looks at the PIN before it looks for the action,
        so with the right PIN an action that does not exist changes nothing."""
        try:
            async with self._s.post(self._to + "pincheck", headers=self._h, ssl=False, timeout=aiohttp.ClientTimeout(total=10)) as r:
                await self._signed_in(r)
                if r.status == 403 and r.headers.get("X-Homewave-Locked"):
                    raise HomewaveLocked((await r.json(content_type=None)).get("status") or "Wrong PIN")
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            raise HomewaveError(str(e)) from e

    def art_url(self, state: dict[str, Any]) -> str | None:
        """The cover of what plays: from Plex, or from a podcast, an internet radio station or a song in a folder."""
        if state.get("rk"):
            return f"{self.base}art?k={state['rk']}"
        art = state.get("art")  # a path on Homewave itself, such as /api/folderart?f=...
        return self.base + art.removeprefix("/api/") if isinstance(art, str) and art.startswith("/api/") else None

    @staticmethod
    def speaker_action(name: str) -> str:
        return "spk/" + quote(name, safe="")


def shown(state: dict[str, Any]) -> dict[str, Any]:
    """The part of Homewave's state that Home Assistant shows. The rest changes all the time and says nothing here."""
    d = {k: state.get(k) for k in ("radio", "paused", "title", "artist", "aa", "rk", "art", "show", "pos", "dur", "shuf", "loop", "night", "spks", "scur")}
    d["live"] = {"name": state["live"].get("name")} if state.get("live") else None
    d["stations"] = [{k: s.get(k) for k in ("n", "name", "s", "cur")} for s in state.get("stations") or []]
    return d | {"album": row(state, "Album:"), "volume": volume(state)}


def row(state: dict[str, Any], label: str) -> str:
    """One Track details row, as the web page shows it ('Album:' and so on)."""
    v = (state.get("rows") or {}).get(label) or []
    return " ".join(v) if isinstance(v, list) else str(v)


def volume(state: dict[str, Any]) -> int | None:
    """The speaker volume in %, from the Speaker row ('Volume: 50%')."""
    for part in (state.get("rows") or {}).get("Speaker:") or []:
        m = re.match(r"Volume:\s*(\d+)%", part)
        if m:
            return int(m.group(1))
    return None
