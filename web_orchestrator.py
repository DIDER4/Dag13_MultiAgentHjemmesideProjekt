import os
from uuid import uuid4

from flask import Flask, jsonify, request, send_from_directory

from agent1_chatbot import chat_med_kunden, start_interview
from agent2_coder import generer_hjemmeside


app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Enkel in-memory sessionsstore til lokal brug.
SESSIONER: dict[str, dict] = {}


def _normaliser_indsamlet_data(raadata: dict) -> dict:
    return {
        "branche": raadata.get("branche") or raadata.get("Branche"),
        "farver": raadata.get("farver") or raadata.get("Farveønsker"),
        "sider": raadata.get("sider") or raadata.get("Antal sider"),
    }


def _manglende_felter(data: dict) -> list[str]:
    felter = {
        "branche": "branche",
        "farver": "farveønsker",
        "sider": "antal sider",
    }
    return [navn for nøgle, navn in felter.items() if not data.get(nøgle)]


def _intro_beskeder() -> list[str]:
    return [
        "[SYSTEM]: Velkommen til LynHjemmesiden.",
        "[SYSTEM]: Vi bygger en enkel hjemmeside til dig via et kort interview.",
        (
            "[SYSTEM]: Du skal blot svare med almindelige sætninger. "
            "Vi indsamler tre ting: branche, farveønsker og cirka antal sider."
        ),
        (
            "[SYSTEM]: Eksempler på svar: 'Jeg er tømrer', "
            "'jeg ønsker mørkeblå og hvid', 'omkring 3 sider'."
        ),
        (
            "[SYSTEM]: Tip for pænere design: Beskriv gerne stemning, "
            "fx 'moderne og rolig', og nævn farver du vil undgå."
        ),
        (
            "[SYSTEM]: Bemærk: Vi laver simple hjemmesider "
            "(ikke webshop/login/avancerede systemer)."
        ),
        "[SYSTEM]: Agent 1 interviewer dig nu. Skriv 'exit' for at afslutte.",
    ]


def _gem_genereret_html(html_kode: str, session_id: str) -> tuple[str, str]:
    if not isinstance(html_kode, str) or not html_kode.strip():
        raise ValueError("HTML-kode er tom eller ugyldig.")

    filnavn = f"genereret_hjemmeside_{session_id[:8]}.html"
    filsti = os.path.join(BASE_DIR, filnavn)
    with open(filsti, "w", encoding="utf-8") as fil:
        fil.write(html_kode)
    return filnavn, filsti


