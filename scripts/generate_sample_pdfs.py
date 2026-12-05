"""Pure-Python (stdlib-only) PDF 1.4 generator for realistic Polish sample business PDFs.

Generates valid PDF 1.4 files with standard Type1 Helvetica fonts, WinAnsi + Polish
/Differences encoding, and a complete /ToUnicode CMap so pypdf and PDF viewers extract
exact Polish Unicode text page-by-page.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

# CP1250 byte codes for Polish diacritics and typographic punctuation.
_CP1250_EXTENDED: dict[str, tuple[int, str]] = {
    "€": (0x80, "Euro"),
    "„": (0x84, "quotedblbase"),
    "Ś": (0x8C, "Sacute"),
    "Ź": (0x8F, "Zacute"),
    "”": (0x94, "quotedblright"),
    "•": (0x95, "bullet"),
    "–": (0x96, "endash"),
    "—": (0x97, "emdash"),
    "ś": (0x9C, "sacute"),
    "ź": (0x9F, "zacute"),
    "Ł": (0xA3, "Lslash"),
    "Ą": (0xA5, "Aogonek"),
    "§": (0xA7, "section"),
    "Ż": (0xAF, "Zdotaccent"),
    "ł": (0xB3, "lslash"),
    "ą": (0xB9, "aogonek"),
    "ż": (0xBF, "zdotaccent"),
    "Ć": (0xC6, "Cacute"),
    "Ę": (0xCA, "Eogonek"),
    "Ń": (0xD1, "Nacute"),
    "Ó": (0xD3, "Oacute"),
    "ć": (0xE6, "cacute"),
    "ę": (0xEA, "eogonek"),
    "ń": (0xF1, "nacute"),
    "ó": (0xF3, "oacute"),
}

_FALLBACK_ASCII = {
    "„": '"',
    "”": '"',
    "’": "'",
    "‘": "'",
    "…": "...",
    "\u00a0": " ",
}


@dataclass(frozen=True)
class PageBlock:
    """Single styled block on a PDF page."""

    text: str
    kind: str = "body"  # "title" | "subtitle" | "heading" | "body" | "bullet"


def _encode_pdf_literal(text: str) -> str:
    """Encode Unicode text into a 7-bit ASCII PDF literal string using octal escapes for >0x7F."""
    out: list[str] = ["("]
    for ch in text:
        code = ord(ch)
        if ch in ("\\", "(", ")"):
            out.append("\\" + ch)
        elif 0x20 <= code <= 0x7E:
            out.append(ch)
        elif ch in _CP1250_EXTENDED:
            byte_val = _CP1250_EXTENDED[ch][0]
            out.append(f"\\{byte_val:03o}")
        elif ch in _FALLBACK_ASCII:
            for repl in _FALLBACK_ASCII[ch]:
                if repl in ("\\", "(", ")"):
                    out.append("\\" + repl)
                else:
                    out.append(repl)
        else:
            out.append("?")
    out.append(")")
    return "".join(out)


def _build_tounicode_cmap() -> bytes:
    """Build a standard PDF ToUnicode CMap mapping 0x20-0x7E and Polish CP1250 bytes to UTF-16BE."""
    entries = sorted(_CP1250_EXTENDED.items(), key=lambda kv: kv[1][0])
    bfchar_lines = "\n".join(
        f"<{byte_val:02X}> <{ord(char):04X}>"
        for char, (byte_val, _glyph) in entries
    )
    cmap = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\n"
        "begincmap\n"
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /Adobe-Identity-UCS def\n"
        "/CMapType 2 def\n"
        "1 begincodespacerange\n"
        "<00> <FF>\n"
        "endcodespacerange\n"
        "1 beginbfrange\n"
        "<20> <7E> <0020>\n"
        "endbfrange\n"
        f"{len(entries)} beginbfchar\n"
        f"{bfchar_lines}\n"
        "endbfchar\n"
        "endcmap\n"
        "CMapName currentdict /CMap defineresource pop\n"
        "end\n"
        "end\n"
    )
    return cmap.encode("ascii")


def _build_encoding_dict() -> bytes:
    """Build a WinAnsiEncoding override dictionary with Polish glyph names."""
    diffs = (
        "140 /Sacute 143 /Zacute 156 /sacute 159 /zacute "
        "163 /Lslash 165 /Aogonek 175 /Zdotaccent 179 /lslash "
        "185 /aogonek 191 /zdotaccent 198 /Cacute 202 /Eogonek "
        "209 /Nacute 230 /cacute 234 /eogonek 241 /nacute"
    )
    return (
        f"<< /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [ {diffs} ] >>"
    ).encode("ascii")


def _build_page_stream(
    blocks: Sequence[PageBlock],
    doc_header: str,
    page_number: int,
    total_pages: int,
) -> bytes:
    """Render structured text blocks onto an A4 PDF page content stream."""
    commands: list[str] = []

    # Subtle top accent bar & footer divider rule.
    commands.append("0.18 0.27 0.52 RG 1.2 w 50 808 m 545 808 l S")
    commands.append("0.82 0.85 0.90 RG 0.6 w 50 54 m 545 54 l S")

    # Running header.
    commands.append("BT")
    commands.append("0.35 0.40 0.48 rg")
    commands.append("/F1 8.5 Tf")
    commands.append(f"1 0 0 1 50 816 Tm {_encode_pdf_literal(doc_header)} Tj")
    commands.append("ET")

    # Main page body.
    y = 782.0
    left_x = 50.0
    commands.append("BT")
    commands.append("0.10 0.12 0.18 rg")

    for block in blocks:
        if block.kind == "title":
            font, size, wrap_width, line_h, gap_before, gap_after = ("F2", 15.5, 56, 20.0, 0.0, 6.0)
            indent = 0.0
        elif block.kind == "subtitle":
            font, size, wrap_width, line_h, gap_before, gap_after = ("F1", 10.0, 84, 14.0, 0.0, 12.0)
            indent = 0.0
        elif block.kind == "heading":
            font, size, wrap_width, line_h, gap_before, gap_after = ("F2", 12.0, 70, 16.5, 10.0, 4.0)
            indent = 0.0
        elif block.kind == "bullet":
            font, size, wrap_width, line_h, gap_before, gap_after = ("F1", 10.0, 80, 14.5, 1.5, 3.0)
            indent = 10.0
        else:
            font, size, wrap_width, line_h, gap_before, gap_after = ("F1", 10.0, 84, 14.5, 1.5, 5.0)
            indent = 0.0

        y -= gap_before
        if block.kind == "bullet":
            wrapped = textwrap.wrap(
                block.text,
                width=wrap_width,
                initial_indent="• ",
                subsequent_indent="  ",
                break_long_words=False,
                break_on_hyphens=False,
            )
        else:
            wrapped = textwrap.wrap(
                block.text,
                width=wrap_width,
                break_long_words=False,
                break_on_hyphens=False,
            )

        if not wrapped:
            wrapped = [""]

        commands.append(f"/{font} {size:.1f} Tf")
        for line in wrapped:
            if y < 68.0:
                break
            commands.append(f"1 0 0 1 {left_x + indent:.1f} {y:.1f} Tm {_encode_pdf_literal(line)} Tj")
            y -= line_h
        y -= gap_after

    commands.append("ET")

    # Running footer with exact page numbering.
    footer_text = f"Strona {page_number} z {total_pages} | Dokument demonstracyjny RAG PDF Assistant"
    commands.append("BT")
    commands.append("0.40 0.45 0.52 rg")
    commands.append("/F1 8.5 Tf")
    commands.append(f"1 0 0 1 50 38 Tm {_encode_pdf_literal(footer_text)} Tj")
    commands.append("ET")

    return ("\n".join(commands) + "\n").encode("ascii")


def write_pdf(
    output_path: Path,
    title: str,
    author: str,
    doc_header: str,
    pages: Sequence[Sequence[PageBlock]],
) -> None:
    """Serialize a multi-page PDF 1.4 document to disk."""
    total_pages = len(pages)
    if total_pages == 0:
        raise ValueError("PDF must contain at least one page.")

    objects: dict[int, bytes] = {}

    # Fixed object numbers:
    # 1: Catalog, 2: Info, 3: Pages, 4: Encoding, 5: ToUnicode CMap, 6: Font F1, 7: Font F2
    cmap_bytes = _build_tounicode_cmap()
    objects[4] = _build_encoding_dict()
    objects[5] = (
        f"<< /Length {len(cmap_bytes)} >>\nstream\n".encode("ascii")
        + cmap_bytes
        + b"endstream"
    )
    objects[6] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding 4 0 R /ToUnicode 5 0 R >>"
    )
    objects[7] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
        b"/Encoding 4 0 R /ToUnicode 5 0 R >>"
    )

    page_obj_ids: list[int] = []
    next_id = 8
    for page_num, page_blocks in enumerate(pages, start=1):
        content_id = next_id
        page_id = next_id + 1
        next_id += 2

        stream_bytes = _build_page_stream(
            blocks=page_blocks,
            doc_header=doc_header,
            page_number=page_num,
            total_pages=total_pages,
        )
        objects[content_id] = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"endstream"
        )
        objects[page_id] = (
            f"<< /Type /Page /Parent 3 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 6 0 R /F2 7 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        page_obj_ids.append(page_id)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects[3] = f"<< /Type /Pages /Kids [ {kids_str} ] /Count {total_pages} >>".encode("ascii")
    objects[2] = (
        f"<< /Title {_encode_pdf_literal(title)} "
        f"/Author {_encode_pdf_literal(author)} "
        f"/Producer (RAG PDF Assistant Pure-Python Generator) >>"
    ).encode("ascii")
    objects[1] = b"<< /Type /Catalog /Pages 3 0 R >>"

    # Assemble PDF with exact byte offsets in xref table.
    buf = bytearray()
    buf.extend(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    max_obj_id = max(objects.keys())
    offsets: dict[int, int] = {}

    for obj_id in range(1, max_obj_id + 1):
        offsets[obj_id] = len(buf)
        buf.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.extend(objects[obj_id])
        buf.extend(b"\nendobj\n")

    xref_offset = len(buf)
    buf.extend(f"xref\n0 {max_obj_id + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for obj_id in range(1, max_obj_id + 1):
        buf.extend(f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {max_obj_id + 1} /Root 1 0 R /Info 2 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(bytes(buf))


def build_cennik_pages() -> list[list[PageBlock]]:
    """Return the 3-page Polish IT services price list content."""
    page_1 = [
        PageBlock("Cennik Usług IT i Wsparcia Chmurowego 2026", "title"),
        PageBlock(
            "NovaCloud Solutions Sp. z o.o. | Dokument ofertowy nr NC-2026-PL | Obowiązuje od 01.01.2026",
            "subtitle",
        ),
        PageBlock("1. Pakiety abonamentowe opieki IT i SLA", "heading"),
        PageBlock(
            "Poniższe pakiety obejmują stały nadzór nad infrastrukturą serwerową, chmurową oraz "
            "stanowiskami użytkowników, z gwarantowanymi czasami reakcji SLA:",
            "body",
        ),
        PageBlock(
            "Pakiet Starter – cena: 2 900 PLN netto / miesiąc. Przeznaczony dla firm do 25 użytkowników. "
            "Obejmuje monitoring infrastruktury 8x5, gwarantowany czas reakcji SLA do 8 godzin roboczych, "
            "10 godzin prac administracyjnych w miesiącu oraz codzienny backup z retencją 14 dni.",
            "bullet",
        ),
        PageBlock(
            "Pakiet Business – cena: 6 500 PLN netto / miesiąc. Przeznaczony dla firm od 25 do 150 "
            "użytkowników. Obejmuje monitoring 24/7, gwarantowany czas reakcji SLA do 2 godzin dla "
            "incydentów krytycznych (P1) oraz 4 godzin dla incydentów wysokich (P2), 30 godzin prac "
            "administracyjnych miesięcznie, backup z retencją 30 dni oraz dedykowanego opiekuna klienta.",
            "bullet",
        ),
        PageBlock(
            "Pakiet Enterprise – cena: 14 900 PLN netto / miesiąc. Przeznaczony dla organizacji powyżej "
            "150 użytkowników i systemów o krytycznym znaczeniu biznesowym. Obejmuje monitoring 24/7/365, "
            "gwarantowany czas reakcji SLA: 15 minut dla awarii krytycznych (P1) oraz 1 godzina dla "
            "zgłoszeń P2, gwarantowaną dostępność usług na poziomie 99,95% w skali roku, 80 godzin prac "
            "inżynierskich, nielimitowane konsultacje architektoniczne oraz replikację geo-redundancyjną "
            "z retencją kopii zapasowych przez 90 dni.",
            "bullet",
        ),
        PageBlock("2. Podsumowanie czasów reakcji SLA", "heading"),
        PageBlock(
            "Starter: SLA 8 godzin roboczych (monitoring 8x5). Business: SLA 2 godziny P1 / 4 godziny P2 "
            "(monitoring 24/7). Enterprise: SLA 15 minut P1 / 1 godzina P2, dostępność 99,95% (24/7/365).",
            "body",
        ),
    ]

    page_2 = [
        PageBlock("3. Migracja do chmury (AWS, Azure, GCP) i audyty", "heading"),
        PageBlock(
            "Realizujemy kompleksowe migracje środowisk on-premise do chmury publicznej oraz hybrydowej "
            "z wykorzystaniem podejścia Infrastructure as Code (Terraform, Docker, Kubernetes):",
            "body",
        ),
        PageBlock(
            "Audyt gotowości chmurowej (Cloud Readiness Assessment): 8 500 PLN netto. Czas realizacji "
            "wynosi 5 dni roboczych i kończy się raportem kosztów TCO oraz mapą migracji.",
            "bullet",
        ),
        PageBlock(
            "Migracja środowiska małego (do 10 serwerów lub baz danych): 18 000 PLN netto. Obejmuje "
            "konfigurację sieci VPC, polityk IAM, backupu automatycznego oraz testów przełączenia.",
            "bullet",
        ),
        PageBlock(
            "Migracja środowiska średniego (11–40 serwerów, wdrożenie CI/CD oraz IaC): 42 000 PLN netto.",
            "bullet",
        ),
        PageBlock(
            "Migracja Enterprise (powyżej 40 serwerów, architektura High Availability / Disaster Recovery): "
            "wycena indywidualna rozpoczynająca się od 75 000 PLN netto.",
            "bullet",
        ),
        PageBlock("4. Stawki godzinowe za prace dodatkowe (Time & Materials)", "heading"),
        PageBlock(
            "Prace wykraczające poza limit godzin w pakiecie abonamentowym rozliczane są według stawek:",
            "body",
        ),
        PageBlock("Inżynier DevOps / Cloud Architect: 320 PLN netto za godzinę.", "bullet"),
        PageBlock("Specjalista ds. Cyberbezpieczeństwa (SOC / testy penetracyjne): 380 PLN netto za godzinę.", "bullet"),
        PageBlock("Programista Python / AI / wdrożenia RAG: 350 PLN netto za godzinę.", "bullet"),
        PageBlock(
            "Prace realizowane w trybie pilnym poza standardowymi godzinami roboczymi (noc, weekendy, "
            "święta): obowiązuje mnożnik 1,5x stawki bazowej.",
            "bullet",
        ),
    ]

    page_3 = [
        PageBlock("5. Rabaty handlowe i zniżki", "heading"),
        PageBlock(
            "Rabat przy płatności rocznej: Klienci wybierający płatność roczną z góry otrzymują stały "
            "rabat w wysokości 15% od cen katalogowych wszystkich pakietów abonamentowych (Starter, "
            "Business oraz Enterprise). Przykładowo dla pakietu Enterprise cena po 15% rabacie rocznym "
            "wynosi 12 665 PLN netto miesięcznie.",
            "bullet",
        ),
        PageBlock(
            "Rabat wieloletni: Podpisanie umowy na okres 24 miesięcy uprawnia dodatkowo do 5% zniżki na "
            "wszystkie projekty migracji do chmury oraz audyty bezpieczeństwa.",
            "bullet",
        ),
        PageBlock(
            "Program dla organizacji non-profit i uczelni: dodatkowy upust 10% po weryfikacji statusu.",
            "bullet",
        ),
        PageBlock("6. Warunki płatności, podatek VAT i fakturowanie", "heading"),
        PageBlock(
            "Podatek VAT: Wszystkie ceny wskazane w niniejszym cenniku są kwotami netto wyrażonymi w PLN. "
            "Do każdej pozycji doliczany jest podatek od towarów i usług VAT w wysokości 23%.",
            "bullet",
        ),
        PageBlock(
            "Termin płatności: Standardowy termin płatności faktur wynosi 14 dni kalendarzowych od daty "
            "wystawienia faktury VAT. Płatność realizowana jest przelewem bankowym na rachunek wskazany "
            "na fakturze.",
            "bullet",
        ),
        PageBlock(
            "Faktury abonamentowe wystawiane są z góry do 5. dnia roboczego każdego okresu rozliczeniowego "
            "i dostarczane w formie elektronicznej (e-faktura PDF oraz KSeF).",
            "bullet",
        ),
        PageBlock("7. Okres obowiązywania i wypowiedzenie umowy", "heading"),
        PageBlock(
            "Umowy abonamentowe na czas nieokreślony można wypowiedzieć z zachowaniem 1-miesięcznego "
            "okresu wypowiedzenia ze skutkiem na koniec miesiąca kalendarzowego. Cennik obowiązuje od "
            "1 stycznia 2026 r. do 31 grudnia 2026 r.",
            "body",
        ),
    ]

    return [page_1, page_2, page_3]


def build_regulamin_pages() -> list[list[PageBlock]]:
    """Return the 4-page Polish company policies & procedures content."""
    page_1 = [
        PageBlock("Regulamin i Procedury Firmowe 2026", "title"),
        PageBlock(
            "NovaCloud Solutions Sp. z o.o. | Polityka pracy zdalnej, bezpieczeństwa, rozliczeń i wsparcia",
            "subtitle",
        ),
        PageBlock("1. Zasady pracy zdalnej i hybrydowej", "heading"),
        PageBlock(
            "W firmie obowiązuje hybrydowy model organizacji pracy, łączący elastyczność pracy z domu "
            "z bezpośrednią współpracą zespołową w biurze:",
            "body",
        ),
        PageBlock(
            "Limit pracy zdalnej: Pracownicy mogą wykonywać pracę zdalną do 3 dni w tygodniu (domyślnie "
            "wtorek, środa i czwartek lub inne dni uzgodnione z bezpośrednim przełożonym). Minimum 2 dni "
            "w tygodniu realizowane są stacjonarnie w siedzibie firmy.",
            "bullet",
        ),
        PageBlock(
            "Okazjonalna praca zdalna: Niezależnie od modelu hybrydowego każdemu pracownikowi przysługuje "
            "do 24 dni okazjonalnej pracy zdalnej w roku kalendarzowym (zgodnie z Kodeksem pracy).",
            "bullet",
        ),
        PageBlock(
            "Godziny pracy i core hours: Obowiązuje elastyczny czas rozpoczęcia pracy między 7:30 a 10:00. "
            "Godziny rdzeniowe (core hours), w których zespół pozostaje dostępny na komunikatorze firmowym, "
            "to 10:00 – 15:00.",
            "bullet",
        ),
        PageBlock(
            "Wymagania techniczne pracy zdalnej: Stabilne łącze internetowe o przepustowości min. 50 Mb/s, "
            "obowiązkowe korzystanie z firmowego tunelu VPN, szyfrowany dysk laptopa (BitLocker / FileVault) "
            "oraz automatyczna blokada ekranu po 5 minutach bezczynności.",
            "bullet",
        ),
    ]

    page_2 = [
        PageBlock("2. Bezpieczeństwo informacji i zgłaszanie incydentów", "heading"),
        PageBlock(
            "Ochrona danych firmowych oraz danych klientów stanowi najwyższy priorytet operacyjny. "
            "Wszyscy pracownicy i współpracownicy zobowiązani są do przestrzegania poniższych reguł:",
            "body",
        ),
        PageBlock(
            "Zgłaszanie incydentów bezpieczeństwa: Każdy podejrzewany incydent bezpieczeństwa (np. próba "
            "phishingu, zgubienie lub kradzież laptopa albo telefonu służbowego, nieautoryzowane logowanie, "
            "podejrzenie wycieku danych lub infekcji złośliwym oprogramowaniem) należy zgłosić do zespołu "
            "Security/SOC niezwłocznie, nie później niż w ciągu 2 godzin od momentu jego wykrycia.",
            "bullet",
        ),
        PageBlock(
            "Kanały zgłaszania incydentów: e-mail alarmowy security@novacloud.example, całodobowy numer "
            "SOC 24/7 (+48 22 000 01 12) lub dedykowany formularz incydentów w intranecie.",
            "bullet",
        ),
        PageBlock(
            "Uwierzytelnianie i hasła: Na wszystkich kontach firmowych i chmurowych wymagane jest "
            "uwierzytelnianie wieloskładnikowe (MFA) oraz korzystanie z firmowego menedżera haseł. "
            "Obowiązuje bezwzględny zakaz zapisywania kluczy API, tokenów i haseł w repozytoriach kodu.",
            "bullet",
        ),
        PageBlock(
            "Klasyfikacja danych i RODO: Dane klasyfikuje się jako Publiczne, Wewnętrzne, Poufne lub "
            "Ściśle Tajne. W przypadku naruszenia ochrony danych osobowych Inspektor Ochrony Danych (IOD) "
            "dokonuje zgłoszenia do Prezesa UODO w maksymalnym terminie 72 godzin.",
            "bullet",
        ),
    ]

    page_3 = [
        PageBlock("3. Fakturowanie, wydatki służbowe i zwrot kosztów", "heading"),
        PageBlock(
            "Przejrzysty obieg dokumentów księgowych zapewnia terminowe rozliczanie dostawców oraz "
            "szybki zwrot wydatków poniesionych przez pracowników:",
            "body",
        ),
        PageBlock(
            "Faktury kosztowe i zakupowe: Wszystkie faktury od dostawców zewnętrznych muszą zostać "
            "przekazane do działu księgowości (faktury@novacloud.example) w ciągu 5 dni roboczych od daty "
            "otrzymania, wraz z opisem merytorycznym, numerem projektu i akceptacją kierownika.",
            "bullet",
        ),
        PageBlock(
            "Zwrot wydatków pracowniczych (reimbursement): Wnioski o zwrot wydatków służbowych "
            "(bilety kolejowe/lotnicze, hotele, paliwo, drobne zakupy biurowe do 500 PLN) należy złożyć "
            "w systemie HR do 10. dnia kolejnego miesiąca wraz ze skanami faktur imiennych lub paragonów.",
            "bullet",
        ),
        PageBlock(
            "Termin wypłaty zwrotu: Zatwierdzony zwrot kosztów pracowniczych jest przelewany na rachunek "
            "bankowy pracownika w ciągu 7 dni roboczych od akceptacji przez dział finansowy.",
            "bullet",
        ),
        PageBlock(
            "Limity podróży służbowych i delegacji: Nocleg w Polsce do 450 PLN brutto za dobę, nocleg "
            "zagraniczny do 180 EUR za dobę. Zakupy sprzętu IT powyżej 1 000 PLN netto wymagają wcześniejszej "
            "pisemnej zgody działu IT oraz dyrektora operacyjnego.",
            "bullet",
        ),
    ]

    page_4 = [
        PageBlock("4. Wsparcie techniczne, gwarancja i onboarding", "heading"),
        PageBlock(
            "Godziny działania wsparcia technicznego (Service Desk / Helpdesk): Standardowe wsparcie "
            "techniczne działa od poniedziałku do piątku w godzinach 8:00 – 18:00 czasu polskiego "
            "(CET/CEST), z wyłączeniem dni ustawowo wolnych od pracy. Zgłoszenia przyjmowane są przez "
            "portal zgłoszeniowy oraz adres support@novacloud.example.",
            "bullet",
        ),
        PageBlock(
            "Dyżur awaryjny 24/7: Dla klientów posiadających aktywny pakiet Business lub Enterprise "
            "dostępna jest całodobowa linia awaryjna 24/7 przeznaczona wyłącznie dla krytycznych awarii "
            "produkcyjnych (priorytet P1).",
            "bullet",
        ),
        PageBlock(
            "Gwarancja na wdrożenia i oprogramowanie: Wszystkie wdrożenia chmurowe oraz dedykowane "
            "moduły oprogramowania objęte są 12-miesięczną gwarancją jakości liczoną od daty podpisania "
            "protokołu odbioru. Wady krytyczne w okresie gwarancji usuwane są w terminie do 48 godzin roboczych.",
            "bullet",
        ),
        PageBlock("5. Procedura wdrożenia nowego pracownika (Onboarding)", "heading"),
        PageBlock(
            "Dzień 1: Odbiór skonfigurowanego laptopa, aktywacja konta z MFA, obowiązkowe szkolenie BHP "
            "oraz szkolenie z bezpieczeństwa informacji i RODO.",
            "bullet",
        ),
        PageBlock(
            "Tydzień 1: Przypisanie opiekuna wdrożeniowego (Buddy), dostęp do repozytoriów i dokumentacji "
            "projektowej, pierwsze spotkanie z zespołem technicznym.",
            "bullet",
        ),
        PageBlock(
            "Dzień 30: Spotkanie podsumowujące onboarding z bezpośrednim menedżerem, ocena postępów oraz "
            "ustalenie celów rozwojowych na dalszą część okresu próbnego.",
            "bullet",
        ),
    ]

    return [page_1, page_2, page_3, page_4]


def build_rodo_security_pages() -> list[list[PageBlock]]:
    """Return the 3-page Polish Information Security & GDPR (RODO) policy content."""
    page_1 = [
        PageBlock("Polityka Bezpieczeństwa Informacji i RODO 2026", "title"),
        PageBlock(
            "CloudCraft / NovaCloud Security Compliance | Dokument nr SEC-RODO-2026 | Obowiązuje od 01.01.2026",
            "subtitle",
        ),
        PageBlock("1. Zasady przetwarzania danych osobowych (RODO)", "heading"),
        PageBlock(
            "Organizacja przetwarza dane osobowe zgodnie z Rozporządzeniem Parlamentu Europejskiego i Rady "
            "(UE) 2016/679 (RODO), stosując zasady zgodności z prawem, przejrzystości, minimalizacji danych, "
            "ograniczenia celu, integralności, poufności oraz rozliczalności.",
            "body",
        ),
        PageBlock(
            "Inspektor Ochrony Danych (IOD): Wyznaczono Inspektora Ochrony Danych dostępnego pod adresem "
            "e-mail iod@cloudcraft.pl. Z IOD można kontaktować się we wszystkich sprawach dotyczących "
            "przetwarzania danych osobowych, ocen skutków DPIA oraz realizacji praw podmiotów danych.",
            "bullet",
        ),
        PageBlock(
            "Okres retencji dokumentacji finansowej i logów: Dokumentacja finansowo-księgowa, faktury "
            "oraz logi audytowe i systemowe przechowywane są przez okres 5 lat (licząc od końca roku "
            "kalendarzowego, w którym powstał obowiązek podatkowy lub zarejestrowano zdarzenie). Po upływie "
            "okresu retencji dane podlegają bezpiecznemu usunięciu lub trwałej anonimizacji.",
            "bullet",
        ),
        PageBlock(
            "Rejestr czynności i powierzenie danych: Rejestr Czynności Przetwarzania (RCP) oraz umowy "
            "powierzenia przetwarzania danych (DPA) z podwykonawcami chmurowymi są przeglądane co najmniej "
            "raz w roku przez IOD oraz dział prawny.",
            "bullet",
        ),
    ]

    page_2 = [
        PageBlock("2. Standardy szyfrowania, MFA/2FA i kopie zapasowe", "heading"),
        PageBlock(
            "Wszystkie zasoby informatyczne oraz dane klientów podlegają obowiązkowym środkom technicznym "
            "chroniącym poufność, integralność i dostępność informacji:",
            "body",
        ),
        PageBlock(
            "Szyfrowanie danych w spoczynku (data at rest): Wszystkie bazy danych, wolumeny dyskowe, "
            "magazyny obiektowe oraz kopie zapasowe są obowiązkowo szyfrowane standardem AES-256 z "
            "zarządzaniem kluczami w module KMS i automatyczną rotacją kluczy co 90 dni.",
            "bullet",
        ),
        PageBlock(
            "Szyfrowanie danych w tranzycie (data in transit): Cała komunikacja sieciowa (API REST, "
            "panel WWW, połączenia między usługami i bazami danych) jest szyfrowana protokołem TLS 1.3 "
            "z wymuszonym nagłówkiem HSTS oraz wyłączonymi starszymi wersjami TLS 1.0/1.1.",
            "bullet",
        ),
        PageBlock(
            "Obowiązkowe uwierzytelnianie dwuskładnikowe (MFA/2FA): Wszystkie konta pracowników, "
            "administratorów oraz dostępy do środowisk chmurowych i repozytoriów kodu wymagają aktywnego "
            "uwierzytelniania MFA/2FA (klucze sprzętowe FIDO2/WebAuthn lub aplikacje TOTP).",
            "bullet",
        ),
        PageBlock(
            "Automatyczne kopie zapasowe (backupy): System wykonuje automatyczne, szyfrowane backupy "
            "co 6 godzin z replikacją geograficzną w dwóch niezależnych regionach Unii Europejskiej "
            "(region podstawowy Warszawa / Frankfurt oraz zapasowy Dublin / Paryż). Comiesięczne testy "
            "odtwarzania (DR drill) weryfikują cele RPO <= 6 godzin i RTO <= 2 godziny.",
            "bullet",
        ),
    ]

    page_3 = [
        PageBlock("3. Procedura naruszeń ochrony danych (UODO 72h)", "heading"),
        PageBlock(
            "Zgłaszanie naruszeń do Prezesa UODO: Każde stwierdzone naruszenie ochrony danych osobowych "
            "(data breach) skutkujące ryzykiem naruszenia praw lub wolności osób fizycznych podlega "
            "obowiązkowemu zgłoszeniu do Prezesa Urzędu Ochrony Danych Osobowych (UODO) w ciągu 72 godzin "
            "od momentu stwierdzenia naruszenia. Zgłoszenie koordynuje IOD (iod@cloudcraft.pl) wraz z "
            "zespołem bezpieczeństwa.",
            "bullet",
        ),
        PageBlock(
            "Informowanie osób dotkniętych naruszeniem: Jeżeli naruszenie wiąże się z wysokim ryzykiem "
            "dla praw lub wolności osób fizycznych, organizacja zawiadamia je bez zbędnej zwłoki prostym "
            "i jasnym językiem wraz z opisem podjętych środków zaradczych.",
            "bullet",
        ),
        PageBlock("4. Audyty bezpieczeństwa, pentesty i prawa podmiotów danych", "heading"),
        PageBlock(
            "Kwartalne audyty i testy penetracyjne: Infrastruktura chmurowa oraz aplikacje produkcyjne "
            "przechodzą kwartalne audyty bezpieczeństwa (co 3 miesiące) oraz niezależne testy penetracyjne "
            "(pentesty OWASP ASVS), uzupełnione o automatyczne skanowanie podatności SAST/DAST w CI/CD.",
            "bullet",
        ),
        PageBlock(
            "Realizacja praw podmiotów danych (RODO art. 15–22): Osoby, których dane są przetwarzane, "
            "mają prawo żądania dostępu do danych, ich sprostowania, usunięcia (prawo do bycia zapomnianym), "
            "ograniczenia przetwarzania oraz przenoszenia danych w ustrukturyzowanym formacie JSON/CSV.",
            "bullet",
        ),
        PageBlock(
            "Termin realizacji wniosków: Wszystkie wnioski dotyczące praw podmiotów danych (dostęp, "
            "usunięcie, przenoszenie) kierowane na adres iod@cloudcraft.pl są realizowane maksymalnie "
            "w ciągu 14 dni od daty otrzymania wniosku.",
            "bullet",
        ),
    ]

    return [page_1, page_2, page_3]


def generate_all_samples(output_dir: Path | None = None) -> list[Path]:
    """Generate all three sample Polish PDFs into sample_docs/ and return their paths."""
    project_root = Path(__file__).resolve().parent.parent
    target_dir = output_dir or (project_root / "sample_docs")
    target_dir.mkdir(parents=True, exist_ok=True)

    cennik_path = target_dir / "Cennik_Uslug_IT_2026.pdf"
    write_pdf(
        output_path=cennik_path,
        title="Cennik Usług IT i Wsparcia Chmurowego 2026",
        author="NovaCloud Solutions Sp. z o.o.",
        doc_header="NovaCloud Solutions | Cennik Usług IT 2026",
        pages=build_cennik_pages(),
    )

    regulamin_path = target_dir / "Regulamin_i_Procedury_Firmowe.pdf"
    write_pdf(
        output_path=regulamin_path,
        title="Regulamin i Procedury Firmowe 2026",
        author="NovaCloud Solutions Sp. z o.o.",
        doc_header="NovaCloud Solutions | Regulamin i Procedury Firmowe 2026",
        pages=build_regulamin_pages(),
    )

    rodo_path = target_dir / "Polityka_Bezpieczenstwa_i_RODO_2026.pdf"
    write_pdf(
        output_path=rodo_path,
        title="Polityka Bezpieczeństwa Informacji i RODO 2026",
        author="CloudCraft / NovaCloud Security Compliance",
        doc_header="CloudCraft Security | Polityka Bezpieczeństwa i RODO 2026",
        pages=build_rodo_security_pages(),
    )

    return [cennik_path, regulamin_path, rodo_path]


if __name__ == "__main__":
    generated = generate_all_samples()
    for path in generated:
        print(f"Generated: {path} ({path.stat().st_size} bytes)")
