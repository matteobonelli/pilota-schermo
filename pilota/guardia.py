"""Guardia: tiene acceso un programma che deve girare per giorni e decide quando riavviarlo.

Il processo vivo non basta: può ripetere lo stesso errore all'infinito. Per questo il programma controllato manda
tre segnali (classe Segnali) e la guardia distingue «acceso» da «sta avanzando».
"""
import re
import subprocess
import time
from pathlib import Path

FINITO, SERVE_PERSONA = 0, 3        # codici di uscita del programma; tutti gli altri sono guasti da riavviare


class Segnali:
    """Lato programma. La guardia legge gli stessi due file."""

    def __init__(self, cartella):
        self.registro, self.file_battito = Path(cartella) / "registro.log", Path(cartella) / "battito"
        self.registro.parent.mkdir(parents=True, exist_ok=True)

    def riga(self, testo, tipo="INFO"):
        with open(self.registro, "a", encoding="utf-8") as f:
            f.write(f"{tipo} {testo}\n")

    def avanti(self, testo):
        """Un passo vero, non un tentativo."""
        self.riga(testo, "AVANTI")

    def pausa(self, testo):
        """Attesa voluta: la guardia non la scambia per un blocco."""
        self.riga(testo, "PAUSA")

    def battito(self):
        self.file_battito.write_text(str(int(time.time())))


class Guardia:
    def __init__(self, comando, cartella, *, silenzio=900, battito=300, uguali=40, finestra=180, pausa=1800,
                 riavvii=5, periodo=7200, attese=(900, 1800, 3600, 7200), avvisa=print, orologio=time,
                 apri=subprocess.Popen):
        self.comando, self.segnali = comando, Segnali(cartella)
        self.silenzio, self.max_battito, self.uguali, self.finestra, self.pausa = silenzio, battito, uguali, finestra, pausa
        self.riavvii, self.periodo, self.attese = riavvii, periodo, attese
        self.avvisa, self.orologio, self.apri = avvisa, orologio, apri
        self.processo, self.storia = None, []
        self.riprese = []       # shortcut: solo in memoria, riavviando la guardia si azzerano; su file se serve
        self.letto = self.segnali.registro.stat().st_size if self.segnali.registro.exists() else 0

    def avvia(self):
        self.avviato = self.progresso = self.orologio.time()
        self.in_pausa, self.viste = None, []
        self.processo = self.apri(self.comando)

    def ferma(self):
        if self.processo and self.processo.poll() is None:
            self.processo.kill()
            self.processo.wait()

    def _leggi(self, ora):
        try:
            with open(self.segnali.registro, "rb") as f:
                f.seek(self.letto)
                dati = f.read()
        except FileNotFoundError:
            return
        dati = dati[:dati.rfind(b"\n") + 1]        # l'ultima riga può essere scritta a metà
        self.letto += len(dati)
        for riga in dati.decode("utf-8", "replace").splitlines():
            tipo = riga.split(" ", 1)[0]
            if tipo == "AVANTI":
                self.progresso, self.in_pausa = ora, None
            elif tipo == "PAUSA":
                self.in_pausa = ora
            self.viste.append((ora, re.sub(r"\d+", "#", riga)))     # «passo 12» e «passo 13» sono la stessa riga

    def problema(self):
        """Motivo per riavviare, o None."""
        ora = self.orologio.time()
        self._leggi(ora)
        self.viste = [v for v in self.viste if ora - v[0] < self.finestra]
        righe = [r for _, r in self.viste if not r.startswith("AVANTI")]
        frequente = max(set(righe), key=righe.count, default=None)
        if frequente and righe.count(frequente) > self.uguali:
            return f"ciclo a vuoto: '{frequente}' ripetuta {righe.count(frequente)} volte"
        try:
            ultimo = int(self.segnali.file_battito.read_text())
        except FileNotFoundError:
            ultimo = 0
        except ValueError:
            ultimo = ora                            # file letto mentre veniva riscritto
        if ora - max(ultimo, self.avviato) > self.max_battito:
            return "nessun battito"
        if ora - self.progresso > self.silenzio and (self.in_pausa is None or ora - self.in_pausa > self.pausa):
            return "acceso ma non avanza"
        return None

    def giro(self):
        """Un controllo. None = si continua, altrimenti il motivo per cui la guardia ha finito."""
        if self.processo is None:
            self.avvia()
            return None
        codice = self.processo.poll()
        if codice == FINITO:
            return "finito"
        if codice == SERVE_PERSONA:
            self.avvisa("il programma chiede una persona")
            return "serve una persona"
        motivo = self.problema() if codice is None else f"uscito con codice {codice}"
        if motivo is None:
            return None
        self.ferma()
        ora = self.orologio.time()
        self.storia = [t for t in self.storia if ora - t < self.periodo] + [ora]
        if len(self.storia) > self.riavvii:
            self.riprese = [t for t in self.riprese if ora - t < 86400]
            if len(self.riprese) >= len(self.attese):
                self.avvisa(f"mi fermo, i riavvii non bastano: {motivo}")
                return "serve una persona"
            attesa = self.attese[len(self.riprese)]
            self.segnali.riga(f"troppi riavvii ({motivo}), riprovo fra {attesa} s", "GUARDIA")
            self.orologio.sleep(attesa)
            self.riprese.append(self.orologio.time())
            self.storia = []
        self.segnali.riga(f"riavvio: {motivo}", "GUARDIA")
        self.avvia()
        return None

    def esegui(self, ogni=20):
        try:
            while (esito := self.giro()) is None:
                self.orologio.sleep(ogni)
            return esito
        finally:
            self.ferma()
