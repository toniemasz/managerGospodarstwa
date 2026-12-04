# Rejestr zmian struktury i bazy wiedzy

Wpisy są w kolejności od najnowszego. Ten plik nie zastępuje historii Git ani
changelogu produktu. Zapisuje zmiany wpływające na mapę projektu, źródła prawdy,
publiczne wejścia, krytyczne testy i wspólny UX.

## 2026-12-04 — data porodu i wspólne sortowanie tabel

- kolumna „Poród” listy macior korzysta z istniejącego
  `sow_lifecycle.Sow.last_farrowing_date` wyłącznie przy `LACTATING`;
  pozostałe statusy zachowują datę przewidywaną, obie daty mają podpis;
- rozszerzono `PaginationTable`, `enhanceDataTables()` i `ensureTableControls()`:
  sortowanie pełnego wyniku filtra przed paginacją, przenoszenie istniejących
  wierszy DOM, własność kontrolek i niezależny stan każdej tabeli;
- dodano typy oraz surowe klucze sortowania (ISO/unlocalize) w szablonach
  domen i raportów, wyłączono formularze o istotnej kolejności, zachowano
  tabele bez paginacji i domyślną kolejność do pierwszego wyboru;
- wspólny CSS wykorzystuje tokeny motywów; nagłówki mają przyciski,
  `aria-sort` i strzałki, mobile ma wybór kolumny oraz kierunku;
- dodano opcjonalne testy Playwright/Chrome i testy prezentacji szablonu,
  uzupełniono mapę projektu, macierz testów oraz audyt UX.

Weryfikacja: 33 ukierunkowane testy zaliczone bez SQL, w tym 13 przypadków
przeglądarkowych, 60 kombinacji szerokości/motywu/gęstości dashboardu i
CSS zoom 200%; kompilacja wszystkich 29 szablonów tabel, składnia JS i
`git diff --check`. Pełnego zestawu nie uruchamiano zgodnie z poleceniem.
Testy przeglądarkowe korzystają z syntetycznych danych i lokalnych zasobów;
pełnych procesów HTTP, natywnego zoomu i fizycznego telefonu nie sprawdzano.

Brak zmian modeli, migracji, zapisów domenowych, FIFO i kosztów.
Praca na `develop`, bez `git add`, commitów, pushy i zmian na GitHubie.

## 2026-11-23 — HTTP 500 na produkcyjnym logowaniu

- dołączono do Git istniejący `static/images/favicon.svg`, wymagany przez
  `base.html`; lokalny nieśledzony plik maskował błąd czystego checkoutu;
- ustawienia logowania wysyłają błędy `django.request` z tracebackiem na
  stderr przy `DEBUG=False`, bez zmiany odpowiedzi dla użytkownika;
- dodano dwa testy produkcyjnego logowania w osobnym procesie, z prawdziwym
  storage WhiteNoise, `collectstatic` i zablokowanym dostępem do bazy;
- odtworzono 200 na `0bfa7d0`, 500 na `d2128ec` i 200 po poprawce;
  test regresyjny celowo bez ikony wykrywa błąd;
- uzupełniono dokumentację źródeł statycznych oraz diagnostyki wdrożenia.

Weryfikacja: 52 testy logowania/nawigacji/widoków oraz pełne 629 testów
(132,08 s) na izolowanym PostgreSQL 16.6 i Pythonie 3.13.0. Kontrole Django,
brakujących migracji, składni Python i `git diff --check` bez błędów.
Nie uruchamiano CI ani testów na Oracle/Linux.

Nie zmieniono modeli, migracji, uwierzytelniania ani harmonogramów.
Skrypt rollbacku istnieje tylko na Oracle i nie został dostarczony — jego
bezpieczeństwa nie potwierdzono. Nie wykonywano operacji na produkcji,
restartu, wdrożenia, commita ani pusha.

## 2026-11-20 — zgodność runnera CI z Pythonem 3.12.7

