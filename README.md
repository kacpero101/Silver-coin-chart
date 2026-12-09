# Ceny srebrnych monet u dealerów

Raz dziennie GitHub sam pobiera ceny sprzedaży wybranych monet z Mennicy Skarbowej i Goldenmarku,
dopisuje je do `data/ceny.csv` i odświeża wykres poniżej.

![Ceny monet](wykres.png)

![Moneta a spot](wykres_spot.png)

## Gdzie są dane
- `data/ceny.csv` – pełna historia (data, godzina, sklep, produkt, cena, dostępność). Otwiera się w Excelu/Numbers.
- `data/spot.csv` – giełdowa cena srebra w zł za uncję (Stooq XAGPLN, zapasowo Yahoo × kurs NBP).
- `wykres.png` i `wykres_spot.png` – wykresy, odświeżane po każdym pobraniu.

## Jak dodać monetę
Edytuj `produkty.yaml`: wklej adres strony produktu i nazwę. Tę samą monetę w obu sklepach nazwij tak samo.

## Ręczne uruchomienie
Zakładka **Actions → Codzienne ceny srebra → Run workflow**.
Lokalnie: `pip install -r requirements.txt && python pobierz_ceny.py && python pobierz_spot.py && python rysuj_wykres.py`.
