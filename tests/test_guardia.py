import sys
import tempfile
import time
import unittest
from pathlib import Path

from pilota.guardia import FINITO, SERVE_PERSONA, Guardia

from .test_naviga import Orologio


class Processo:
    def __init__(self):
        self.codice = None

    def poll(self):
        return self.codice

    def kill(self):
        self.codice = -9

    def wait(self):
        return self.codice


class ProvaGuardia(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cartella, self.orologio = Path(tmp.name), Orologio()
        self.processi, self.avvisi = [], []
        self.g = Guardia(["finto"], self.cartella, orologio=self.orologio, avvisa=self.avvisi.append, apri=self.apri)
        self.g.giro()

    def apri(self, comando):
        self.processi.append(Processo())
        return self.processi[-1]

    def passa(self, secondi, battito=True):
        self.orologio.sleep(secondi)
        if battito:
            self.g.segnali.file_battito.write_text(str(int(self.orologio.ora)))

    def test_chi_avanza_non_si_tocca(self):
        for n in range(100):
            self.passa(60)
            self.g.segnali.avanti(f"passo {n}")
            self.assertIsNone(self.g.giro())
        self.assertEqual(len(self.processi), 1)

    def test_acceso_ma_fermo(self):
        self.passa(890)
        self.g.segnali.riga("ci provo")             # un tentativo non è un progresso
        self.assertIsNone(self.g.problema())
        self.passa(20)
        self.assertEqual(self.g.problema(), "acceso ma non avanza")

    def test_attesa_voluta_ma_non_infinita(self):
        self.passa(800)
        self.g.segnali.pausa("manutenzione")
        self.assertIsNone(self.g.problema())
        self.passa(1700)
        self.assertIsNone(self.g.problema())
        self.passa(200)
        self.assertEqual(self.g.problema(), "acceso ma non avanza")

    def test_ciclo_a_vuoto_con_numeri_diversi(self):
        for n in range(41):
            self.g.segnali.riga(f"tentativo {n}")
        self.assertIn("ciclo a vuoto", self.g.problema())

    def test_senza_battito(self):
        self.passa(301, battito=False)
        self.assertEqual(self.g.problema(), "nessun battito")

    def test_battito_letto_a_meta(self):
        self.passa(301, battito=False)
        self.g.segnali.file_battito.write_text("")
        self.assertIsNone(self.g.problema())

    def test_riga_scritta_a_meta(self):
        with open(self.g.segnali.registro, "a", encoding="utf-8", newline="") as f:
            f.write("AVAN")
            f.flush()
            self.passa(100)
            self.g.problema()
            f.write("TI passo\n")
        self.g.problema()
        self.assertEqual(self.g.progresso, self.orologio.ora)

    def test_attese_crescenti_poi_chiede_aiuto(self):
        attese, esito = [], None
        while esito is None:
            self.processi[-1].codice = 1
            prima = self.orologio.ora
            esito = self.g.giro()
            if self.orologio.ora > prima:
                attese.append(self.orologio.ora - prima)
        self.assertEqual(attese, [900, 1800, 3600, 7200])
        self.assertEqual((esito, len(self.avvisi)), ("serve una persona", 1))

    def test_codici_di_uscita(self):
        self.processi[-1].codice = FINITO
        self.assertEqual(self.g.giro(), "finito")
        self.processi[-1].codice = SERVE_PERSONA
        self.assertEqual(self.g.giro(), "serve una persona")
        self.assertEqual((len(self.processi), len(self.avvisi)), (1, 1))


class ProcessoVero(unittest.TestCase):
    def test_riavvia_un_programma_bloccato(self):
        """Il primo avvio si blocca, il secondo finisce."""
        with tempfile.TemporaryDirectory() as tmp:
            codice = ("import pathlib, sys, time; p = pathlib.Path(sys.argv[1]) / 'gia';\n"
                      "if p.exists(): sys.exit(0)\n"
                      "p.touch(); time.sleep(60)")
            g = Guardia([sys.executable, "-c", codice, tmp], tmp, battito=3)
            inizio = time.time()
            self.assertEqual(g.esegui(ogni=0.2), "finito")
            self.assertLess(time.time() - inizio, 30)
            self.assertIn("riavvio: nessun battito", g.segnali.registro.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
