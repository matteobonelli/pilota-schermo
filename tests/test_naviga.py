import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image

from pilota import demo, dispositivo, naviga
from pilota.visione import centro_colore, somiglia


class Orologio:
    """Tempo finto: sleep sposta le lancette senza aspettare."""

    def __init__(self):
        self.ora = 1000.0

    def time(self):
        return self.ora

    def sleep(self, s):
        self.ora += s

    def strftime(self, formato):
        return str(int(self.ora))


class Navigazione(unittest.TestCase):
    def setUp(self):
        self.orologio = Orologio()
        for modulo in (naviga, dispositivo):
            p = mock.patch.object(modulo, "time", self.orologio)
            p.start()
            self.addCleanup(p.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.blocchi = Path(tmp.name)
        self.app = demo.AppFinta()

    def vai(self, tabella=demo.TABELLA, obiettivo=demo.lista_ordini, **k):
        return naviga.vai(self.app, tabella, obiettivo, self.blocchi, log=lambda *a: None, **k)

    def test_arriva_senza_comprare(self):
        self.assertTrue(self.vai())
        self.assertEqual(self.app.visitate, ["home", "offerta", "avviso", "ordini"])
        self.assertEqual(list(self.blocchi.iterdir()), [])

    def test_pagamento_vince_su_tabella_e_obiettivo(self):
        self.app.stato = "offerta"
        compra = naviga.Riga("compra", lambda t, img: True, lambda dev, img: dev.tocca(180, 455))
        # l'obiettivo è sempre vero, ma su una schermata con un prezzo non vale
        self.assertTrue(self.vai([compra], lambda t, img: True))
        self.assertEqual(self.app.stato, "avviso")

    def test_tocco_senza_effetto_si_ferma_e_salva(self):
        tocchi = []
        a_vuoto = naviga.Riga("home", lambda t, img: "home" in t, lambda dev, img: tocchi.append(1))
        self.assertFalse(self.vai([a_vuoto]))
        self.assertEqual(len(tocchi), 3)
        self.assertEqual(len(list(self.blocchi.iterdir())), 1)

    def test_schermata_ignota_torna_indietro_senza_fretta(self):
        inizio, indietro = self.orologio.ora, []
        self.app.indietro = lambda: indietro.append(self.orologio.ora)
        self.assertFalse(self.vai([], secondi=40))
        self.assertGreaterEqual(indietro[0] - inizio, 9)
        self.assertLessEqual(len(indietro), 4)

    def test_parole_di_pagamento(self):
        for testo in ("Buy now", "Only 9.99 €", "$ 4", "Google Play", "Conferma acquisto: acquista"):
            self.assertTrue(naviga.pericolo(naviga.normalizza(testo)), testo)
        for testo in ("Order list", "Livello 12", ""):
            self.assertFalse(naviga.pericolo(naviga.normalizza(testo)), testo)


class Dispositivi(unittest.TestCase):
    def test_istanza_protetta_in_ogni_scrittura(self):
        for seriale in ("emulator-5554", "127.0.0.1:5555", "localhost:5555", " emulator-5554 "):
            with self.assertRaises(PermissionError, msg=seriale):
                dispositivo.Dispositivo(seriale, protetti=["emulator-5554"])
        for seriale in ("emulator-5556", "192.168.1.20:5555", "R58M12345"):
            dispositivo.Dispositivo(seriale, protetti=["emulator-5554"])

    def test_decodifica(self):
        dati = struct.pack("<IIII", 2, 1, 1, 0) + bytes([255, 0, 0, 255, 0, 0, 255, 255])
        img = dispositivo.decodifica(dati)
        self.assertEqual([img.getpixel((0, 0)), img.getpixel((1, 0))], [(255, 0, 0), (0, 0, 255)])
        for rotti in (b"", dati[:-1], struct.pack("<IIII", 2, 1, 5, 0) + bytes(8)):
            with self.assertRaises(ValueError):
                dispositivo.decodifica(rotti)

    def test_errore_di_adb_non_passa_in_silenzio(self):
        esito = SimpleNamespace(returncode=1, stdout=b"", stderr=b"device offline")
        with mock.patch.object(dispositivo.subprocess, "run", return_value=esito):
            with self.assertRaisesRegex(RuntimeError, "offline"):
                dispositivo.Dispositivo("emulator-5556").tocca(1, 2)

    def test_visione(self):
        img = Image.new("RGB", (100, 100), "white")
        self.assertIsNone(centro_colore(img, (255, 0, 0)))
        img.paste((255, 0, 0), (40, 60, 61, 81))
        self.assertEqual(centro_colore(img, (255, 0, 0)), (50, 70))
        ritaglio = img.crop((40, 60, 61, 81))
        self.assertTrue(somiglia(img, ritaglio, (40, 60, 61, 81)))
        self.assertFalse(somiglia(img, ritaglio, (0, 0, 21, 21)))


if __name__ == "__main__":
    unittest.main()