@app.get("/")
def index():
    return """<!DOCTYPE html>
<html lang="da">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>LynHjemmesiden - Chat Interview</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #eef1e7;
      --ink: #1f2a2a;
      --panel: #f9fbf5;
      --accent: #146356;
      --accent-2: #f4a259;
      --line: #d8dfd2;
      --sys: #335c67;
      --agent: #146356;
      --user: #6d597a;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Space Grotesk", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(1200px 500px at -10% -10%, #d5e8d4 0%, transparent 60%),
        radial-gradient(900px 500px at 120% 0%, #ffe8d6 0%, transparent 60%),
        var(--bg);
      padding: 24px;
    }

    .app-shell {
      max-width: 980px;
      margin: 0 auto;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: 0 16px 40px rgba(20, 99, 86, 0.08);
      overflow: hidden;
    }

    .header {
      padding: 22px 22px 16px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(120deg, rgba(20, 99, 86, 0.08), rgba(244, 162, 89, 0.08));
    }

    .title {
      margin: 0;
      font-size: 1.4rem;
      letter-spacing: 0.01em;
    }

    .subtitle {
      margin: 8px 0 0;
      font-size: 0.95rem;
      color: #475569;
    }

    .chat-wrap {
      height: 420px;
      overflow-y: auto;
      padding: 16px;
      background: #fcfdf9;
    }

    .msg {
      margin: 0 0 10px;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid var(--line);
      background: white;
      line-height: 1.45;
      font-size: 0.96rem;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .msg.system {
      border-left: 5px solid var(--sys);
      background: #f7fbfc;
    }

    .msg.agent {
      border-left: 5px solid var(--agent);
      background: #f4fbf9;
    }

    .msg.user {
      border-left: 5px solid var(--user);
      background: #faf7fc;
    }

    .composer {
      border-top: 1px solid var(--line);
      padding: 14px;
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      background: #fff;
    }

    .input {
      width: 100%;
      border: 1px solid #c8d3c3;
      border-radius: 10px;
      padding: 12px 14px;
      font: 500 0.95rem "Space Grotesk", sans-serif;
      color: var(--ink);
      outline: none;
    }

    .input:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(20, 99, 86, 0.15);
    }

    .btn {
      border: none;
      border-radius: 10px;
      padding: 0 18px;
      font: 600 0.92rem "IBM Plex Mono", monospace;
      background: linear-gradient(120deg, var(--accent), #0b8f74);
      color: white;
      cursor: pointer;
    }

    .btn:disabled,
    .input:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }

    .status {
      padding: 0 16px 14px;
      font-size: 0.9rem;
      color: #4b5563;
    }

    .result-link {
      color: #0f766e;
      font-weight: 700;
      text-decoration: none;
    }
  </style>
</head>
<body>
  <div class="app-shell">
    <header class="header">
      <h1 class="title">LynHjemmesiden - Interview Chat</h1>
      <p class="subtitle">Skriv dine svar i feltet nedenfor. Chatvinduet viser beskeder i samme stil som terminal-flowet.</p>
    </header>

    <main id="chat" class="chat-wrap"></main>

    <form id="form" class="composer">
      <input id="input" class="input" autocomplete="off" placeholder="Skriv dit svar her..." />
      <button id="send" class="btn" type="submit">Send</button>
    </form>
    <div id="status" class="status"></div>
  </div>

  <script>
    const chat = document.getElementById("chat");
    const form = document.getElementById("form");
    const input = document.getElementById("input");
    const sendBtn = document.getElementById("send");
    const statusEl = document.getElementById("status");
    let sessionId = null;
    let finished = false;

    function klassificer(tekst) {
      if (tekst.startsWith("[SYSTEM]")) return "system";
      if (tekst.startsWith("Agent 1:")) return "agent";
      if (tekst.startsWith("Dig:")) return "user";
      return "system";
    }

    function tilføjBesked(tekst) {
      const div = document.createElement("div");
      div.className = `msg ${klassificer(tekst)}`;
      div.textContent = tekst;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
    }

    function setInputState(disabled) {
      input.disabled = disabled;
      sendBtn.disabled = disabled;
    }

    async function startSamtale() {
      setInputState(true);
      statusEl.textContent = "Starter interview...";

      const res = await fetch("/api/start", { method: "POST" });
      const data = await res.json();

      if (!res.ok) {
        tilføjBesked(`[SYSTEM]: Fejl ved opstart: ${data.error || "ukendt fejl"}`);
        statusEl.textContent = "Kunne ikke starte samtalen.";
        return;
      }

      sessionId = data.session_id;
      (data.messages || []).forEach(tilføjBesked);
      statusEl.textContent = "Interview kører.";
      setInputState(false);
      input.focus();
    }

    async function sendBesked(brugerTekst) {
      if (!sessionId || finished) return;

      setInputState(true);
      tilføjBesked(`Dig: ${brugerTekst}`);
      statusEl.textContent = "Behandler svar...";

      const res = await fetch("/api/message", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: brugerTekst }),
      });

      const data = await res.json();

      if (!res.ok) {
        tilføjBesked(`[SYSTEM]: Fejl: ${data.error || "ukendt fejl"}`);
        setInputState(false);
        statusEl.textContent = "Der opstod en fejl.";
        return;
      }

      (data.messages || []).forEach(tilføjBesked);

      if (data.generated_url) {
        const link = document.createElement("a");
        link.href = data.generated_url;
        link.target = "_blank";
        link.className = "result-link";
        link.textContent = "Åbn genereret hjemmeside";
        statusEl.innerHTML = "Færdig. ";
        statusEl.appendChild(link);
      } else {
        statusEl.textContent = data.finished
          ? "Flow afsluttet."
          : "Interview kører.";
      }

      finished = Boolean(data.finished);
      setInputState(finished);

      if (!finished) {
        input.value = "";
        input.focus();
      }
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const brugerTekst = input.value.trim();
      if (!brugerTekst || finished) return;
      await sendBesked(brugerTekst);
    });

    startSamtale();
  </script>
</body>
</html>
"""


