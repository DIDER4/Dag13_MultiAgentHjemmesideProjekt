import os
import webbrowser
from typing import Any, Dict, List

from agent1_chatbot import chat_med_kunden, start_interview
from agent2_coder import generer_hjemmeside


def _normaliser_indsamlet_data(raadata: Dict[str, Any]) -> Dict[str, Any]:
    """Sikrer kompatible nøgler mellem forskellige Agent 1/2-versioner."""
    return {
        "branche": raadata.get("branche") or raadata.get("Branche"),
        "farver": raadata.get("farver") or raadata.get("Farveønsker"),
        "sider": raadata.get("sider") or raadata.get("Antal sider"),
    }


def _manglende_felter(data: Dict[str, Any]) -> List[str]:
    felter = {
        "branche": "branche",
        "farver": "farveønsker",
        "sider": "antal sider",
    }
    return [navn for nøgle, navn in felter.items() if not data.get(nøgle)]


def bring_hjemmeside_i_luften(html_kode: str) -> None:
    if not isinstance(html_kode, str) or not html_kode.strip():
        raise ValueError("HTML-kode er tom eller ugyldig.")

    filnavn = "genereret_hjemmeside.html"

    with open(filnavn, "w", encoding="utf-8") as fil:
        fil.write(html_kode)

    sti_til_fil = os.path.abspath(filnavn)
    webbrowser.open(f"file://{sti_til_fil}")

    print(f"[SYSTEM]: Hjemmesiden er gemt her: {sti_til_fil}")


def main() -> None:
    print("[SYSTEM]: Velkommen til LynHjemmesiden.")
    print(
        "[SYSTEM]: Vi bygger en enkel hjemmeside til dig via et kort interview."
    )
    print(
        "[SYSTEM]: Du skal blot svare med almindelige sætninger. "
        "Vi indsamler tre ting: branche, farveønsker og cirka antal sider."
    )
    print(
        "[SYSTEM]: Eksempler på svar: "
        "'Jeg er tømrer', 'jeg ønsker mørkeblå og hvid', 'omkring 3 sider'."
    )
    print(
        "[SYSTEM]: Tip for pænere design: Beskriv gerne stemning, fx "
        "'moderne og rolig', og nævn farver du vil undgå."
    )
    print(
        "[SYSTEM]: Bemærk: Vi laver simple hjemmesider (ikke webshop/login/avancerede systemer)."
    )
    print("[SYSTEM]: Agent 1 interviewer dig nu. Skriv 'exit' for at afslutte.\n")

    samtale_historik: List[Dict[str, str]] = []
    indsamlet_data: Dict[str, Any] = {}

    print("[SYSTEM]: Agent 1 stiller første spørgsmål...")
    try:
        første_svar, samtale_historik = start_interview(samtale_historik)
        print(f"Agent 1: {første_svar.get('svar_til_kunde', '')}")
    except Exception as fejl:  # noqa: BLE001
        print(f"[SYSTEM]: Kunne ikke starte interview automatisk: {fejl}")
        print("[SYSTEM]: Skriv dit første svar, så fortsætter interviewet manuelt.")

    while True:
        try:
            bruger_input = input("Dig: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n[SYSTEM]: Flow stoppet af bruger. Ingen hjemmeside blev genereret.")
            return

        if not bruger_input:
            continue

        if bruger_input.lower() in {"exit", "quit", "q"}:
            print("[SYSTEM]: Flow stoppet af bruger. Ingen hjemmeside blev genereret.")
            return

        print("[SYSTEM]: Analyserer svar...")
        try:
            agent1_svar, samtale_historik = chat_med_kunden(bruger_input, samtale_historik)
        except Exception as fejl:  # noqa: BLE001
            print(f"[SYSTEM]: Agent 1 fejlede midlertidigt: {fejl}")
            print("[SYSTEM]: Prøv gerne at skrive dit svar igen.")
            continue

        print(f"Agent 1: {agent1_svar.get('svar_til_kunde', '')}")

        if agent1_svar.get("er_vi_færdige") is True:
            indsamlet_data = agent1_svar.get("indsamlet_data", {})
            print("[SYSTEM]: Samtale afsluttet. Data indsamlet.")
            break

        løbende_data = _normaliser_indsamlet_data(agent1_svar.get("indsamlet_data", {}))
        mangler = _manglende_felter(løbende_data)
        if mangler:
            print(f"[SYSTEM]: Mangler stadig: {', '.join(mangler)}")

    print("[SYSTEM]: Sender data til Agent 2 for at bygge koden...")
    try:
        html_kode = generer_hjemmeside(_normaliser_indsamlet_data(indsamlet_data))
    except Exception as fejl:  # noqa: BLE001
        print(f"[SYSTEM]: Agent 2 kunne ikke generere kode: {fejl}")
        print("[SYSTEM]: Tjek at Ollama kører, og at modellen er installeret.")
        return

    print("[SYSTEM]: Kode genereret! Åbner hjemmesiden...")
    try:
        bring_hjemmeside_i_luften(html_kode)
    except Exception as fejl:  # noqa: BLE001
        print(f"[SYSTEM]: Kunne ikke åbne hjemmesiden automatisk: {fejl}")
        return


if __name__ == "__main__":
    main()