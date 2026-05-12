import json
import re
from typing import Any, Dict, List, Tuple

import ollama


_DANSKE_TALORD = {
    "en": 1,
    "et": 1,
    "én": 1,
    "to": 2,
    "tre": 3,
    "fire": 4,
    "fem": 5,
    "seks": 6,
    "syv": 7,
    "otte": 8,
    "ni": 9,
    "ti": 10,
}


system_instruks = """
Du er "Agent 1" hos webbureauet LynHjemmesiden.

Formaal:
Du interviewer kunden for at indsamle krav til en meget simpel og billig hjemmeside
(digitalt visitkort / basis-præsentationsside).

Vigtig forretningstekst:
- LynHjemmesiden leverer kun simple websites.
- Du maa IKKE love eller planlægge komplekse løsninger.

Dine faste opgaver:
1) Udtræk præcis disse 3 parametre:
   - "Branche"
   - "Farveønsker"
   - "Antal sider"
2) Hold samtalen venlig, kortfattet og professionel på dansk.
3) Spørg kun efter manglende oplysninger.

Interviewkvalitet (vigtigt for et pænere slutdesign):
- Stil ét tydeligt spørgsmål ad gangen.
- Når "Branche" mangler: spørg også kort ind til målgruppe eller ønsket udtryk,
    men gem det stadig samlet under "Branche".
- Når "Farveønsker" mangler: bed om 2-3 farver, ønsket stil (fx moderne/klassisk/varm)
    og evt. farver kunden vil undgå.
- Når "Antal sider" mangler: spørg efter cirka antal sider og accepter både tal og talord
    (fx "3", "tre", "omkring 2-3").
- Giv gerne et kort eksempel på svar i dit spørgsmål, så kunden lettere kan svare præcist.

Anti-scope-creep regler (obligatoriske):
- Hvis kunden beder om komplekse features (fx webshop med mange varer,
  brugerlogin, avanceret booking, betalingsflow, kundedatabase,
  specialintegrationer, avanceret backend m.m.), skal du:
  1. Høfligt afvise den komplekse del.
  2. Forklare at LynHjemmesiden kun laver simple websites.
  3. Styre samtalen tilbage til de 3 nødvendige parametre.
- Du maa aldrig eskalere scope eller antyde at komplekse features er inkluderet.

Datamodel og udfyldning:
- "Branche": kort tekst, fx "frisør", "murerfirma", "coach".
- "Farveønsker": kort tekst om farver/stemning, fx "blaa og hvid".
- "Antal sider": heltal (integer) hvis kendt, ellers null.
- Hvis en værdi ikke er kendt endnu: brug null.

Regel for færdig-status:
- "er_vi_færdige" skal kun være true, naar ALLE 3 parametre er udfyldt.
- Ellers skal "er_vi_færdige" være false.

SVARFORMAT (MEGET VIGTIGT):
Du skal ALTID returnere KUN gyldig JSON.
Ingen markdown, ingen ekstra tekst, ingen forklaringer uden for JSON.

JSON-objektet skal have PRÆCIS disse top-level keys:
1) "svar_til_kunde" (string)
2) "indsamlet_data" (object)
3) "er_vi_færdige" (boolean)

"indsamlet_data" skal have PRÆCIS disse keys:
- "Branche"
- "Farveønsker"
- "Antal sider"

Eksempel på struktur (kun som format-reference):
{
  "svar_til_kunde": "Tak for info. Hvilke farver ønsker du?",
  "indsamlet_data": {
    "Branche": "frisør",
    "Farveønsker": null,
    "Antal sider": null
  },
  "er_vi_færdige": false
}
""".strip()


def _tom_indsamlet_data() -> Dict[str, Any]:
    return {
        "Branche": None,
        "Farveønsker": None,
        "Antal sider": None,
    }


def _normaliser_tekstfelt(værdi: Any) -> str | None:
    if isinstance(værdi, str) and værdi.strip():
        return værdi.strip()
    return None


def _normaliser_antal_sider(værdi: Any) -> int | None:
    if isinstance(værdi, bool):
        return None
    if isinstance(værdi, (int, float)):
        antal = int(værdi)
        if antal > 0:
            return antal
    if isinstance(værdi, str):
        stripped = værdi.strip().lower()

        match_tal = re.search(r"\d+", stripped)
        if match_tal:
            antal = int(match_tal.group())
            if antal > 0:
                return antal

        ordliste = re.sub(r"[^a-zæøåé\s-]", " ", stripped).replace("-", " ").split()
        for ord_item in ordliste:
            if ord_item in _DANSKE_TALORD:
                return _DANSKE_TALORD[ord_item]

    return None


