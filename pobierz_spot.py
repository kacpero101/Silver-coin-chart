"""Pobiera giełdową cenę spot srebra w PLN za uncję i dopisuje ją do data/spot.csv.

Źródła (po kolei, pierwsze działające wygrywa):
  1. Swissquote (publiczny kurs XAG/USD) × kurs USD z NBP
  2. gold-api.com (XAG w USD) × kurs USD z NBP
  3. Stooq – notowanie XAGPLN (srebro w złotych za uncję)
  4. Yahoo Finance (kontrakt na srebro SI=F, USD/oz) × kurs USD z NBP
  5. Kurs srebra podawany na stronie produktu Mennicy Skarbowej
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
PLIK_CSV = KATALOG / "data" / "spot.csv"
KOLUMNY = ["data", "godzina", "spot_pln_oz", "zrodlo"]
NAGLOWKI = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) Chrome/131.0"}


def kurs_usd_nbp() -> float:
    r = requests.get("https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json", timeout=30)
    r.raise_for_status()
    return float(r.json()["rates"][0]["mid"])


def sprawdz(cena: float) -> float:
    if not 20 < cena < 5000:
        raise ValueError(f"podejrzana cena {cena}")
    return cena


def ze_swissquote() -> float:
    r = requests.get("https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAG/USD",
                     headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    ceny = r.json()[0]["spreadProfilePrices"][0]
    usd_oz = (float(ceny["bid"]) + float(ceny["ask"])) / 2
    return sprawdz(usd_oz * kurs_usd_nbp())


def z_gold_api() -> float:
    r = requests.get("https://api.gold-api.com/price/XAG", headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    return sprawdz(float(r.json()["price"]) * kurs_usd_nbp())


def ze_stooq() -> float:
    r = requests.get("https://stooq.pl/q/l/?s=xagpln&f=sd2t2c&h&e=csv",
                     headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    wiersze = list(csv.DictReader(r.text.splitlines()))
    cena = float(wiersze[0]["Close"])  # "N/D" -> ValueError
    if not 20 < cena < 5000:
        raise ValueError(f"podejrzana cena {cena}")
    return cena


def z_yahoo_i_nbp() -> float:
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/SI=F",
                     headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    usd_oz = float(r.json()["chart"]["result"][0]["meta"]["regularMarketPrice"])
    r = requests.get("https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json", timeout=30)
    r.raise_for_status()
    usd_pln = float(r.json()["rates"][0]["mid"])
    return usd_oz * usd_pln


def z_mennicy_skarbowej() -> float:
    produkty = yaml.safe_load((KATALOG / "produkty.yaml").read_text(encoding="utf-8"))["produkty"]
    url = next(p["url"] for p in produkty if "mennicaskarbowa" in p["url"])
    r = requests.get(url, headers=NAGLOWKI, timeout=30)
    r.raise_for_status()
    tekst = re.sub(r"<[^>]+>", " ", r.text)
    tekst = re.sub(r"\s+", " ", tekst.replace("&nbsp;", " "))
    m = re.search(r"(?:Srebro|Silver)\D{0,80}?(\d[\d ]*[.,]\d{2})\s*PLN\s*/\s*uncj", tekst)
    if not m:
        raise ValueError("nie znaleziono kursu srebra na stronie")
    return float(m.group(1).replace(" ", "").replace(",", "."))


def main() -> int:
    zrodla = [("Swissquote XAG/USD x NBP", ze_swissquote), ("gold-api XAG x NBP", z_gold_api),
              ("stooq XAGPLN", ze_stooq), ("Yahoo SI=F x NBP USD", z_yahoo_i_nbp),
              ("kurs Mennicy Skarbowej", z_mennicy_skarbowej)]
    for nazwa, funkcja in zrodla:
        try:
            spot = funkcja()
            break
        except Exception as e:  # noqa: BLE001 – próbujemy kolejnego źródła
            print(f"Źródło {nazwa} nie działa: {e}", file=sys.stderr)
    else:
        print("BŁĄD: nie udało się pobrać ceny spot", file=sys.stderr)
        return 1

    teraz = datetime.now(ZoneInfo("Europe/Warsaw"))
    PLIK_CSV.parent.mkdir(exist_ok=True)
    nowy = not PLIK_CSV.exists()
    with PLIK_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLUMNY)
        if nowy:
            w.writeheader()
        w.writerow({"data": teraz.strftime("%Y-%m-%d"), "godzina": teraz.strftime("%H:%M"),
                    "spot_pln_oz": f"{spot:.2f}", "zrodlo": nazwa})
    print(f"OK    spot srebra: {spot:.2f} zł/oz ({nazwa})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
