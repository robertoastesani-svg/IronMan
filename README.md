# IronMan Training Manager

Coach virtuale 360° per atleti endurance — triathlon, maratona, ciclismo, nuoto.

Pianificazione intelligente degli allenamenti con AI (Claude), monitoraggio del carico (TSS/CTL/ATL/TSB), libreria esercizi con video, nutrizione, diario e mappa muscolare anatomica.

## Funzionalita

- **AI Coach** — Chat con Claude per generare e modificare piani di allenamento personalizzati
- **Piani periodizzati** — Fasi (risveglio, costruzione, consolidamento) con sessioni giornaliere swim/bike/run/strength
- **Mappa muscolare** — SVG anatomico interattivo (15 gruppi muscolari, vista anteriore e posteriore)
- **Libreria esercizi** — Catalogo con descrizioni, video YouTube, muscoli coinvolti
- **Dashboard** — Piano del giorno, esercizi dettagliati, zone del corpo, metriche PMC
- **Nutrizione** — Tracking pasti, alimenti, ricette con analisi AI
- **Diario** — Log giornaliero con note, umore, metriche soggettive
- **Statistiche** — Zone di frequenza cardiaca, volume settimanale, carico di allenamento

## Tech Stack

| Layer | Tecnologia |
|-------|-----------|
| Backend | Python 3.11+, FastAPI 0.111, SQLAlchemy 2.0 (async) |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Frontend | Jinja2 templates, Bootstrap 5.3 (dark theme) |
| AI | Anthropic Claude API |
| Auth | JWT session cookies, bcrypt |

## Quick Start

### 1. Clona e installa

```bash
git clone https://github.com/YOUR_USERNAME/IronMan.git
cd IronMan
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows
pip install -r requirements.txt
```

### 2. Configura

```bash
cp .env.example .env
```

Modifica `.env` e aggiungi la tua API key Anthropic:

```
ANTHROPIC_API_KEY=sk-ant-...
SECRET_KEY=genera-una-chiave-random-qui
```

### 3. Avvia

```bash
uvicorn main:app --reload --port 8000
```

Apri http://localhost:8000 — al primo avvio verra chiesto di creare un account.

## Struttura progetto

```
IronMan/
├── main.py                 # Entry point FastAPI
├── app/
│   ├── config.py           # Settings (da .env)
│   ├── database.py         # Engine SQLAlchemy async
│   ├── models/             # Modelli ORM
│   ├── routers/            # Endpoint API + pagine HTML
│   ├── services/           # Business logic (AI coach, nutrizione, muscoli)
│   ├── templates/          # Jinja2 templates
│   │   └── partials/       # Componenti riutilizzabili (muscle map)
│   └── static/             # CSS, JS
├── scripts/                # Migrazioni e seed data
├── requirements.txt
├── .env.example
└── LICENSE
```

## AI Coach

Il Coach AI usa Claude per:
- Generare piani di allenamento completi basati su obiettivo, livello e disponibilita
- Aggiungere/rimuovere esercizi dalle sessioni mantenendo il contesto
- Analizzare il carico di allenamento e suggerire aggiustamenti
- Suggerire i muscoli attivati per ogni sessione

Richiede una [API key Anthropic](https://console.anthropic.com/).

## Screenshot

*Coming soon*

## Licenza

[MIT](LICENSE) — libero di usare, modificare e redistribuire.
