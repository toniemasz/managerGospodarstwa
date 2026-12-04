# Dokumentacja testów i audyt pokrycia krytycznego

Aktualizacja: 2026-12-04.

## 1. Zweryfikowany stan

Sortowanie tabel i prezentacja porodu (2026-12-04): ograniczona weryfikacja
obejmuje 33 zaliczone przypadki, bez pełnego zestawu i bez połączenia z bazą.

- `common/tests/test_table_manager_browser.py`: 13 opcjonalnych przypadków
  Playwright/Chrome — kierunki sortowania, daty i godziny, liczby i ceny
  ujemne, polska kolacja, naturalne numery, puste wartości, sortowanie całego
  przefiltrowanego zbioru przed paginacją, niezależne kontrolki wielu tabel,
  zachowanie węzłów/zdarzeń/checkboxów, wyłączenie formularzy i brak wymuszania
  paginacji, mobile oraz klawiatura/focus. Render dashboardu sprawdzono w 60
  kombinacjach szerokości, motywu i gęstości oraz przy CSS zoom 200%;
- `sows/tests/unit/test_dashboard_template.py`: 5 wariantów daty porodu
  (karmiąca, jałowa, po inseminacji, prośna i brak daty) oraz kompilacja
  wszystkich 29 szablonów zawierających tabele;
- dodatkowo 12 istniejących testów `test_entities.py` i 2 kontrakty frontendu.

Testy przeglądarkowe są domyślnie pomijane. Wymagają opcjonalnie Playwright
oraz zainstalowanego Chrome, bez zmiany zależności aplikacji. Polecenie
ukierunkowane (URL wskazuje nieużywaną bazę; te testy nie wykonują SQL):

```bash
RUN_BROWSER_TESTS=1 \
TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:1/manager_sorting_test \
.venv/bin/pytest common/tests/test_table_manager_browser.py \
  sows/tests/unit/test_dashboard_template.py common/tests/test_frontend_contracts.py \
  sows/tests/unit/test_entities.py -q
```

Poniższe liczby pełnego zestawu pozostają historycznym wynikiem z listopada;
nie wykonano nowej pełnej kolekcji ani testów domen bazodanowych.

Regresja produkcyjnego logowania (2026-11-23): czysty eksport `0bfa7d0`
zwraca HTTP 200, a czysty `develop` (`d2128ec`) — HTTP 500 z wyjątkiem
brakującego `images/favicon.svg`. Po dołączeniu ikony ponownie HTTP 200.
Weryfikacja używa `DEBUG=False`, `TESTING=False`, produkcyjnego WhiteNoise
i tymczasowego `STATIC_ROOT`; dostęp do bazy jest dodatkowo blokowany.
Nowe dwa testy w `common/tests/test_production_login.py` obejmują renderowanie
logowania, dostępność zasobów, CSRF, przekierowanie HTTPS oraz zapis tracebacku
500 do stderr bez ujawniania wyjątku w odpowiedzi HTTP. Próba bez ikony
w czystym eksporcie potwierdza, że test faktycznie wykrywa regresję.
Wcześniejszy smoke z samym `override_settings(DEBUG=False)` pozostawiał
testowy storage i nie odtwarzał warunków produkcyjnych.

Korekta konfiguracji CI z 2026-11-20: runner testów przypięto do
`ubuntu-24.04`. Pokazany przebieg na Ubuntu 26.04 zatrzymał się w
`actions/setup-python`, przed instalacją zależności i pytest, z powodu braku
pakietu Python 3.12.7 dla tego systemu. Dostępność pakietu x64 dla 24.04
potwierdzono w oficjalnym `actions/python-versions/versions-manifest.json`.
Zweryfikowano YAML i zgodność pozostałej konfiguracji; nowy przebieg GitHub
Actions nie został uruchomiony. Wyniki poniżej dotyczą wcześniejszych testów
lokalnych, a nie potwierdzenia naprawionego CI.

Pełny zestaw został uruchomiony na lokalnym, odizolowanym PostgreSQL 16.6:

```text
629 passed — pełny przebieg końcowy, 132,08 s
52 passed — testy produkcyjnego logowania, nawigacji i widoków, 28,32 s
Django 6.0.5
pytest 9.0.3
pytest-django 4.12.0
```

