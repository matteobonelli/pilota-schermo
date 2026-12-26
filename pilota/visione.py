"""Riconoscimenti che non passano dall'OCR: confronti fra immagini e ricerca di un colore."""
import numpy as np


def miniatura(img):
    return np.array(img.convert("L").resize((24, 40))).astype(int)


def differenza(a, b):
    """Differenza media (0-255) fra due miniature."""
    return float(np.abs(a - b).mean())


def somiglia(img, riferimento, riquadro, soglia=15):
    """Il riquadro dello schermo è uguale al ritaglio di riferimento? Per le scritte che l'OCR non legge."""
    a = np.array(img.convert("L").crop(riquadro), int)
    b = np.array(riferimento.convert("L"), int)
    return a.shape == b.shape and float(np.abs(a - b).mean()) < soglia


def centro_colore(img, rgb, tolleranza=20, minimo=200):
    """Centro (x, y) dei pixel di quel colore, o None se sono meno di `minimo`."""
    a = np.array(img.convert("RGB")).astype(int)
    ys, xs = np.nonzero((np.abs(a - np.array(rgb)) <= tolleranza).all(axis=2))
    return (int(xs.mean()), int(ys.mean())) if len(xs) >= minimo else None
