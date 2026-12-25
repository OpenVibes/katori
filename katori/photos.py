"""Photos: checked before decoding, turned upright, stripped of all metadata, kept in three sizes, sent through signed links."""

from __future__ import annotations

import hashlib
import hmac
import io
import re
import secrets
import threading
import time
import warnings
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageOps, UnidentifiedImageError

from .db import Forbidden, NotFound, TooLarge, WrongType

if TYPE_CHECKING:
    from .core import Core

SIZES = {"full": 2048, "card": 800, "thumb": 240}
MAX_PIXELS = 40_000_000
FORMATS = ("JPEG", "PNG", "WEBP")
OURS = re.compile(r"([0-9a-f]{24})-(?:full|card|thumb)\.jpg")
WRONG = "Send the photo as JPEG, PNG or WebP."
Image.MAX_IMAGE_PIXELS = MAX_PIXELS * 2     # ours is checked first, from the header
_one_at_a_time = threading.Lock()           # a 40 megapixel photo takes about 120 MB while it is decoded


@dataclass
class Saved:
    file: str
    width: int
    height: int
    taken_at: float | None


class Photos:
    def __init__(self, core: Core) -> None:
        self.core, self.db, self.folder = core, core.db, core.settings.photo_dir
        self.folder.mkdir(parents=True, exist_ok=True)

    def save(self, raw: bytes) -> Saved:
        """Write the three sizes. The row is made with the meal; files without a row are swept away later."""
        try:
            with warnings.catch_warnings(), _one_at_a_time:
                warnings.simplefilter("ignore")
                with Image.open(io.BytesIO(raw), formats=FORMATS) as im:
                    if im.width * im.height > MAX_PIXELS:
                        raise TooLarge("This photo is over 40 megapixels.")
                    exif = im.getexif()
                    taken = self._taken_at(exif)
                    im.seek(0)
                    im.draft("RGB", (SIZES["full"], SIZES["full"]))
                    im.load()
                    full = ImageOps.exif_transpose(im)
                    if full.mode in ("RGBA", "LA", "P", "PA"):
                        full = full.convert("RGBA")
                        flat = Image.new("RGB", full.size, "white")
                        flat.paste(full, mask=full.getchannel("A"))
                        full = flat
                    full = full.convert("RGB")
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as e:
            raise WrongType(WRONG) from e
        name = secrets.token_hex(12)
        full.thumbnail((SIZES["full"],) * 2, Image.Resampling.LANCZOS)
        size = full.size
        for label, side in SIZES.items():
            copy = full.copy()
            copy.thumbnail((side, side), Image.Resampling.LANCZOS)
            copy.info.clear()
            copy.save(self.folder / f"{name}-{label}.jpg", "JPEG", quality=85, optimize=True)
        return Saved(name, *size, taken)

    def _taken_at(self, exif: Image.Exif) -> float | None:
        try:
            sub = exif.get_ifd(0x8769)
            text, offset = sub.get(0x9003), sub.get(0x9011)
            if not text:
                return None
            at = datetime.strptime(str(text).strip("\0 "), "%Y:%m:%d %H:%M:%S")
            return self.core.clock.parse(at.isoformat() + (str(offset).strip("\0 ") if offset else ""))
        except Exception:  # noqa: BLE001  (a broken date only means that we don't know it)
            return None

    def add(self, s: Saved) -> int:
        return self.db.x("INSERT INTO photos(file,width,height,created_at) VALUES(?,?,?,?)",
                         (s.file, s.width, s.height, self.core.clock.now())).lastrowid

    def discard(self, file: str) -> None:
        for label in SIZES:
            (self.folder / f"{file}-{label}.jpg").unlink(missing_ok=True)

    def sweep(self) -> None:
        """Remove photos of ours that lost their row, or never got one because the server stopped in between."""
        known = {r["file"] for r in self.db.q("SELECT file FROM photos")}
        for p in self.folder.glob("*-*.jpg"):
            ours = OURS.fullmatch(p.name)
            if ours and ours[1] not in known and time.time() - p.stat().st_mtime > 3600:
                p.unlink(missing_ok=True)

    # -------------------------------------------------------------- links

    def _sign(self, pid: int, size: str, exp: int) -> str:
        text = f"{pid}:{size}:{exp}:{self.db.meta('link_number', 1)}"
        return hmac.new(self.db.meta("secret").encode(), text.encode(), hashlib.sha256).hexdigest()[:40]

    def link(self, pid: int, size: str, exp: int) -> str:
        return f"/api/v1/photos/{pid}/{size}?exp={exp}&sig={self._sign(pid, size, exp)}"

    def out(self, pid: int | None, for_key: bool) -> dict[str, Any] | None:
        p = self.db.one("SELECT * FROM photos WHERE id=?", (pid,)) if pid else None
        if p is None:
            return None
        hidden = for_key and self.core.mode == "local"
        exp = (int(self.core.clock.now()) // 3600 + 2) * 3600     # the same for an hour, so that browsers can cache it
        return {"id": p["id"], "width": p["width"], "height": p["height"],
                "links": None if hidden else {s: self.link(p["id"], s, exp) for s in ("thumb", "card", "full")},
                "expires_at": None if hidden else self.core.clock.iso(exp)}

    def check_link(self, pid: int, size: str, exp: str, sig: str) -> None:
        good = re.fullmatch(r"[0-9]{1,12}", exp) and hmac.compare_digest(self._sign(pid, size, int(exp)).encode(), sig.encode())
        if not good or int(exp) < self.core.clock.now():
            raise Forbidden("This link has expired.")

    def read(self, pid: int, size: str) -> bytes:
        file = self.db.val("SELECT file FROM photos WHERE id=?", (pid,))
        path = self.folder / f"{file}-{size}.jpg"
        if file is None or size not in SIZES or not path.is_file():
            raise NotFound("There is no such photo.")
        return path.read_bytes()
