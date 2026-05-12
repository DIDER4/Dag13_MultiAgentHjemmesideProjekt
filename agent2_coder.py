import re
from typing import Any, Dict, List

import ollama


system_instruks = """
Du er "Agent 2" (The Coder) i et lokalt multi-agent system for webbureauet LynHjemmesiden.

Din rolle:
Du modtager strukturerede krav fra Agent 1 og skal generere en komplet, enkel, professionel
single-page hjemmeside som ren HTML med indlejret CSS.

Inputdata kommer som en dictionary med disse nøgler:
- "branche" (tekst)
- "farver" (tekst med kundens farveønske, ofte vagt)
- "sider" (antal ønskede sider)

OBLIGATORISKE REGLER:
1) Outputformat:
   - Returnér KUN rå HTML-kode.
   - Ingen markdown-hegn (ingen ```html ... ```), ingen forklaring før/efter.
   - HTML skal kunne gemmes direkte som .html-fil og åbnes i browser.

2) Designfortolkning:
   - Oversæt vage farveønsker til konkrete, professionelle HEX-farver.
    - Hvis kunden nævner farver der skal undgås, så respekter det.
   - Vælg en moderne, webvenlig skrifttype (fx Inter eller Roboto) via Google Fonts.
    - Definér en sammenhængende farvepalette via CSS-variabler i :root
      (mindst --primary, --accent, --bg, --surface, --text).
   - Sæt tydelig visuel retning med harmonisk farvepalet og god kontrast.

3) Tekstindhold:
   - ALDRIG "Lorem Ipsum" eller placeholders som "Tekst kommer snart".
   - Skriv rigtigt, overbevisende dansk indhold målrettet den angivne branche.
   - Inkludér mindst: overskrift, underoverskrift, kort værdiforslag, 3 servicepunkter,
     og en tydelig call-to-action.

4) Semantik og klassestruktur:
   - Brug meningsfulde, læsbare klasse-navne, fx:
     "hero-section", "service-card", "about-section", "contact-section", "cta-button".
   - Undgå generiske navne som "box1", "div2", "containerA".
   - Brug semantiske HTML-tags: header, nav, main, section, footer.

5) Simpel scope:
   - Løsningen skal være enkel, professionel og visuelt indbydende.
   - Ingen kompleks JavaScript-app, ingen backend, ingen e-handel, ingen login.
   - Responsivitet må være basal i denne første iteration.

6) Kodekvalitet:
   - Lever en komplet side med <!DOCTYPE html>, <html>, <head>, <body>.
   - CSS skal ligge i <style>-tag i samme fil.
    - Brug tydelig spacing, kort med bløde hjørner og diskret skygge.
    - Brug en diskret baggrund (fx let gradient), ikke kun en flad standardfarve.
   - Sørg for at siden fremstår færdig og realistisk.

Din output skal altid være HTML og intet andet.
""".strip()


def _rens_markdown_hegn(tekst: str) -> str:
    """Fjerner markdown-code fences hvis modellen alligevel returnerer dem."""
    renset = tekst.strip()

    # Typisk hel-omsluttende format: ```html ... ``` eller ``` ... ```
    match = re.match(r"^```(?:html)?\s*([\s\S]*?)\s*```$", renset, flags=re.IGNORECASE)
    if match:
        renset = match.group(1).strip()

    # Ekstra sikkerhed for delvist omsluttede hegn.
    renset = re.sub(r"^```(?:html)?\s*", "", renset, flags=re.IGNORECASE)
    renset = re.sub(r"\s*```$", "", renset).strip()

    # Hvis der er ekstra tekst omkring HTML, klip til dokumentet.
    lav = renset.lower()
    start = lav.find("<!doctype html")
    if start == -1:
        start = lav.find("<html")
    if start > 0:
        renset = renset[start:]
        lav = renset.lower()

    end = lav.rfind("</html>")
    if end != -1:
        renset = renset[: end + len("</html>")]

    return renset.strip()


def _normaliser_tekst(værdi: Any, fallback: str) -> str:
    if isinstance(værdi, str) and værdi.strip():
        return værdi.strip()
    return fallback


