# Pilota schermo

Motore in Python per automatizzare app Android che non offrono API: guarda lo schermo, capisce dove si trova, decide la mossa e si accorge quando non sta avanzando.

![Il percorso della demo: home, offerta a pagamento, avviso, lista ordini](docs/percorso.png)

*La demo deve arrivare alla lista ordini. In mezzo compaiono un'offerta a pagamento, da cui torna indietro senza comprare, e un avviso da chiudere.*

## Provarlo

Non serve un telefono: l'app della demo è finta e viene disegnata al momento.

```
pip install -r requirements.txt
python -m pilota.demo          # aggiungere --ocr su Windows per leggere davvero il testo dalle immagini
python -m unittest
```

## Come funziona

| Modulo | Compito |
|---|---|
| `dispositivo.py` | schermate, tocchi e testo tramite adb; rifiuta le istanze protette |
| `visione.py` | riconoscimenti senza OCR: ritagli di riferimento e colori |
| `naviga.py` | tabella «schermata → mossa» e regole per non insistere alla cieca |
| `guardia.py` | sorveglia un programma che gira per giorni e lo riavvia quando serve |

Un percorso è una tabella, non una sequenza di tocchi:

```python
TABELLA = [
    Riga("avviso", lambda t, img: "news" in t, lambda dev, img: dev.tocca(315, 55)),
    Riga("home", lambda t, img: "welcomeback" in t, lambda dev, img: dev.tocca(180, 455)),
]
vai(Dispositivo("emulator-5556"), TABELLA, lambda t, img: "orderlist" in t, "blocchi")
```

La guardia lancia qualsiasi comando. Il programma sorvegliato usa `Segnali` per dire che è vivo e che avanza:

```python
Guardia([sys.executable, "lavoro.py"], "stato").esegui()
```

## Problemi incontrati e scelte

- **Popup inattesi e tocchi persi.** Una sequenza fissa si rompe al primo imprevisto. Qui a ogni scatto si riparte da ciò che si vede.
- **Processo acceso ma fermo.** Un programma può scrivere nel registro per ore senza concludere nulla. La guardia separa battito, tentativi e progressi veri, e riconosce le righe che si ripetono anche se cambiano i numeri.
- **Riavvii senza fine.** Dopo troppi riavvii ravvicinati le attese crescono (15, 30, 60, 120 minuti), poi si chiede l'intervento di una persona.
- **Pagamenti.** La regola sui prezzi viene prima di ogni altra, anche dell'obiettivo: davanti a un prezzo si torna solo indietro.
- **Istanza sbagliata.** `emulator-5554` e `127.0.0.1:5555` sono lo stesso emulatore: la protezione li confronta per porta.
- **Pause fisse.** Dopo un tocco si aspetta che lo schermo cambi e si fermi, non un numero di secondi deciso a priori.
- **Scritte illeggibili.** Dove l'OCR sbaglia si confronta un ritaglio o si cerca un colore.

I test usano un orologio finto: le attese di ore si provano in un istante.

## Limiti

- L'OCR incluso funziona solo su Windows; altrove si passa una propria funzione con `Dispositivo(..., ocr=...)`.
- Il blocco sui pagamenti dipende dal testo letto: riduce il rischio, non lo elimina. Non usarlo con un metodo di pagamento attivo.
- Le coordinate valgono per una sola risoluzione.
- Le riprese della guardia restano in memoria: se si riavvia la guardia, il conteggio riparte.

## Origine

È la parte riutilizzabile di un'automazione personale più grande, riscritta e semplificata. Usarlo solo su app proprie o dove i termini di servizio lo permettono.