@app.post("/api/start")
def api_start():
    session_id = uuid4().hex
    historik: list[dict] = []

    messages = _intro_beskeder()

    try:
        første_svar, historik = start_interview(historik)
        messages.append(f"Agent 1: {første_svar.get('svar_til_kunde', '')}")
    except Exception as fejl:  # noqa: BLE001
        messages.append(f"[SYSTEM]: Kunne ikke starte interview automatisk: {fejl}")
        messages.append("[SYSTEM]: Skriv dit første svar, så fortsætter interviewet manuelt.")

    SESSIONER[session_id] = {
        "historik": historik,
        "finished": False,
        "generated_file": None,
    }

    return jsonify(
        {
            "session_id": session_id,
            "messages": messages,
            "finished": False,
        }
    )


@app.post("/api/message")
def api_message():
    payload = request.get_json(silent=True) or {}
    session_id = payload.get("session_id")
    bruger_input = str(payload.get("message", "")).strip()

    if not session_id or session_id not in SESSIONER:
        return jsonify({"error": "Ugyldig eller udløbet session."}), 400

    if not bruger_input:
        return jsonify({"error": "Beskeden må ikke være tom."}), 400

    session = SESSIONER[session_id]
    if session.get("finished"):
        return jsonify({"error": "Sessionen er afsluttet."}), 400

    messages: list[str] = []

    if bruger_input.lower() in {"exit", "quit", "q"}:
        session["finished"] = True
        messages.append("[SYSTEM]: Flow stoppet af bruger. Ingen hjemmeside blev genereret.")
        return jsonify({"messages": messages, "finished": True})

    messages.append("[SYSTEM]: Analyserer svar...")
    historik = session.get("historik", [])

    try:
        agent1_svar, historik = chat_med_kunden(bruger_input, historik)
    except Exception as fejl:  # noqa: BLE001
        session["historik"] = historik
        messages.append(f"[SYSTEM]: Agent 1 fejlede midlertidigt: {fejl}")
        messages.append("[SYSTEM]: Prøv gerne at skrive dit svar igen.")
        return jsonify({"messages": messages, "finished": False})

    session["historik"] = historik
    messages.append(f"Agent 1: {agent1_svar.get('svar_til_kunde', '')}")

    if agent1_svar.get("er_vi_færdige") is True:
        indsamlet_data = _normaliser_indsamlet_data(agent1_svar.get("indsamlet_data", {}))
        messages.append("[SYSTEM]: Samtale afsluttet. Data indsamlet.")
        messages.append("[SYSTEM]: Sender data til Agent 2 for at bygge koden...")

        try:
            html_kode = generer_hjemmeside(indsamlet_data)
            filnavn, _ = _gem_genereret_html(html_kode, session_id)
        except Exception as fejl:  # noqa: BLE001
            messages.append(f"[SYSTEM]: Agent 2 kunne ikke generere kode: {fejl}")
            messages.append("[SYSTEM]: Tjek at Ollama kører, og at modellerne er installeret.")
            return jsonify({"messages": messages, "finished": False})

        generated_url = f"/generated/{filnavn}"
        session["generated_file"] = filnavn
        session["finished"] = True

        messages.append("[SYSTEM]: Kode genereret! Åbn den genererede side via linket nedenfor.")
        return jsonify(
            {
                "messages": messages,
                "finished": True,
                "generated_url": generated_url,
            }
        )

    løbende_data = _normaliser_indsamlet_data(agent1_svar.get("indsamlet_data", {}))
    mangler = _manglende_felter(løbende_data)
    if mangler:
        messages.append(f"[SYSTEM]: Mangler stadig: {', '.join(mangler)}")

    return jsonify({"messages": messages, "finished": False})


@app.get("/generated/<path:filnavn>")
def hent_genereret_fil(filnavn: str):
    return send_from_directory(BASE_DIR, filnavn)


if __name__ == "__main__":
    print("[SYSTEM]: Starter webinterfacet på http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)