Ostatni pełny przebieg wykonano na Pythonie 3.13.0 i izolowanym PostgreSQL 16.6,
z oboma adresami bazy jawnie skierowanymi na nowy, tymczasowy lokalny klaster.
Pełny zestaw uruchomiono bezpośrednio przez `.venv/bin/pytest -q`.
W poprzedniej weryfikacji, 2026-11-20, `test.sh` zatrzymano po 35 s bez
odpowiedzi Dockera, przed rozpoczęciem pytest.
Weryfikacja z 2026-11-05 używała Pythona 3.12.7 i PostgreSQL 17.6.
Nie łączono się z produkcyjną bazą. Weryfikacja odbyła się na macOS; Linux/Oracle
Cloud i rzeczywiste ustawienia produkcyjne nadal wymagają potwierdzenia w CI
oraz podczas osobnego audytu wdrożenia.

Zmiana panelu szczepień z 2026-11-20 dodaje 5 przypadków: pusty panel oraz
pominięcie/usunięcie dla jednej maciory w obu zakresach planu (ALL/SELECTED),
z kontrolą audytu i braku rejestracji pozostałych szczepień. Rozszerzono
istniejące testy jednego szczepienia i wielu grup o przycisk `type="button"`,
domyślnie zaznaczone checkboxy przypisane do wspólnego formularza, jedno
dołączenie skryptu i brak zapisów przy GET.

Jednorazowo wykonano lokalne testy Playwright/Chrome na fikcyjnych danych:
1 i 4 szczepienia, 3 grupy/terminy, pełny/pusty/częściowy wybór, ręczne zmiany,
wielokrotne przełączanie i brak POST przy zaznaczaniu. Sprawdzono anulowanie
i zatwierdzenie, pusty POST, zapis dokładnie 2 wybranych szczepień z różnych
grup (wraz z cyklami i audytem), podwójne kliknięcie potwierdzenia, pominięcie,
usunięcie dla maciory i zachowanie historii. Zaliczone również 60 wariantów
UI: 5 szerokości × light/dark/system-light/system-dark × 3 gęstości,
klawiatura/focus, długie polskie teksty, cel 44 px, brak globalnego overflow
i błędów konsoli. Bez JS checkboxy działają, a przełącznik jest ukryty.
Powiększenie sprawdzono przez CSS zoom 200% na desktopie; natywny zoom
przeglądarki, czytnik ekranu i realne urządzenia pozostają do ręcznej kontroli.
Nie dodano stałego runnera ani zależności Playwright do repozytorium.

Naprawa z 2026-11-05 usunęła 45 awarii: przywrócono kontrakt
`SowRepository.get_all_sows()` i klucz dashboardu `all_sows` oraz usunięto
z testu dostaw zależność od konkretnego numeru wersji `app.js`.
Zakres testów pozostał bez zmian. Najpierw zaliczono 240 testów macior i dostaw,
następnie pełne 622 przypadki w 126,23 s. Przejście testów nie rozstrzyga
pozostałych problemów wdrożeniowych wykrytych w audycie.

Ponadto:

- `python manage.py check` — bez błędów;
- `makemigrations --check --dry-run` — brak zmian modeli i migracji (polecenie należy
  wykonywać z jawnym, bezpiecznym `DATABASE_URL`; patrz `README.md` w tym
  katalogu);
- kolekcja pytest — 629 przypadków;
- błędy/warningi konsoli na ręcznie sprawdzonych ekranach — brak.

Nie wykonano pomiaru pokrycia linii ani gałęzi. `coverage.py` i `pytest-cov` nie
są obecnie zależnościami projektu, więc liczby testów nie wolno przedstawiać
jako procentu pokrycia kodu.

## 2. Liczba zebranych przypadków

| Moduł | Przypadki pytest | Główne poziomy |
| --- | ---: | --- |
| `common` | 30 | jednostki, formatowanie, HTTP/CSRF, kontrakty JS, smoke nawigacji, produkcyjne logowanie i logi 500 |
| `costs` | 19 | actions, formularze, widoki, idempotencja, izolacja, raporty, migracja |
| `farms` | 116 | ustawienia, cache, raporty, dashboardy, idempotencja, import/backup, UI HTML |
| `feed` | 191 | calculators, models, actions, FIFO, współbieżność, workflow, widoki, migracje |
| `sales` | 44 | modele, formularze, selectory, idempotencja, widoki, parser PDF, migracja |
| `sows` | 229 | domena, builder zdarzeń, actions, formularze, widoki, współbieżność, migracje |
| **Razem** | **629** | |

