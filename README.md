# Ceny monet srebrnych i złotych u dealerów

Raz dziennie GitHub sam pobiera ceny sprzedaży wybranych monet z Mennicy Skarbowej i Goldenmarku,
dopisuje je do `data/ceny.csv` i odświeża wykresy poniżej.

![Srebrna moneta a spot srebra](wykres_srebro.png)

![Krugerrand a spot złota](wykres_zloto.png)

## Gdzie są dane
- `data/ceny.csv` – pełna historia (data, godzina, sklep, produkt, cena, dostępność). Otwiera się w Excelu/Numbers.
- `data/spot_zloto.csv` – giełdowa cena złota w zł za uncję.
- `data/spot.csv` – giełdowa cena srebra w zł za uncję (Swissquote × kurs NBP, z zapasowymi źródłami).
- `wykres_srebro.png` i `wykres_zloto.png` – wykresy, odświeżane po każdym pobraniu.

## Jak dodać monetę
Edytuj `produkty.yaml`: wklej adres strony produktu i nazwę. Tę samą monetę w obu sklepach nazwij tak samo.

## Ręczne uruchomienie
Zakładka **Actions → Codzienne ceny srebra → Run workflow**.
Lokalnie: `pip install -r requirements.txt && python pobierz_ceny.py && python pobierz_spot.py && python rysuj_wykres.py`.