- `.github/workflows/tests.yml`: przypięto `ubuntu-24.04` zamiast
  `ubuntu-latest`; Python 3.12.7 nie ma pakietu dla Ubuntu 26.04, na którym
  pokazany przebieg zatrzymał się jeszcze przed testami;
- zachowano wersję Pythona, izolowany PostgreSQL 17, kroki i wyzwalacze;
- zaktualizowano mapę projektu i opis weryfikacji CI.

Weryfikacja: oficjalny manifest GitHub potwierdza Python 3.12.7/linux/24.04/x64;
kontrola YAML, zgodności z `runtime.txt`, skryptów Bash oraz `git diff --check`.
Nie uruchomiono zdalnego CI ani ponownie pytest przy tej zmianie samego runnera.
Nie wykonano commita, pusha ani wdrożenia.

## 2026-11-20 — zaznaczanie wszystkich szczepień w panelu

- `templates/sows/bulk_vaccinate.html`: jeden przycisk `type="button"` nad
  wszystkimi grupami, z istniejącymi stylami; ukryty do inicjalizacji JS;
- `static/js/pages/bulk-vaccinate.js`: przełączanie wszystkich checkboxów
  przypisanych do formularza, aktualizacja tekstu po zmianie ręcznej oraz
  `pageshow`; brak wysyłania formularza, zapisu lub pamiętania wyboru;
- `sows/tests/integration/test_views.py`: kontrakt HTML, domyślne zaznaczenie
  w wielu grupach, pusty panel oraz skip/exclude HTTP w obu zakresach planu,
  z kontrolą audytu i braku rejestracji innych szczepień;
- zaktualizowano mapę projektu, pokrycie testami i audyt UX.

Backend, URL-e, modele, migracje, harmonogramy i zasady audytu pozostają bez
zmian. Zapis nadal odbywa się przez dotychczasowy formularz i potwierdzenie.

Weryfikacja:

- `pytest sows -q`: 229 zaliczonych; pełny `pytest -q`: 627 zaliczonych
  w 129,29 s na Pythonie 3.13.0 i tymczasowym PostgreSQL 16.6;
- `test.sh`: Docker nie odpowiedział, przerwano przed pytest po 35 s;
  zamiast niego użyto osobnego lokalnego klastra, z jawnymi adresami obu baz;
- `manage.py check`, `makemigrations --check --dry-run`, składnia Python/JS
  i `git diff --check`: bez błędów;
- lokalne Playwright/Chrome: przełączanie, wybór częściowy, 3 grupy/terminy,
  pusty wybór/panel, brak POST przy zaznaczaniu, zapis tylko 2 wybranych
  pozycji z audytem, double-click, anulowanie, skip/exclude i zachowanie historii;
- 60 kombinacji szerokości, motywów i gęstości, klawiatura/focus, długie nazwy,
  brak overflow i błędów konsoli; kontrola CSS zoom 200% na desktopie.

Ograniczenia: brak stałego runnera Playwright w repo, natywnego zoomu 200%,
czytnika ekranu i testu fizycznych urządzeń. Nie używano bazy produkcyjnej.
Nie wykonano commita, pusha ani wdrożenia.

## 2026-11-05 — naprawa regresji interfejsu odczytu macior

Zakres:

- przywrócono publiczne `SowRepository.get_all_sows()` używane przez formularze,
  harmonogramy i istniejące zależności testowe; odczyt nadal ogranicza dane
  do aktywnych macior bieżącego gospodarstwa;
- zachowano `get_all_active_sows()` jako alias tego samego odczytu;
- dashboard ponownie przekazuje `all_sows` do szablonu listy, zachowując również
  nowszy klucz `active_sows`;
- test formularza dostaw sprawdza obecność skryptu `app.js`, bez wiązania
  poprawnego działania formularza z konkretnym numerem wersji zasobu.

