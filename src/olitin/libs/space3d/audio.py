"""Global, 3D positional (Vec3), and 2D screen-panned (Vec2) audio system for space3d."""

import math
import os
from pathlib import Path
import threading

from olitin.libs.space3d.math3d import Vec2, Vec3, basis_vectors

_MIXER_READY = False
_MIXER_LOCK = threading.Lock()


def _ensure_pygame_mixer() -> bool:
    global _MIXER_READY
    with _MIXER_LOCK:
        if _MIXER_READY:
            return True
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            _MIXER_READY = True
            return True
        except Exception:
            return False


class SoundHandle:
    def __init__(
        self,
        path: str,
        *,
        volume: float = 1.0,
        loop: bool = False,
        position: Vec3 | Vec2 | None = None,
        attach_to=None,
        min_distance: float = 1.0,
        max_distance: float = 35.0,
        scene=None,
    ):
        self.path = str(path)
        self.volume = max(0.0, min(1.0, float(volume)))
        self.loop = bool(loop)
        self.position = position
        self.attach_to = attach_to
        self.min_distance = max(0.1, float(min_distance))
        self.max_distance = max(self.min_distance + 0.1, float(max_distance))
        self.scene = scene

        self.is_playing = False
        self.is_paused = False
        self.pan = 0.0
        self.left_gain = self.volume
        self.right_gain = self.volume
        self.effective_volume = self.volume
        self._pg_sound = None
        self._pg_channel = None
        self.update_spatial()

    def update_spatial(self) -> None:
        pos = self.attach_to.position if self.attach_to is not None else self.position
        if pos is None:
            self.pan = 0.0
            self.effective_volume = self.volume
            self.left_gain = self.volume
            self.right_gain = self.volume
        elif isinstance(pos, Vec2):
            pan = max(-1.0, min(1.0, pos.x))
            dist_factor = max(0.0, 1.0 - min(1.0, abs(pos.y) * 0.35))
            eff = self.volume * dist_factor
            angle = (pan + 1.0) * (math.pi * 0.25)
            self.pan, self.effective_volume = pan, eff
            self.left_gain, self.right_gain = eff * math.cos(angle), eff * math.sin(angle)
        elif isinstance(pos, Vec3):
            if self.scene is not None:
                cam_pos = self.scene.camera.position
                right_vec, _, _ = basis_vectors(self.scene.camera.rotation)
            else:
                cam_pos, right_vec = Vec3(0.0, 0.0, 0.0), Vec3(1.0, 0.0, 0.0)
            delta = pos - cam_pos
            dist = delta.length
            if dist <= self.min_distance:
                atten = 1.0
            elif dist >= self.max_distance:
                atten = 0.0
            else:
                atten = (1.0 - (dist - self.min_distance) / (self.max_distance - self.min_distance)) ** 2
            pan = 0.0 if dist <= 1e-6 else max(-1.0, min(1.0, delta.normalize().dot(right_vec)))
            eff = self.volume * atten
            angle = (pan + 1.0) * (math.pi * 0.25)
            self.pan, self.effective_volume = pan, eff
            self.left_gain, self.right_gain = eff * math.cos(angle), eff * math.sin(angle)

        if self._pg_channel is not None:
            try:
                self._pg_channel.set_volume(self.left_gain, self.right_gain)
            except Exception:
                pass

    def play(self) -> None:
        self.update_spatial()
        p = Path(self.path)
        if not p.is_file():
            raise FileNotFoundError(f"sound file not found: '{p}'")
        self.is_playing = True
        self.is_paused = False
        if _ensure_pygame_mixer():
            try:
                import pygame
                if self._pg_sound is None:
                    self._pg_sound = pygame.mixer.Sound(str(p))
                ch = self._pg_sound.play(loops=-1 if self.loop else 0)
                if ch is not None:
                    self._pg_channel = ch
                    ch.set_volume(self.left_gain, self.right_gain)
                return
            except Exception:
                pass
        if os.name == "nt" and p.suffix.lower() == ".wav":
            try:
                import winsound
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC | (winsound.SND_LOOP if self.loop else 0)
                winsound.PlaySound(str(p), flags)
            except Exception:
                pass

    def pause(self) -> None:
        self.is_paused = True
        if self._pg_channel is not None:
            try: self._pg_channel.pause()
            except Exception: pass

    def resume(self) -> None:
        self.is_paused = False
        if self._pg_channel is not None:
            try: self._pg_channel.unpause()
            except Exception: pass

    def stop(self) -> None:
        self.is_playing = False
        self.is_paused = False
        if self._pg_channel is not None:
            try: self._pg_channel.stop()
            except Exception: pass
            self._pg_channel = None
        elif os.name == "nt":
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception: pass
