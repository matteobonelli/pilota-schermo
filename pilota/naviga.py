"""Navigazione a tabella: ogni riga dice come si riconosce una schermata e cosa fare quando compare.

Non c'è una sequenza di tocchi da ripetere: a ogni scatto si guarda dove si è davvero e si sceglie la mossa.
Un popup inatteso o un tocco perso non fanno saltare il percorso. L'idea della tabella viene da MaaFramework.
"""
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .visione import differenza, miniatura


class Riga(NamedTuple):
    nome: str
    riconosci: Callable     # (testo normalizzato, immagine) -> bool
    agisci: Callable        # (dispositivo, immagine) -> None


PERICOLO = re.compile(r"purchase|buynow|googleplay|payment|paywith|realmoney|acquista|pagamento|[$€£]\d|\d[$€£]")


def normalizza(testo):
    """Solo lettere, cifre e valute: l'OCR sbaglia spesso spazi e punteggiatura."""
    return re.sub(r"[^a-z0-9$€£]", "", testo.lower())


def pericolo(t):
    return bool(PERICOLO.search(t))


# Sempre la prima riga di ogni tabella, e vince anche sull'obiettivo: davanti a un prezzo si torna solo indietro.
PAGAMENTO = Riga("pagamento", lambda t, img: pericolo(t), lambda dev, img: dev.indietro())


def scegli(tabella, t, img):
    return next((r for r in (PAGAMENTO, *tabella) if r.riconosci(t, img)), None)


def scatto_fermo(dev, tentativi=8):
    """Aspetta la fine delle transizioni. Le schermate sempre animate escono dopo `tentativi`."""
    img = dev.scatto()
    for _ in range(tentativi):
        time.sleep(0.5)
        nuova = dev.scatto()
        if differenza(miniatura(nuova), miniatura(img)) < 3:
            return nuova
        img = nuova
    return img


def vai(dev, tabella, obiettivo, blocchi, *, secondi=150, ripetizioni=3, ignota=9, log=print):
    """True quando obiettivo(testo, img) è vero.

    Mai insistere alla cieca: la stessa riga oltre `ripetizioni` volte di fila, o il tempo finito, salvano la
    schermata nella cartella `blocchi` e tornano False. Schermata sconosciuta per `ignota` secondi: Indietro."""
    ultima, volte, toccato, ignota_da = None, 0, 0.0, None
    fine = time.time() + secondi
    while time.time() < fine:
        img = scatto_fermo(dev)
        t = normalizza(dev.testo(img))
        if not pericolo(t) and obiettivo(t, img):
            return True
        riga = scegli(tabella, t, img)
        if riga is None:
            ignota_da = ignota_da or time.time()
            if time.time() - ignota_da >= ignota:
                log("schermata sconosciuta -> Indietro:", t[:60])
                dev.indietro()
                ignota_da = time.time()
            time.sleep(1)
            continue
        ignota_da = None
        if riga.nome == ultima and time.time() - toccato < 4:      # l'app può essere solo lenta
            time.sleep(0.5)
            continue
        volte = volte + 1 if riga.nome == ultima else 1
        ultima = riga.nome
        if volte > ripetizioni:
            break
        log("schermata:", riga.nome)
        toccato = time.time()
        riga.agisci(dev, img)
        dev.assesta(img, 4)
    cartella = Path(blocchi)
    cartella.mkdir(parents=True, exist_ok=True)
    foto = cartella / f"{time.strftime('%Y%m%d_%H%M%S')}.png"
    dev.scatto().save(foto)
    log(f"fermo su '{ultima}', schermata salvata in {foto}")
    return False
