"""Pobiera aktualne ceny sprzedaży monet ze stron sklepów i dopisuje je do data/ceny.csv.

Uruchomienie:  python pobierz_ceny.py
"""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml
from bs4 import BeautifulSoup

KATALOG = Path(__file__).parent
PLIK_CSV = KATALOG / "data" / "ceny.csv"
KOLUMNY = ["data", "godzina", "sklep", "produkt", "cena_pln", "dostepny", "url"]

NAGLOWKI = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9",
}


def na_liczbe(tekst) -> float | None:
    """'1 234,56 zł' / '1234.56' / 338 -> 1234.56"""
    if tekst is None:
        return None
    if isinstance(tekst, (int, float)):
        return float(tekst)
    t = str(tekst).replace("\xa0", " ").replace("zł", "").replace("PLN", "").strip()
    t = re.sub(r"(?<=\d)[\s ](?=\d{3}\b)", "", t)  # spacje tysięcy
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    m = re.search(r"\d+(?:\.\d+)?", t)
    return float(m.group()) if m else None


def z_json_ld(soup) -> tuple[float | None, bool | None]:
    for skrypt in soup.find_all("script", type="application/ld+json"):
        try:
            dane = json.loads(skrypt.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        elementy = dane if isinstance(dane, list) else [dane]
        # rozwiń @graph
        for e in list(elementy):
            if isinstance(e, dict) and "@graph" in e:
                elementy.extend(e["@graph"])
        for e in elementy:
            if not isinstance(e, dict):
                continue
            typ = e.get("@type")
            if typ == "Product" or (isinstance(typ, list) and "Product" in typ):
                oferty = e.get("offers")
                if isinstance(oferty, list):
                    oferty = oferty[0] if oferty else None
                if isinstance(oferty, dict):
                    cena = na_liczbe(oferty.get("price") or oferty.get("lowPrice"))
                    dost = oferty.get("availability")
                    dostepny = None if dost is None else ("InStock" in str(dost))
                    if cena:
                        return cena, dostepny
    return None, None


def wyciagnij_cene(html: str) -> tuple[float | None, bool | None]:
    soup = BeautifulSoup(html, "html.parser")

    # 1. Dane strukturalne (najpewniejsze)
    cena, dostepny = z_json_ld(soup)

    # 2. Meta tagi / microdata
    if cena is None:
        for sel in [
            'meta[property="product:price:amount"]',
            'meta[itemprop="price"]',
            '[itemprop="price"][content]',
            ".current-price [content]",  # PrestaShop
        ]:
            el = soup.select_one(sel)
            if el and na_liczbe(el.get("content")):
                cena = na_liczbe(el.get("content"))
                break

    # 3. Widoczny tekst ceny
    if cena is None:
        for sel in [".current-price", ".product-price", ".price", "[class*=price]"]:
            el = soup.select_one(sel)
            if el and na_liczbe(el.get_text()):
                cena = na_liczbe(el.get_text())
                break

    if dostepny is None:
        tekst = soup.get_text(" ").lower()
        if "chwilowo niedostępny" in tekst or "produkt niedostępny" in tekst or "temporarily unavailable" in tekst:
            dostepny = False

    return cena, dostepny


def main() -> int:
    produkty = yaml.safe_load((KATALOG / "produkty.yaml").read_text(encoding="utf-8"))["produkty"]
    teraz = datetime.now(ZoneInfo("Europe/Warsaw"))
    PLIK_CSV.parent.mkdir(exist_ok=True)
    nowy = not PLIK_CSV.exists()

    bledy = 0
    with PLIK_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLUMNY)
        if nowy:
            w.writeheader()
        for p in produkty:
            try:
                r = requests.get(p["url"], headers=NAGLOWKI, timeout=30)
                r.raise_for_status()
                cena, dostepny = wyciagnij_cene(r.text)
            except requests.RequestException as e:
                print(f"BŁĄD  {p['sklep']} / {p['nazwa']}: {e}", file=sys.stderr)
                bledy += 1
                continue
            if cena is None:
                print(f"BRAK CENY  {p['sklep']} / {p['nazwa']} – sprawdź adres", file=sys.stderr)
                bledy += 1
                continue
            w.writerow({
                "data": teraz.strftime("%Y-%m-%d"),
                "godzina": teraz.strftime("%H:%M"),
                "sklep": p["sklep"],
                "produkt": p["nazwa"],
                "cena_pln": f"{cena:.2f}",
                "dostepny": "" if dostepny is None else ("tak" if dostepny else "nie"),
                "url": p["url"],
            })
            print(f"OK    {p['sklep']} / {p['nazwa']}: {cena:.2f} zł")

    # błąd tylko gdy nie udało się nic pobrać
    return 1 if bledy == len(produkty) else 0


if __name__ == "__main__":
    sys.exit(main())
