"""Pobiera giełdowe ceny spot srebra i złota w PLN za uncję.

Zapis:  data/spot.csv (srebro)  i  data/spot_zloto.csv (złoto)

Źródła (po kolei, pierwsze działające wygrywa):
  1. Swissquote (publiczny kurs XAG/USD, XAU/USD) × kurs USD z NBP
  2. gold-api.com × kurs USD z NBP
  3. Stooq (XAGPLN / XAUPLN)
  4. Yahoo Finance (kontrakty SI=F / GC=F) × kurs USD z NBP
  5. Kurs podawany na stronie produktu Mennicy Skarbowej
"""
import csv
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml

KATALOG = Path(__file__).parent
KOLUMNY = ["data", "godzina", "spot_pln_oz", "zrodlo"]
NAGLOWKI = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) Chrome/131.0"}

METALE = {
    "srebro": {"symbol": "XAG", "yahoo": "SI=F", "plik": "spot.csv",
               "zakres": (20, 5000), "slowa": "Srebro|Silver"},
    "zloto": {"symbol": "XAU", "yahoo": "GC=F", "plik": "spot_zloto.csv",
              "zakres": (2000, 100000), "slowa": "Złoto|Zloto|Gold"},
}

_kurs_usd = None


def kurs_usd_nbp() -> float:
    global _kurs_usd
    if _kurs_usd is None:
        r = requests.get("https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json", timeout=30)
        r.raise_for_status()
        _kurs_usd = float(r.json()["rates"][0]["mid"])
    return _kurs_usd


def ze_swissquote(m) -> float:
    r = requests.get("https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/"
                     f"{m['symbol']}/USD", headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    ceny = r.json()[0]["spreadProfilePrices"][0]
    return (float(ceny["bid"]) + float(ceny["ask"])) / 2 * kurs_usd_nbp()


def z_gold_api(m) -> float:
    r = requests.get(f"https://api.gold-api.com/price/{m['symbol']}", headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    return float(r.json()["price"]) * kurs_usd_nbp()


def ze_stooq(m) -> float:
    r = requests.get(f"https://stooq.pl/q/l/?s={m['symbol'].lower()}pln&f=sd2t2c&h&e=csv",
                     headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    return float(list(csv.DictReader(r.text.splitlines()))[0]["Close"])


def z_yahoo(m) -> float:
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{m['yahoo']}",
                     headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    return float(r.json()["chart"]["result"][0]["meta"]["regularMarketPrice"]) * kurs_usd_nbp()


def z_mennicy_skarbowej(m) -> float:
    produkty = yaml.safe_load((KATALOG / "produkty.yaml").read_text(encoding="utf-8"))["produkty"]
    url = next(p["url"] for p in produkty if "mennicaskarbowa" in p["url"])
    r = requests.get(url, headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    tekst = re.sub(r"<[^>]+>", " ", r.text)
    tekst = re.sub(r"\s+", " ", tekst.replace("&nbsp;", " "))
    wynik = re.search(rf"(?:{m['slowa']})\D{{0,80}}?(\d[\d ]*[.,]\d{{2}})\s*PLN\s*/\s*uncj", tekst)
    if not wynik:
        raise ValueError("nie znaleziono kursu na stronie")
    return float(wynik.group(1).replace(" ", "").replace(",", "."))


ZRODLA = [("Swissquote x NBP", ze_swissquote), ("gold-api x NBP", z_gold_api),
          ("stooq", ze_stooq), ("Yahoo x NBP", z_yahoo), ("kurs Mennicy Skarbowej", z_mennicy_skarbowej)]


def pobierz(nazwa_metalu: str) -> bool:
    m = METALE[nazwa_metalu]
    for zrodlo, funkcja in ZRODLA:
        try:
            spot = funkcja(m)
            if not m["zakres"][0] < spot < m["zakres"][1]:
                raise ValueError(f"podejrzana cena {spot:.2f}")
            break
        except Exception as e:  # noqa: BLE001 – próbujemy kolejnego źródła
            print(f"{nazwa_metalu}: źródło {zrodlo} nie działa: {e}", file=sys.stderr)
    else:
        print(f"BŁĄD: nie udało się pobrać ceny spot ({nazwa_metalu})", file=sys.stderr)
        return False

    teraz = datetime.now(ZoneInfo("Europe/Warsaw"))
    plik = KATALOG / "data" / m["plik"]
    plik.parent.mkdir(exist_ok=True)
    nowy = not plik.exists()
    with plik.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLUMNY)
        if nowy:
            w.writeheader()
        w.writerow({"data": teraz.strftime("%Y-%m-%d"), "godzina": teraz.strftime("%H:%M"),
                    "spot_pln_oz": f"{spot:.2f}", "zrodlo": zrodlo})
    print(f"OK    spot {nazwa_metalu}: {spot:.2f} zł/oz ({zrodlo})")
    return True


def main() -> int:
    wyniki = [pobierz(metal) for metal in METALE]
    return 0 if all(wyniki) else 1


if __name__ == "__main__":
    sys.exit(main())
