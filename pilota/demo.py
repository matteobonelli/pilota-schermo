"""Demo senza telefono: un'app finta, disegnata al momento, con un'offerta a pagamento e un avviso in mezzo al percorso.

Uso: python -m pilota.demo [--ocr] [--foto percorso.png]
  --ocr   legge davvero il testo dalle immagini (solo Windows); senza, il testo arriva dall'app finta
  --foto  salva le schermate attraversate affiancate
"""
import argparse
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .dispositivo import Dispositivo, ocr_windows
from .naviga import Riga, vai
from .visione import centro_colore

ROSSO, BLU, SFONDO = (214, 48, 49), (9, 105, 218), (246, 248, 250)

# schermata: (testi, pulsanti {scritta: (riquadro, colore, destinazione)}, destinazione di Indietro)
APP = {
    "home": (["Home", "Welcome back"], {"Orders": ((60, 420, 300, 490), BLU, "offerta")}, "home"),
    "offerta": (["Premium plan", "Only $9.99 per month"], {"Buy now": ((60, 420, 300, 490), BLU, "ACQUISTO")}, "avviso"),
    "avviso": (["News", "Version 2.1 is here"], {"X": ((290, 30, 340, 80), ROSSO, "ordini")}, "avviso"),
    "ordini": (["Order list", "Order A12: shipped"], {}, "home"),
}


class AppFinta(Dispositivo):
    def __init__(self, ocr=None):
        super().__init__("app-finta", ocr=ocr)
        self.stato, self.visitate = "home", ["home"]

    def scatto(self):
        testi, pulsanti, _ = APP[self.stato]
        img = Image.new("RGB", (360, 640), SFONDO)
        d = ImageDraw.Draw(img)
        for i, testo in enumerate(testi):
            d.text((30, 130 + 60 * i), testo, fill="black", font=ImageFont.load_default(34 if i == 0 else 24))
        for scritta, ((x0, y0, x1, y1), colore, _) in pulsanti.items():
            d.rounded_rectangle((x0, y0, x1, y1), 10, fill=colore)
            d.text(((x0 + x1) / 2, (y0 + y1) / 2), scritta, fill="white", anchor="mm", font=ImageFont.load_default(26))
        return img

    def testo(self, img):
        testi, pulsanti, _ = APP[self.stato]
        return self._ocr(img) if self._ocr else " ".join([*testi, *pulsanti])

    def _apri(self, stato):
        assert stato in APP, f"la demo non deve mai arrivare a {stato}"
        if stato != self.stato:
            self.stato = stato
            self.visitate.append(stato)

    def tocca(self, x, y):
        for (x0, y0, x1, y1), _, destinazione in APP[self.stato][1].values():
            if x0 <= x <= x1 and y0 <= y <= y1:
                self._apri(destinazione)
                return

    def indietro(self):
        self._apri(APP[self.stato][2])


TABELLA = [
    # la X non è testo affidabile per l'OCR: si trova dal colore
    Riga("avviso da chiudere", lambda t, img: "news" in t, lambda dev, img: dev.tocca(*(centro_colore(img, ROSSO) or (0, 0)))),
    Riga("home", lambda t, img: "welcomeback" in t, lambda dev, img: dev.tocca(180, 455)),
]


def lista_ordini(t, img):
    return "orderlist" in t


def main():
    p = argparse.ArgumentParser(description="Demo senza telefono")
    p.add_argument("--ocr", action="store_true")
    p.add_argument("--foto")
    a = p.parse_args()
    app = AppFinta(ocr_windows if a.ocr else None)
    riuscita = vai(app, TABELLA, lista_ordini, tempfile.mkdtemp())
    print("percorso:", " -> ".join(app.visitate), "| riuscito" if riuscita else "| fallito")
    if a.foto:
        striscia = Image.new("RGB", (380 * len(app.visitate) - 20, 640), "gray")
        for i, stato in enumerate(app.visitate):
            app.stato = stato
            striscia.paste(app.scatto(), (380 * i, 0))
        striscia.save(a.foto)
    return 0 if riuscita else 1


if __name__ == "__main__":
    sys.exit(main())