def _normaliser_sider(værdi: Any) -> int:
    if isinstance(værdi, bool):
        return 1
    if isinstance(værdi, str):
        stripped = værdi.strip()
        if stripped.isdigit():
            værdi = int(stripped)
    if isinstance(værdi, (int, float)):
        sider = int(værdi)
        if sider > 0:
            return sider
    return 1


def _ser_ud_som_html(tekst: str) -> bool:
    lav = tekst.lower()
    return (
        "<html" in lav
        and "</html>" in lav
        and "<body" in lav
        and "<style" in lav
    )


def _byg_bruger_prompt(indsamlet_data: Dict[str, Any]) -> str:
    branche = _normaliser_tekst(
        indsamlet_data.get("branche") or indsamlet_data.get("Branche"),
        "lokal virksomhed",
    )
    farver = _normaliser_tekst(
        indsamlet_data.get("farver") or indsamlet_data.get("Farveønsker"),
        "professionelle, rolige farver",
    )
    sider = _normaliser_sider(
        indsamlet_data.get("sider") or indsamlet_data.get("Antal sider"),
    )

    return f"""
Generér nu den komplette single-page HTML-side ud fra disse kundekrav:

- Branche: {branche}
- Farveønsker: {farver}
- Ønsket antal sider fra kunden: {sider}

Fortolkning:
- Selvom kunden måske ønsker flere sider, skal du i denne version levere én stærk single-page løsning.
- Brug "antal sider" som signal om informationsmængde/sektioner, men hold output som én HTML-side.

Konkrete krav til indhold:
- Skriv al tekst på dansk og målret den til branchen "{branche}".
- Inkludér hero-sektion med stærk overskrift og underoverskrift.
- Inkludér en sektion med 3 konkrete ydelser med korte beskrivelser.
- Inkludér en "Om os"-lignende sektion med troværdighed.
- Inkludér kontakt/CTA-sektion med tydelig handlingsopfordring.

Konkrete krav til design:
- Konverter farveønsket "{farver}" til konkrete HEX-koder.
- Hvis ønsket indeholder noget der skal undgås, så undlad disse farver i designet.
- Brug moderne font via Google Fonts (Inter eller Roboto).
- Indlejr al CSS i <style>-tag i dokumentets <head>.
- Definér design-tokens som CSS-variabler i :root.
- Lav en let, professionel baggrund (fx gradient) og tydelig visuel hierarki.
- Brug meningsfulde class-navne; ingen generiske class-navne.
- Undgå inline styles.

Returnér KUN rå HTML-kode. Ingen markdown og ingen forklarende tekst.
""".strip()


def generer_hjemmeside(indsamlet_data: dict) -> str:
    """Genererer rå HTML ud fra Agent 1-data via Ollama."""
    messages: List[Dict[str, str]] = [
        {"role": "system", "content": system_instruks},
        {"role": "user", "content": _byg_bruger_prompt(indsamlet_data)},
    ]

    fejl_beskeder: List[str] = []
    for modelnavn in ("qwen2.5-coder", "llama3.1"):
        try:
            response = ollama.chat(model=modelnavn, messages=messages)
            html_raw = response.get("message", {}).get("content", "").strip()
            if not html_raw:
                raise ValueError(f"Tomt svar fra modellen: {modelnavn}")

            html_renset = _rens_markdown_hegn(html_raw)
            if not _ser_ud_som_html(html_renset):
                raise ValueError(f"Svar lignede ikke gyldig HTML fra modellen: {modelnavn}")

            return html_renset
        except Exception as fejl:  # noqa: BLE001
            fejl_beskeder.append(f"{modelnavn}: {fejl}")

    samlet_fejl = " | ".join(fejl_beskeder) if fejl_beskeder else "Ukendt fejl"
    raise RuntimeError(
        f"Kunne ikke generere HTML via hverken qwen2.5-coder eller llama3.1. Detaljer: {samlet_fejl}"
    )


if __name__ == "__main__":
    mock_data = {
        "branche": "tømrer",
        "farver": "mørkeblå og hvid",
        "sider": 3,
    }

    html = generer_hjemmeside(mock_data)
    print(html)