Dokumentacja: zaktualizowano kontrakty w `PROJECT_STRUCTURE.md` oraz wynik
weryfikacji w `TEST_COVERAGE.md`.

Migracje: brak. Nie zmieniono modeli, reguł statusów, FIFO ani zapisów domenowych.

Weryfikacja:

- testy `sows` i formsetu dostaw: 240 zaliczonych;
- pełny `pytest`: 622 zaliczone w 126,23 s;
- `manage.py check`: bez błędów;
- lokalny HTTP: 35 aktywnych macior w bazie i 35 wierszy listy, formularz planu
  szczepień ponownie zwraca 200;
- Chrome, lista macior: 360/720/900/1024/1440 px, light/dark/system (ciemny
  system), compact/standard/comfortable — 45 wariantów bez globalnego overflow
  i wyjątków JavaScript; nie sprawdzano zoomu 200% ani rzeczywistego telefonu.

Testy wykonywano na izolowanym PostgreSQL 17.6 i Pythonie 3.12.7.
Nie łączono się z produkcyjną bazą i nie wykonywano wdrożenia.

## 2026-10-14 — wdrożenie audytu architektury, testów i UX

Zakres:

- naprawiono podwójną jednostkę ceny i rozdzielono mixiny masy/ceny;
- usunięto nieużywany równoległy dashboard i symbole bez odwołań, zachowując
  publiczne aliasy zgodności oraz wszystkie funkcjonalności użytkowe;
- uproszczono sprzedaż do selectorów + actions, dodano jeden builder szczegółów
  zdarzeń oraz wspólne formatowanie liczb;
- dodano wspólny `FormsetController`, komponenty receptury/produkcji, dialog
  potwierdzenia i wspólną bazę mobilnych kart formularzy;
- uporządkowano sprzedaż, śrutowanie, centralę, ustawienia, podnawigację,
  powiadomienia, cele dotykowe, safe area, błędy formularzy i favicon;
- dodano transakcyjną ochronę double-submit opartą o
  `FormSubmissionModel` dla sprzedaży, kosztów, dostaw i masowych zdarzeń;
- destrukcyjne wejścia zostały ograniczone do POST i sprawdzone z CSRF;
- naprawiono 500 w „Zużyciu paszy” przez załadowanie `feed_format`;
- ręczna kontrola wykryła i naprawiła niepoprawne klonowanie `<tr>` przez
  tymczasowy `<div>`; formsety klonują teraz natywny `template.content`.

Dokumentacja zaktualizowana:

- `PROJECT_STRUCTURE.md`: nowe źródła prawdy, model idempotencji, selectory,
  builder zdarzeń i wspólne elementy frontendu;
- `TEST_COVERAGE.md`: 622 testy, uzupełniona macierz krytyczna i smoke 38 tras;
- `UX_AUDIT.md`: status wdrożenia i wynik ponownej kontroli responsywności;
- `DUPLICATION_AND_DEAD_CODE_AUDIT.md`: wszystkie decyzje i statusy wykonania.

Migracje:

- `farms/0016_formsubmissionmodel.py` — jednorazowe tokeny krytycznych
  formularzy z unikalnością per gospodarstwo, użytkownik, zakres i token.

Testy i ręczna weryfikacja:

- pełny `pytest`: 622 przypadki na PostgreSQL 17.6;
- `manage.py check` i `makemigrations --check --dry-run`: bez problemów;
- Python compile, `node --check` i `git diff --check`: bez problemów;
- 38 głównych tras z `DEBUG=False`: bez 500;
- 360/720/900/1024/1440 px: brak globalnego overflow na ekranach kluczowych;
- light/dark/system, compact/comfortable, cele dotykowe, focus formsetów,
  klawiatura zakładek ustawień i konsola: sprawdzone bez błędów.

Ryzyka lub zgodność wsteczna:

- stare wejścia `SaleFormService`, `SaleRepository` i legacy `price_unit`
  pozostają adapterami zgodności, ale kod produkcyjny używa nowych źródeł;
