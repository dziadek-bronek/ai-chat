import re
import os
import sys

# Słownik z jednoznacznymi skrótami
DICTIONARY = {
    "L": "sympramol",
    "J": "obudzenie",
    "W": "wstanie",
    "S": "sól 1.8g w 250g wody",
    "M": "cytrynian magnezu 1.5g w 40g wody",
    "P": "cytrynian potasu 1.5g w 40g wody",
    "N": "żel z ugotowanego siemienia lnianego",
    "F": "kawa i 15g śmietanki 36%",
    "Z": "zakwas buraczany 130g",
    "R": "kreatyna",
    "G": "omega3",
    "K": "witamina K",
    "D": "witamina D",
    "C": "witamina C",
    "Q": "witamina B",
    "T": "olej mct c8 8g",
    "X": "deprexolet - mianseryna 10mg",
    "H": "melatonina 1mg",
    "V": "cwiczenia na drabince - podciagniecia i dipy",
    "B": "cynk selen kompleks witamin B"
}

# Znacznik enteru usuniętego z bloku &...& (do liczenia numerów linii)
JOINED = "\x00"

def warn(line_no, message, fragment):
    """Ostrzeżenia idą na stderr, więc nie trafiają do przekierowanego wyniku."""
    print(f"OSTRZEŻENIE linia {line_no}: {message}: {fragment.strip()[:80]!r}", file=sys.stderr)

def check_amps(text):
    """Wykrywa niesparowany znak & oraz średnik wewnątrz &...&."""
    for match in re.finditer(r'&[^&]*&', text):
        if ";" in match.group(0):
            line_no = text.count("\n", 0, match.start()) + 1
            warn(line_no, "średnik wewnątrz &...& (lub brakujący znak &)", match.group(0))

    if text.count("&") % 2:
        pos = text.rfind("&")
        line_no = text.count("\n", 0, pos) + 1
        warn(line_no, "nieparzysta liczba znaków & (sprawdź tę lub wcześniejsze linie)", text[pos:].split("\n")[0])

def clean_multiline_amps(text):
    """
    Znajduje tekst pomiędzy znakami & ... &, usuwa z niego entery
    i otaczające je białe znaki, zastępując je spacją.
    """
    def replace_match(match):
        # Pobieramy zawartość wraz ze znakami &
        content = match.group(0)
        # Usuwamy entery i białe znaki bezpośrednio do nich przylegające, zastępując spacją
        cleaned = re.sub(r'\s*\n\s*', ' ', content)
        return cleaned + JOINED * content.count('\n')

    # Wzorzec szuka tekstu zaczynającego się od & i kończącego się na &
    # Używamy flagi DOTALL, aby kropka pasowała też do znaków nowej linii
    return re.sub(r'&[^&]*&', replace_match, text, flags=re.DOTALL)

def decompress_diary_from_file(file_path):
    if not os.path.exists(file_path):
        print(f"Błąd: Nie znaleziono pliku '{file_path}'!")
        return

    output_lines = []

    with open(file_path, "r", encoding="utf-8") as file:
        raw_text = file.read()

    check_amps(raw_text)

    # KROK WSTĘPNY: Czyszczenie enterów pomiędzy znakami &
    processed_text = clean_multiline_amps(raw_text)

    # Analiza już bezpiecznego tekstu linia po linii
    next_line_no = 1
    for line in processed_text.splitlines():
        # Numer linii w pliku źródłowym, także po sklejeniu bloków &...&
        line_no = next_line_no
        next_line_no += 1 + line.count(JOINED)
        stripped = line.replace(JOINED, "").strip()

        # 1. Puste linie zachowujemy bez zmian
        if not stripped:
            output_lines.append("")
            continue

        # 2. Linie bez formatu godziny (komentarze, dni) przepisujemy dosłownie
        if not re.search(r'\(\d{2,4}\)', stripped):
            output_lines.append(stripped)
            continue

        # Godzina bez średnika (pomijamy nawiasy wewnątrz &...&)
        outside_amps = re.sub(r'&[^&]*&', '&&', stripped)
        for found in re.finditer(r'\(\s*\d{2,4}\s*\)(?!\s*;)', outside_amps):
            warn(line_no, "brak ';' po godzinie", outside_amps[:found.end()][-40:])

        # 3. Wyciąganie poszczególnych chunków z danej linii
        chunks = re.findall(r'[^;]+?\s*\(\s*\d{2,4}\s*\)\s*;', stripped)

        for chunk in chunks:
            match = re.match(r"([^;]+?)\s*\(\s*(\d{2,4})\s*\)\s*;", chunk.strip())
            if match:
                body, time = match.groups()
                body = body.strip()

                # Formatowanie czasu (np. "09" -> "09:00", "0730" -> "07:30")
                if len(time) == 2:
                    formatted_time = f"{time}:00"
                elif len(time) == 4:
                    formatted_time = f"{time[:2]}:{time[2:]}"
                else:
                    formatted_time = time
                    warn(line_no, "godzina 3-cyfrowa, użyj 2 lub 4 cyfr", chunk)

                # Przypadek A: Tekst wewnątrz apostrofów (&...&)
                if body.startswith("&") and body.endswith("&"):
                    content = body[1:-1].strip()
                    output_lines.append(f"[{formatted_time}] {content}")

                # Przypadek B: Wyłącznie wielkie litery (skróty)
                else:
                    if "&" in body:
                        warn(line_no, "niesparowany lub źle umieszczony znak &", chunk)
                    else:
                        # Nawiasy z godziną zgłasza już kontrola brakującego ';'
                        letters = re.sub(r'\(\s*\d{2,4}\s*\)|\s', '', body)
                        unknown = sorted(set(letters) - set(DICTIONARY))
                        if unknown:
                            warn(line_no, f"nieznane skróty {', '.join(unknown)}", chunk)

                    decoded_items = []
                    for char in body:
                        if char in DICTIONARY:
                            decoded_items.append(DICTIONARY[char])

                    if decoded_items:
                        content = ", ".join(decoded_items)
                        output_lines.append(f"[{formatted_time}] {content}")

    return "\n".join(output_lines)

# --- URUCHOMIENIE ---
INPUT_FILE = "blabla.txt"

result = decompress_diary_from_file(INPUT_FILE)
if result:
    print(result)

