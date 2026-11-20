
"""
Uniwersalny generator rozwijanych menu akcji dla szablonów Django.

Umożliwia tworzenie menu „Więcej” bez ręcznego powtarzania kodu HTML.
Komponent może być wykorzystywany we wszystkich modułach aplikacji.

UŻYCIE W SZABLONIE
------------------
1. Załaduj bibliotekę tagów:

    {% load action_menu_tags %}

2. Wstaw menu, podając pary: tekst przycisku i nazwa URL:

    {% action_menu "Dodaj maciorę" "add_sow" "Lista sprzedaży" "sales_list" %}

3. Opcjonalnie zmień tytuł menu:

    {% action_menu "Dodaj maciorę" "add_sow" title="Akcje" %}

4. Możesz również przekazywać gotowe adresy URL:

    {% url 'edit_sow' sow.id as edit_url %}
    {% action_menu "Edytuj maciorę" edit_url %}

DZIAŁANIE
---------
- Każda para argumentów tworzy jeden element menu.
- Nazwy URL Django są rozwiązywane automatycznie przez reverse().
- Gotowe ścieżki i adresy HTTP(S) są przekazywane bez zmian.
- HTML generuje templates/components/action_menu.html.
- Wygląd zapewniają wspólne klasy CSS action-menu.
- Otwieranie i zamykanie po kliknięciu obsługuje HTML <details>.
- Zamykanie po kliknięciu poza menu lub Escape obsługuje app.js.

OGRANICZENIA
------------
Menu generuje linki nawigacyjne (GET).
Operacje modyfikujące dane, np. usuwanie, powinny korzystać
z formularzy POST, zabezpieczenia CSRF i odpowiednich uprawnień.

Tag nie weryfikuje uprawnień użytkownika do wskazanych widoków.
"""


from django import template
from django.urls import reverse


register = template.Library()


@register.inclusion_tag("components/action_menu.html")
def action_menu(*args, title="Więcej"):
    """
    Generuje rozwijane menu z dowolnej liczby linków.

    Args:
        *args:
            Argumenty pozycyjne przekazywane parami:
            (tekst_1, url_1, tekst_2, url_2, ...).

            URL może być nazwą ścieżki Django albo gotowym adresem.

        title (str):
            Tekst widoczny na przycisku rozwijającym menu.
            Domyślnie: "Więcej".

    Returns:
        dict:
            Słownik kontekstu przekazywany do komponentu HTML:
            - title: tekst przycisku menu,
            - items: lista słowników zawierających text i url.

    Raises:
        ValueError:
            Gdy liczba argumentów jest nieparzysta.

        NoReverseMatch:
            Gdy podana nazwa URL nie istnieje lub wymaga
            parametrów, których nie przekazano.

    Example:
        {% action_menu "Dodaj maciorę" "add_sow"
                       "Dodaj wiele zdarzeń" "bulk_sow_events" %}
    """

    if len(args) % 2 != 0:
        raise ValueError(
            "Podaj pary: tekst akcji i nazwa URL."
        )

    items = []

    for index in range(0, len(args), 2):
        text = args[index]
        target = str(args[index + 1])


        url = (
            target
            if target.startswith(("/", "#", "https://", "http://"))
            else reverse(target)
        )

        items.append({
            "text": text,
            "url": url,
        })

    return {
        "title": title,
        "items": items,
    }