- repozytorium nadal nie ma automatycznego runnera Playwright/axe; zoom 200%,
  kontrast i realne urządzenia pozostają ręczną bramką wydania;
- idempotencja nowych formularzy wymaga migracji `farms.0016`; stare klienty
  bez tokenu zachowują dotychczasowe zachowanie.

## 2026-10-08 — audyt duplikacji, martwego kodu i wspólnego UX

Zakres:

- dodano `DUPLICATION_AND_DEAD_CODE_AUDIT.md` z priorytetami, dowodami,
  proponowanymi wzorcami, testami akceptacyjnymi i etapami wdrożenia;
- wykryto nakładające się mechanizmy jednostki ceny, które na ekranie dostawy
  gotowej paszy renderują dwa pola i mogą wykonać podwójne przeliczenie;
- opisano kandydatów do usunięcia, nadmiarowe warstwy sprzedaży, równoległy
  stary dashboard oraz powtórzenia w formsetach, template'ach i CSS;
- uzupełniono `TEST_COVERAGE.md` o potwierdzoną lukę regresyjną jednostki ceny;
- dodano raport do indeksu w `README.md`, `docs/assistant/README.md` i
  `AGENTS.md`.

Zachowanie aplikacji: bez zmian; rekomendacje oczekują na akceptację.

Migracje: brak.

Testy i ręczna weryfikacja:

- bazą pozostaje pełny wynik 585 przechodzących testów na PostgreSQL 17.6;
- lokalnie odtworzono podwójne pole jednostki ceny i podwójne przeliczenie;
- kod aplikacji nie został zmieniony, dlatego pełnego zestawu nie uruchamiano
  ponownie dla samej dokumentacji.

Ryzyka lub zgodność wsteczna:

- znaleziony przypadek DRY-01/P0 pozostaje aktywny do czasu zaakceptowania i
  wdrożenia osobnej poprawki;
- lista martwego kodu wymaga ponownego sprawdzenia dynamicznych odwołań przed
  każdym usunięciem.

## 2026-10-07 — utworzenie trwałej bazy wiedzy

Zakres:

- dodano `docs/assistant/README.md` z kolejnością czytania i obowiązkiem
  aktualizacji dokumentacji;
- dodano `PROJECT_STRUCTURE.md` z mapą modułów, modeli, URL-i, zależności i
  krytycznych przepływów;
- dodano `TEST_COVERAGE.md` z wynikiem 585 testów, macierzą krytycznego pokrycia
  i priorytetami uzupełnień;
- dodano `UX_AUDIT.md` z ręcznym audytem aplikacji i listą rekomendacji;
- zaktualizowano `AGENTS.md` i `README.md`, aby kolejne zadania zaczynały od tej
  bazy zamiast od ponownej analizy całego repozytorium;
- skorygowano nieaktualne fragmenty `docs/architecture.md`: automatyczne podanie
  po produkcji, brak publicznego wymuszania braków, modele `sows` i format
  backupu v6.

Zachowanie aplikacji: bez zmian.

Weryfikacja:

- 585 testów przeszło na PostgreSQL 17.6;
- Django system check bez błędów;
- brak nowych migracji;
- ręczny audyt UI dla reprezentatywnych ekranów desktop/mobile;
- brak błędów i ostrzeżeń konsoli na sprawdzonych ekranach.

## Szablon następnego wpisu

```text
## RRRR-MM-DD — krótka nazwa

Zakres:
- dodano/usunięto/przeniesiono ...
- zmieniono źródło prawdy/przepływ/URL/model/komponent ...

Dokumentacja zaktualizowana:
- PROJECT_STRUCTURE.md: ...
- TEST_COVERAGE.md: ...
- UX_AUDIT.md: ...

Migracje:
- brak / lista

Testy i ręczna weryfikacja:
- ...

Ryzyka lub zgodność wsteczna:
- ...
```