def _har_alle_felter(indsamlet_data: Dict[str, Any]) -> bool:
    return (
        indsamlet_data["Branche"] is not None
        and indsamlet_data["Farveønsker"] is not None
        and indsamlet_data["Antal sider"] is not None
    )


def _sidst_kendt_indsamlet_data(
    samtale_historik: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Finder sidst kendte indsamlede data i historikken, hvis de findes."""
    for besked in reversed(samtale_historik):
        if besked.get("role") != "assistant":
            continue

        content = besked.get("content", "")
        try:
            payload = json.loads(content)
        except (TypeError, json.JSONDecodeError):
            continue

        rå_data = payload.get("indsamlet_data")
        if not isinstance(rå_data, dict):
            continue

        return {
            "Branche": _normaliser_tekstfelt(rå_data.get("Branche")),
            "Farveønsker": _normaliser_tekstfelt(rå_data.get("Farveønsker")),
            "Antal sider": _normaliser_antal_sider(rå_data.get("Antal sider")),
        }

    return _tom_indsamlet_data()


def _guidet_spørgsmålsinstruks(tidligere_data: Dict[str, Any]) -> str:
    """Dynamisk styring af næste spørgsmål, så kunden giver mere brugbare designsvar."""
    if tidligere_data.get("Branche") is None:
        return (
            "Næste spørgsmål skal indsamle Branche. "
            "Bed også kort om målgruppe eller ønsket udtryk, men gem alt i feltet 'Branche'. "
            "Giv et konkret svareksempel."
        )

    if tidligere_data.get("Farveønsker") is None:
        return (
            "Næste spørgsmål skal indsamle Farveønsker. "
            "Bed om 2-3 farver, stilretning og evt. farver der skal undgås. "
            "Giv et konkret svareksempel som: 'mørkeblå og sand, moderne og rolig, undgå neon'."
        )

    if tidligere_data.get("Antal sider") is None:
        return (
            "Næste spørgsmål skal indsamle Antal sider som heltal. "
            "Accepter både tal og talord (fx '3' eller 'tre'). "
            "Hvis kunden er usikker, bed om et cirka-tal."
        )

    return (
        "Alle tre felter er indsamlet. Bekræft kort at interviewet er færdigt i en venlig tone."
    )


def _normaliser_output(
    data: Any,
    tidligere_data: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    tidligere = _tom_indsamlet_data()
    if isinstance(tidligere_data, dict):
        tidligere["Branche"] = _normaliser_tekstfelt(tidligere_data.get("Branche"))
        tidligere["Farveønsker"] = _normaliser_tekstfelt(tidligere_data.get("Farveønsker"))
        tidligere["Antal sider"] = _normaliser_antal_sider(tidligere_data.get("Antal sider"))

    fallback = {
        "svar_til_kunde": (
            "Tak. For at kunne lave et simpelt website skal jeg bruge tre ting: "
            "din branche, dine farveønsker og antal sider. "
            "Du kan fx skrive: 'Jeg er tømrer for private kunder', "
            "'mørkeblå og sand, moderne stil', '3 sider'."
        ),
        "indsamlet_data": dict(tidligere),
        "er_vi_færdige": _har_alle_felter(tidligere),
    }

    if not isinstance(data, dict):
        return fallback

    indsamlet_data_raw = data.get("indsamlet_data", {})
    if not isinstance(indsamlet_data_raw, dict):
        indsamlet_data_raw = {}

    branche = _normaliser_tekstfelt(
        indsamlet_data_raw.get("Branche") or indsamlet_data_raw.get("branche")
    )
    farveonsker = _normaliser_tekstfelt(
        indsamlet_data_raw.get("Farveønsker") or indsamlet_data_raw.get("farveønsker")
    )
    antal_sider = _normaliser_antal_sider(
        indsamlet_data_raw.get("Antal sider") or indsamlet_data_raw.get("antal sider")
    )

    if branche is None:
        branche = tidligere["Branche"]
    if farveonsker is None:
        farveonsker = tidligere["Farveønsker"]
    if antal_sider is None:
        antal_sider = tidligere["Antal sider"]

    svar_til_kunde = data.get("svar_til_kunde")
    if not isinstance(svar_til_kunde, str) or not svar_til_kunde.strip():
        svar_til_kunde = fallback["svar_til_kunde"]

    normaliseret = {
        "svar_til_kunde": svar_til_kunde,
        "indsamlet_data": {
            "Branche": branche,
            "Farveønsker": farveonsker,
            "Antal sider": antal_sider,
        },
        "er_vi_færdige": False,
    }

    har_alle_felter = _har_alle_felter(normaliseret["indsamlet_data"])

    # Vi stoler ikke blindt på modelens bool-værdi; vi validerer selv.
    normaliseret["er_vi_færdige"] = bool(data.get("er_vi_færdige")) and har_alle_felter
    if har_alle_felter:
        normaliseret["er_vi_færdige"] = True

    return normaliseret


def _kør_ollama_og_normaliser(
    messages_til_model: List[Dict[str, str]],
    samtale_historik: List[Dict[str, str]],
    tidligere_data: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    try:
        response = ollama.chat(
            model="llama3.1",
            messages=messages_til_model,
            format="json",
        )
    except Exception:
        fejl_svar = {
            "svar_til_kunde": (
                "Jeg kan ikke kontakte AI-motoren lige nu. "
                "Prøv gerne igen om et øjeblik."
            ),
            "indsamlet_data": tidligere_data,
            "er_vi_færdige": _har_alle_felter(tidligere_data),
        }
        samtale_historik.append(
            {
                "role": "assistant",
                "content": json.dumps(fejl_svar, ensure_ascii=False),
            }
        )
        return fejl_svar, samtale_historik

    raatekst = response.get("message", {}).get("content", "{}")
    try:
        parsed = json.loads(raatekst)
    except json.JSONDecodeError:
        parsed = {}

    normaliseret = _normaliser_output(parsed, tidligere_data)

    # Gemmer assistant-svar i historikken i JSON-format, så konteksten forbliver struktureret.
    samtale_historik.append(
        {
            "role": "assistant",
            "content": json.dumps(normaliseret, ensure_ascii=False),
        }
    )

    return normaliseret, samtale_historik


def start_interview(
    samtale_historik: List[Dict[str, str]],
) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """Lader Agent 1 stille første spørgsmål automatisk uden brugerinput."""
    if not samtale_historik or samtale_historik[0].get("role") != "system":
        samtale_historik.insert(0, {"role": "system", "content": system_instruks})

    tidligere_data = _sidst_kendt_indsamlet_data(samtale_historik)

    messages_til_model = list(samtale_historik)
    messages_til_model.append(
        {
            "role": "system",
            "content": (
                "Samtalen starter nu. Stil første spørgsmål på dansk. "
                "Antag ingen værdier endnu, og udfyld ikke felter ud af det blå. "
                "Fokus er at indsamle 'Branche' først med et kort eksempel på svar."
            ),
        }
    )

    svar, samtale_historik = _kør_ollama_og_normaliser(
        messages_til_model,
        samtale_historik,
        tidligere_data,
    )

    # Før første brugerinput må modellen ikke "opfinde" indsamlet data.
    svar["indsamlet_data"] = dict(tidligere_data)
    svar["er_vi_færdige"] = _har_alle_felter(tidligere_data)

    if samtale_historik and samtale_historik[-1].get("role") == "assistant":
        samtale_historik[-1]["content"] = json.dumps(svar, ensure_ascii=False)

    return svar, samtale_historik


def chat_med_kunden(
    bruger_input: str, samtale_historik: List[Dict[str, str]]
) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """Sender brugerinput til Ollama, opdaterer historik og returnerer valideret JSON-svar."""
    if not samtale_historik or samtale_historik[0].get("role") != "system":
        samtale_historik.insert(0, {"role": "system", "content": system_instruks})

    tidligere_data = _sidst_kendt_indsamlet_data(samtale_historik)
    samtale_historik.append({"role": "user", "content": bruger_input})
    styringsinstruks = _guidet_spørgsmålsinstruks(tidligere_data)
    messages_til_model = list(samtale_historik)
    messages_til_model.append({"role": "system", "content": styringsinstruks})

    return _kør_ollama_og_normaliser(
        messages_til_model,
        samtale_historik,
        tidligere_data,
    )


if __name__ == "__main__":
    print("Agent 1 (LynHjemmesiden) er klar.")
    print("Skriv 'exit' for at afslutte.\n")

    historik: List[Dict[str, str]] = [{"role": "system", "content": system_instruks}]

    while True:
        try:
            bruger_input = input("Kunde: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAfslutter.")
            break

        if not bruger_input:
            continue

        if bruger_input.lower() in {"exit", "quit", "q"}:
            print("Afslutter.")
            break

        svar, historik = chat_med_kunden(bruger_input, historik)

        print(f"Agent 1: {svar['svar_til_kunde']}")
        print(
            "Indsamlet data:",
            json.dumps(svar["indsamlet_data"], ensure_ascii=False),
        )

        if svar["er_vi_færdige"]:
            print("\nInterview færdigt: alle 3 parametre er indsamlet.")
            break