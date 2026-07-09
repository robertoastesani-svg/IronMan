# IronMan Training Manager

![Status](https://img.shields.io/badge/status-in%20sviluppo%20attivo-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![AI](https://img.shields.io/badge/AI-Ollama%20(gratuita)-orange)

> **Progetto in sviluppo attivo** — nuove funzionalita vengono aggiunte regolarmente.
> Contributi, segnalazioni e idee sono benvenuti!

**Coach virtuale 360° per atleti endurance** — triathlon, maratona, ciclismo, nuoto, forza e benessere.

Pianificazione intelligente degli allenamenti con AI, monitoraggio del carico (TSS/CTL/ATL/TSB), libreria esercizi con video, nutrizione, diario e mappa muscolare anatomica.

**Gratuito e open-source.** Funziona con [Ollama](https://ollama.com) (AI locale, nessun account richiesto) oppure con [Anthropic Claude](https://console.anthropic.com) per chi preferisce un modello cloud.

---

## Funzionalita principali

| Area | Descrizione |
|------|-------------|
| **AI Coach** | Chat con AI per generare e modificare piani di allenamento personalizzati |
| **Piani periodizzati** | Fasi (risveglio, costruzione, consolidamento) con sessioni swim/bike/run/strength |
| **Mappa muscolare** | SVG anatomico interattivo — 15 gruppi muscolari, vista anteriore e posteriore |
| **Libreria esercizi** | Catalogo con descrizioni dettagliate, video YouTube, muscoli coinvolti |
| **Dashboard** | Piano del giorno con esercizi, video, zone del corpo attivate |
| **Nutrizione** | Tracking pasti con stima AI di calorie e macros, target periodizzati |
| **Diario** | Log giornaliero: sonno, energia, stress, umore, RPE |
| **Statistiche** | Zone FC, volume settimanale, Performance Management Chart (PMC) |

## Tech Stack

| Layer | Tecnologia |
|-------|-----------|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.0 (async) |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Frontend | Jinja2 + Bootstrap 5.3 dark theme |
| AI | Ollama (gratuito) oppure Anthropic Claude (cloud) |
| Auth | Session cookies firmati, bcrypt |

---

## Quick Start (3 passaggi)

### 1. Installa Ollama (AI gratuita)

Scarica da [ollama.com](https://ollama.com), poi:

```bash
ollama pull llama3.1:8b
```

Ollama si avvia automaticamente. Nessun account, nessuna API key.

### 2. Clona e configura

```bash
git clone https://github.com/robertoastesani-svg/IronMan.git
cd IronMan
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows
pip install -r requirements.txt
cp .env.example .env
```

Il `.env` di default usa Ollama — non serve modificare nulla.

### 3. Avvia

```bash
uvicorn main:app --reload --port 8000
```

Apri **http://localhost:8000** — al primo avvio crea il tuo account.

---

## Configurazione AI

### Ollama (gratuito, predefinito)

Nessuna configurazione necessaria. Il `.env.example` e' gia' impostato:

```env
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
```

Modelli consigliati (da scaricare con `ollama pull <nome>`):

| Modello | RAM | Qualita | Note |
|---------|-----|---------|------|
| `llama3.1:8b` | ~5 GB | Buona | Default, bilanciato |
| `llama3.1:70b` | ~40 GB | Ottima | Per chi ha GPU potente |
| `mistral:7b` | ~4 GB | Buona | Veloce, buono con JSON |
| `qwen2.5:7b` | ~4 GB | Buona | Ottimo supporto multilingue |

### Anthropic Claude (opzionale, a pagamento)

Per chi preferisce un modello cloud piu' potente:

```env
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

Ottieni la key su [console.anthropic.com](https://console.anthropic.com).

---

## Struttura progetto

```
IronMan/
├── main.py                 # Entry point FastAPI
├── app/
│   ├── config.py           # Settings (da .env)
│   ├── database.py         # Engine SQLAlchemy async
│   ├── models/             # Modelli ORM (User, Activity, TrainingPlan, ...)
│   ├── routers/            # Endpoint API + pagine HTML
│   ├── services/
│   │   ├── ai_provider.py  # Astrazione AI (Ollama / Anthropic)
│   │   ├── ai_coach.py     # Coach AI: piani, chat, analisi
│   │   ├── muscles.py      # 15 gruppi muscolari + risoluzione
│   │   ├── nutrition.py    # Motore nutrizionale periodizzato
│   │   └── sports_science.py # TSS, PMC, zone FC
│   ├── templates/          # Jinja2 (Bootstrap 5 dark)
│   │   └── partials/       # Componenti riutilizzabili (mappa muscolare)
│   └── static/             # CSS, JS
├── scripts/                # Migrazioni DB e seed data
├── requirements.txt
├── .env.example            # Template configurazione
└── LICENSE                 # MIT
```

## Sviluppo

```bash
# Avvia in modalita development con auto-reload
uvicorn main:app --reload --port 8000

# API docs (solo in development)
# http://localhost:8000/api/docs
```

Il database SQLite viene creato automaticamente al primo avvio.

## Licenza

[MIT](LICENSE) — libero di usare, modificare e redistribuire.
