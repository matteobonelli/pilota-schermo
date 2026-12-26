"""Un telefono o emulatore Android comandato con adb: schermate, tocchi, lettura del testo."""
import asyncio
import io
import re
import struct
import subprocess
import time

from PIL import Image

from .visione import differenza, miniatura


def porta(seriale):
    """Porta di console di un emulatore, o None. 'emulator-5554' e '127.0.0.1:5555' sono la stessa istanza."""
    m = re.fullmatch(r"(?:emulator-|127\.0\.0\.1:|localhost:)(\d{4,5})", seriale.strip())
    return int(m.group(1)) // 2 * 2 if m else None


def stessa_istanza(a, b):
    return a.strip() == b.strip() or (porta(a) is not None and porta(a) == porta(b))


def decodifica(dati):
    """`screencap` grezzo: larghezza, altezza, formato (1 = RGBA), spazio colore, poi i pixel. Evita la compressione PNG."""
    if len(dati) < 16:
        raise ValueError("schermata incompleta")
    w, h, formato = struct.unpack("<III", dati[:12])
    if formato != 1 or len(dati) != 16 + w * h * 4:
        raise ValueError("formato di screencap non previsto")
    return Image.frombuffer("RGBA", (w, h), dati[16:], "raw", "RGBA", 0, 1).convert("RGB")


def ocr_windows(img, lingua="en"):
    """OCR incluso in Windows: locale, nessun servizio esterno."""
    import winocr

    async def leggi():
        return await winocr.recognize_pil(img, lingua)

    return asyncio.run(leggi()).text


class Dispositivo:
    def __init__(self, seriale, adb="adb", protetti=(), ocr=ocr_windows):
        """`protetti`: istanze che il programma non deve mai toccare, comunque vengano scritte."""
        if any(stessa_istanza(seriale, p) for p in protetti):
            raise PermissionError(f"{seriale}: istanza protetta")
        self.seriale, self._adb, self._ocr = seriale, adb, ocr

    def adb(self, *args, timeout=60):
        r = subprocess.run([self._adb, "-s", self.seriale, *args], capture_output=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError(f"adb {args[0]}: " + r.stderr.decode("utf-8", "replace").strip())
        return r.stdout

    def scatto(self):
        for _ in range(3):
            try:
                return decodifica(self.adb("exec-out", "screencap"))
            except ValueError:
                pass
            try:
                return Image.open(io.BytesIO(self.adb("exec-out", "screencap", "-p"))).convert("RGB")
            except OSError:
                time.sleep(1)
        raise RuntimeError("schermata non riuscita")

    def tocca(self, x, y):
        self.adb("shell", "input", "tap", str(int(x)), str(int(y)))

    def indietro(self):
        self.adb("shell", "input", "keyevent", "4")

    def testo(self, img):
        return self._ocr(img)

    def assesta(self, prima, massimo):
        """Dopo un tocco aspetta la schermata nuova invece di una pausa fissa: cambiata rispetto a `prima`,
        non a tinta unita (caricamento) e ferma. Dopo `massimo` secondi torna comunque l'ultimo scatto."""
        fine, vecchia, precedente = time.time() + massimo, miniatura(prima), None
        while True:
            time.sleep(0.3)
            img = self.scatto()
            nuova = miniatura(img)
            pronta = (precedente is not None and nuova.std() > 12 and differenza(nuova, vecchia) >= 3
                      and differenza(nuova, precedente) < 1.5)
            if pronta or time.time() >= fine:
                return img
            precedente = nuova