Parametryzacja powoduje, że liczba zebranych przypadków jest większa od liczby
funkcji `test_*`.

## 3. Lokalizacja testów

```text
common/tests/
costs/tests/
farms/tests/
feed/tests/unit/
feed/tests/integration/
feed/tests/test_*.py
sales/tests/
sows/tests/unit/
sows/tests/integration/
sows/tests/test_*.py
```

Katalogi `feed/tests/e2e/`, `sales/tests/e2e/` i `sows/tests/e2e/` zawierają
tylko puste `__init__.py`. Projekt ma opcjonalne testy wspólnego komponentu
tabel w Chrome, ale nie ma pełnych E2E procesów aplikacji.

## 4. Macierz procesów krytycznych

Legenda:

- **mocne** — bezpośrednie testy domeny, integracji i istotnych błędów;
- **częściowe** — główny przepływ jest chroniony, ale pozostaje ważna luka;
- **brak automatyzacji** — sprawdzane ręcznie albo wyłącznie pośrednio.

| Obszar | Ocena | Co jest chronione | Pozostałe ryzyko |
| --- | --- | --- | --- |
| FIFO surowców i ruchy magazynowe | mocne | kolejność FIFO, wiele dostaw, rebuild, rollback, stany i izolacja | konflikt różnych produkcji nadal wymaga scenariusza zależnego od kolejności |
| Zakończenie produkcji | mocne | atomowość, koszt, batch, podanie, błędy skutków ubocznych, farm scope i dwa równoległe zakończenia | pełny równoległy double-submit HTTP nie jest osobnym E2E; action chroni blokada |
| Cofnięcie i usuwanie produkcji | mocne | odwrócenie artefaktów, audyt, ochrona relacji, historyczny rebuild | brak testu równoległego cofnięcia z inną operacją |
| Receptury i wersje | mocne | snapshot, `custom_recipe_data`, 100%, przebudowa kosztów, migracje | formset mobilny sprawdzono ręcznie, bez runnera E2E w repo |
| Gotowa pasza i FIFO partii | mocne | partie, podanie, przywracanie, braki, izolacja i dwa współbieżne podania | monitorować warianty obejmujące wiele partii |
| Jednostki ceny | mocne | jedno pole/HTML, zł/kg i zł/t, granice, legacy payload i brak podwójnej konwersji | stary klucz `price_unit` pozostaje kontrolowaną zgodnością wejścia |
| Koszty | mocne | CRUD, koszt produkcji, izolacja, N+1, cache i powtórzony POST | edycja nie tworzy drugiego rekordu i nie wymaga tokenu create |
| Sprzedaż | mocne dla logiki | sumy, formset, duplikaty, izolacja, PDF, typ/sygnatura/10 MB i powtórzony POST | pełny upload w realnej przeglądarce pozostaje manualny |
| Statusy i zdarzenia macior | mocne | maszyna stanów, wspólny builder, actions, rollback, double-submit | pełny keyboard flow pozostaje manualny |
| Szczepienia | mocne | harmonogramy, cykle, duplikaty, wybór częściowy/wiele grup, pusty wybór, skip/exclude HTTP i audyt, historia, izolacja, query count; przełącznik zweryfikowany w Chrome | brak rzeczywistego równoległego zamknięcia cyklu i stałego runnera JS/E2E |
| Przeniesienia prosiąt | mocne | bilans, anulowanie, farm scope, query count i współbieżność | konflikt w przeglądarce pozostaje manualny |
| Upadki | mocne | typy, constraints, bilans, formularze i widoki | długie wartości wymagają kontroli wizualnej |
| Backup/restore i CSV | mocne dla integralności | round-trip, preview, atomowość, replace/add, limit uploadu i rozpakowanego ZIP | restore produkcyjny pozostaje operacją wysokiego ryzyka |
| Izolacja gospodarstw | mocne | testy formularzy, querysetów, widoków, raportów, eksportów i actions we wszystkich domenach | utrzymywać test przy każdym nowym endpointcie/polu relacyjnym |
| Audyt | częściowe/mocne | kluczowe CRUD, import/eksport, PDF, receptury, produkcja i zadania | nie ma jednej macierzy wymuszającej audyt dla każdej nowej operacji |
| Cache | mocne w objętych miejscach | key farm/version, hit, awaria backendu, invalidation on commit | testowy dummy cache ukrywa pomyłki poza testami z locmem |
| Wydajność ORM | częściowe | wybrane stabilne query counts: koszty, dostawy, szczepienia, prosięta | brak budżetów dla głównych dashboardów/list przy dużych danych |
| CSRF i metody HTTP | mocne dla macierzy | `enforce_csrf_checks=True` i 405 dla 11 destrukcyjnych endpointów | rozszerzać macierz wraz z nowymi zapisami |
| Podwójne wysłanie | mocne dla wskazanych create flows | transakcyjny token DB dla sprzedaży, kosztu, dostaw i masowych zdarzeń | stare integracje bez tokenu zachowują zgodność i nie mają tej warstwy |
| Responsywność | ręczna + smoke | 38 tras bez 500; pięć szerokości bez overflow; focus i główne akcje | brak repozytoryjnego runnera screenshot/E2E i realnego urządzenia |
| Dostępność | częściowe/mocne | semantyka, aria, focus formsetu, klawiatura zakładek, cele 44 px | brak axe, kontrastu automatycznego i zoom 200% |

