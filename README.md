# LynHjemmesiden - Lokalt Multi-Agent System

Dette projekt simulerer et lille webbureau med tre agent-roller:

- Agent 1 interviewer kunden og indsamler krav i struktureret JSON.
- Agent 2 genererer en enkel single-page HTML-side ud fra kravene.
- Agent 3 gemmer HTML lokalt og åbner siden i browseren.

## Filer

- `agent1_chatbot.py` - Interviewagent (Ollama model: llama3.1)
- `agent2_coder.py` - Kodeagent (Ollama model: qwen2.5-coder med fallback)
- `main_orchestrator.py` - Samlet pipeline og præsentation i browser
- `web_orchestrator.py` - Webinterface med inputfelt + chatvindue

## Krav

- Python 3.10+
- Ollama installeret og kørende lokalt
- Modeller trukket ned lokalt:
  - `llama3.1`
  - `qwen2.5-coder` (valgfri, men anbefalet)

## Opsætning

1. Opret og aktivér virtuelt miljø.
2. Installer pakker:

```bash
pip install -r requirements.txt
```

3. Start Ollama (hvis ikke allerede aktiv):

```bash
ollama serve
```

4. Træk modeller første gang:

```bash
ollama pull llama3.1
ollama pull qwen2.5-coder
```

## Kør hele flowet

```bash
python main_orchestrator.py
```

Du bliver guidet i terminalen gennem et kort interview. Når data er indsamlet:

1. Agent 2 bygger HTML-koden.
2. Agent 3 gemmer filen som `genereret_hjemmeside.html`.
3. Filen åbnes automatisk i din standardbrowser.

## Kør webinterface (inputfelt + chatvindue)

Hvis du vil bruge en hjemmeside i stedet for terminalen:

```bash
python web_orchestrator.py
```

Åbn derefter:

```text
http://127.0.0.1:5000
```

I webinterfacet kan du:

1. Skrive svar i inputfeltet.
2. Se system- og agentbeskeder i chatvinduet.
3. Få et link til den genererede hjemmeside, når interviewet er færdigt.

## Sådan får du et pænere resultat

Når du svarer i interviewet, så vær lidt mere specifik:

- Branche + målgruppe: "Jeg er tømrer for private boligejere"
- Farver + stemning: "mørkeblå og sand, moderne og rolig"
- Farver der skal undgås: "undgå neonfarver"
- Antal sider: "3 sider" eller "tre sider"

Jo mere præcist du beskriver stemning og farver, jo bedre bliver layout, typografi og farvevalg.

## Fejlfinding

- Hvis du får model-fejl, tjek at Ollama kører og at modellen er installeret.
- Hvis browseren ikke åbner automatisk, kan du åbne den genererede fil manuelt i projektmappen.
