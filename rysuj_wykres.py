"""Rysuje wykresy z danych w data/:
  wykres.png        – ceny monet u dealerów
  wykres_spot.png   – srebrna moneta 1 oz vs spot srebra oraz ich stosunek
  wykres_zloto.png  – złota moneta 1 oz (np. Krugerrand) vs spot złota oraz ich stosunek
"""
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

KATALOG = Path(__file__).parent
CENY = KATALOG / "data" / "ceny.csv"
SPOT = KATALOG / "data" / "spot.csv"
SPOT_ZLOTO = KATALOG / "data" / "spot_zloto.csv"
STYLE = ["-", "--", ":", "-."]


def wczytaj_ceny():
    serie = defaultdict(dict)  # (sklep, produkt) -> {data: cena}
    with CENY.open(encoding="utf-8") as f:
        for w in csv.DictReader(f):
            d = datetime.strptime(w["data"], "%Y-%m-%d")
            serie[(w["sklep"], w["produkt"])][d] = float(w["cena_pln"])  # ostatni odczyt z dnia
    return serie


def wczytaj_spot(plik):
    spot = {}
    if plik.exists():
        with plik.open(encoding="utf-8") as f:
            for w in csv.DictReader(f):
                spot[datetime.strptime(w["data"], "%Y-%m-%d")] = float(w["spot_pln_oz"])
    return spot


def styl_sklepu(serie):
    return {s: STYLE[i % 4] for i, s in enumerate(sorted({s for s, _ in serie}))}


def formatuj_os(ax):
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m.%y"))


def wykres_cen(serie):
    style = styl_sklepu(serie)
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=120)
    for (sklep, produkt), punkty in sorted(serie.items()):
        x = sorted(punkty)
        ax.plot(x, [punkty[d] for d in x], style[sklep], marker="o", markersize=3,
                linewidth=1.8, label=f"{produkt} – {sklep}")
    ax.set_title("Cena sprzedaży srebrnych monet u dealerów")
    ax.set_ylabel("zł za sztukę")
    formatuj_os(ax)
    fig.autofmt_xdate()
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(KATALOG / "wykres.png")
    plt.close(fig)
    print("Zapisano wykres.png")


def wykres_spot(serie, spot, uncje, plik, metal="srebra"):
    jednouncjowe = {k: v for k, v in serie.items() if uncje.get(k[1], 1) == 1}
    if not spot or not jednouncjowe:
        print(f"Brak danych – pomijam {plik}")
        return
    style = styl_sklepu(jednouncjowe)

    fig, (gora, dol) = plt.subplots(2, 1, figsize=(10, 8), dpi=120, sharex=True,
                                    gridspec_kw={"height_ratios": [3, 2]})

    xs = sorted(spot)
    gora.plot(xs, [spot[d] for d in xs], color="black", linewidth=2.4,
              label=f"Spot {metal} (giełda), zł/oz")
    for (sklep, produkt), punkty in sorted(jednouncjowe.items()):
        x = sorted(punkty)
        linia, = gora.plot(x, [punkty[d] for d in x], style[sklep], marker="o", markersize=3,
                           linewidth=1.6, label=f"{produkt} – {sklep}")
        wspolne = [d for d in x if d in spot]
        dol.plot(wspolne, [punkty[d] / spot[d] for d in wspolne], style[sklep], marker="o",
                 markersize=3, linewidth=1.6, color=linia.get_color())

    gora.set_title(f"Moneta 1 oz a cena spot {metal}")
    gora.set_ylabel("zł")
    gora.legend(fontsize=8, loc="upper left")
    dol.axhline(1, color="black", linewidth=1)
    dol.set_ylabel("cena monety ÷ spot")
    dol.set_title(f"Stosunek ceny monety do spotu (1,05 = moneta o 5% droższa niż {metal[:-1]}o na giełdzie)",
                  fontsize=9)
    for ax in (gora, dol):
        formatuj_os(ax)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(KATALOG / plik)
    plt.close(fig)
    print(f"Zapisano {plik}")


def main():
    import yaml
    produkty = yaml.safe_load((KATALOG / "produkty.yaml").read_text(encoding="utf-8"))["produkty"]
    uncje = {p["nazwa"]: p.get("uncje", 1) for p in produkty}
    metal = {p["nazwa"]: p.get("metal", "srebro") for p in produkty}
    serie = wczytaj_ceny()
    srebrne = {k: v for k, v in serie.items() if metal.get(k[1], "srebro") == "srebro"}
    zlote = {k: v for k, v in serie.items() if metal.get(k[1]) == "zloto"}
    if srebrne:
        wykres_cen(srebrne)
    wykres_spot(srebrne, wczytaj_spot(SPOT), uncje, "wykres_spot.png", "srebra")
    wykres_spot(zlote, wczytaj_spot(SPOT_ZLOTO), uncje, "wykres_zloto.png", "złota")


if __name__ == "__main__":
    main()