## 5. Wniosek

629 testów chroni krytyczne luki wskazane w audycie: jednostkę ceny,
współbieżność produkcji i podań, double-submit, granice uploadów, metody HTTP i
CSRF. Smoke-test renderuje 38 głównych tras z `DEBUG=False`, w tym „Zużycie
paszy”, i zabezpiecza wykryty brak `{% load feed_format %}`.

Nie jest to obietnica stuprocentowego pokrycia wszystkich możliwych gałęzi.
Pozostają jawne bramki infrastruktury przeglądarkowej: axe, screenshoty, zoom
200%, realne urządzenia i pełne uploady E2E.

## 6. Dalsza mierzalność

1. Rozważyć `coverage.py`/`pytest-cov` i najpierw zapisać stan bazowy bez
   sztucznego progu.
2. Dodać runner Playwright/axe jako osobne zadanie infrastrukturalne, a potem
   scenariusze logowanie → zdarzenie, dostawa → produkcja → koszt/podanie,
   sprzedaż/PDF i backup preview bez zastosowania.
3. Dopiero po analizie luk ustalić próg dla kodu domenowego/actions, nie dla
   migracji i prostych template'ów.
4. Dodać stabilne budżety zapytań tylko dla ekranów, których koszt rzeczywiście
   zmierzono na większym zbiorze danych.

## 7. Uruchamianie testów

Pełny zestaw:

```bash
bash test.sh
```

Moduł:

```bash
bash test.sh feed
bash test.sh sows
bash test.sh sales
bash test.sh costs
bash test.sh farms
```

Jeżeli lokalny port `5432` jest zajęty, nie zatrzymuj obcej usługi. Uruchom
kontener testowy na wolnym porcie i wywołaj:

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5433/manager_ci \
.venv/bin/pytest --tb=short -ra
```

Przed testami potwierdź, że URL wskazuje wyłącznie bazę przeznaczoną do testów.

## 8. Testy wymagane zależnie od zmiany

| Zmiana | Minimalny zakres |
| --- | --- |
| model/constraint | test modelu + migracji + `makemigrations --check` |
| action zapisu | sukces, błąd, rollback, farm scope, audyt, double-submit |
| FIFO/produkcja | kalkulator + integracja PostgreSQL + rollback + współbieżność |
| selector/lista | filtr, pusty stan, farm scope, N+1 jeśli ryzyko jest realne |
| formularz | poprawne dane, każdy błąd, zachowanie danych, obca relacja |
| endpoint zapisu | auth, farm scope, metoda HTTP, CSRF, komunikat i redirect |
| import/upload | typ, rozmiar, uszkodzenie, duplikat, preview, atomowość |
| wspólny UI | desktop/mobile, klawiatura, focus, dark/system, zoom 200% |
| cache | hit, miss, błąd backendu, farm key, invalidation po commit/rollback |

Po zmianie zaktualizuj tę macierz i wpis w `CHANGELOG.md`.
