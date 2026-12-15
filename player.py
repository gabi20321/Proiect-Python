import os
import time

#ascundere mesaj de bun venit pygame, trebuie setat inainte de import
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
try:
    import pygame
except Exception as e:
    pygame, _import_err = None, e

PREVIEW_LEN = 30.0


class PreviewPlayer:
    def __init__(self):#stare player preview 30s
        self.ready = False
        self.is_playing = self.is_paused = False
        self._start = self._paused_at = 0.0

    def _music(self):#initializare mixer la prima folosire
        if pygame is None:
            raise RuntimeError(_import_err)
        if not self.ready:
            pygame.mixer.init()
            self.ready = True
        return pygame.mixer.music

    def play(self, path: str):#pornire preview, intoarce (ok, mesaj)
        try:
            self.stop()
            music = self._music()
            music.load(path)
            music.play()
        except Exception as e:
            self.is_playing = self.is_paused = False
            return False, f"Audio indisponibil: {e}"
        self._start, self.is_playing, self.is_paused = time.monotonic(), True, False
        return True, ""

    def pause(self):#pauza
        if self.is_playing and not self.is_paused:
            pygame.mixer.music.pause()
            self._paused_at, self.is_paused = time.monotonic(), True

    def resume(self):#reluare dupa pauza
        if self.is_paused:
            self._start += time.monotonic() - self._paused_at
            pygame.mixer.music.unpause()
            self.is_paused = False

    def stop(self):#oprire si eliberare fisier
        if self.ready:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
            except Exception:
                pass
        self.is_playing = self.is_paused = False

    def position(self) -> float:#secunde scurse, fara timpul de pauza
        if not self.is_playing:
            return 0.0
        now = self._paused_at if self.is_paused else time.monotonic()
        return min(PREVIEW_LEN, now - self._start)

    def finished(self) -> bool:#detectare final natural al piesei
        if not self.is_playing or self.is_paused:
            return False
        return not pygame.mixer.music.get_busy() or self.position() >= PREVIEW_LEN
