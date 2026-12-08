# SalesBrain AI

**A B2B sales intelligence backend that helps Indian field sales teams decide who to call and what to say.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-83_passed-brightgreen)

## Live Demo

- **Demo app:** https://sagarsagun.github.io/SalesBrain_demo/
- **Backend API:** https://salesbrain-ai.onrender.com ([health check](https://salesbrain-ai.onrender.com/health))

> The backend runs on Render's free tier and may take 30-60 seconds to wake up.

## The Problem

Insurance agents often call the wrong prospects and don't know how to open the conversation. The proposal data they work with is messy and full of sensitive personal information.

## What It Does

- **Ingests** insurance proposals in JSON format
- **Validates and cleans** data using Pydantic schemas
- **Masks PII:** mobile, email, annual income, nominee name, health declarations
- **Scores risk** (LOW / MEDIUM / HIGH) using rule-based logic and decides **CALL / DEFER / DO_NOT_CALL**
- **Generates a pre-call brief** with a natural opening line using an LLM

> Risk scoring is rule-based. It is not a trained ML model.

## How It Works

```mermaid
flowchart LR
    A[Upload Proposal JSON] --> B[Schema Validation]
    B --> C[Cleaning + PII Masking]
    C --> D[Normalization]
    D --> E[Rule-Based Risk Score]
    E --> F[Call Decision]
    F --> G[LLM Pre-Call Brief]
```

## Example

*Illustrative example of the output shape:*

```text
Risk: MEDIUM
Decision: CALL
Brief: Prospect is a salaried professional exploring term cover.
Opening line: "Hi, I'm calling about the term plan you recently looked at. Is this a good time?"
```

## Tech Stack

| Layer | Tools |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| LLM | Groq API (`llama-3.3-70b-versatile`), called server-side |
| Deployment | Docker, Render (backend), GitHub Pages (frontend) |
| Testing | Pytest |
| Frontend | HTML, JavaScript (single-page demo) |

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/upload-proposal` | Upload proposal data |
| POST | `/run-pipeline` | Run validation, cleaning, scoring and decision |
| POST | `/generate-brief` | Generate LLM pre-call brief |

## Project Structure

```text
salesbrain-ingestion/
├── app/
│   ├── api.py                  # FastAPI routes
│   ├── main.py                 # Ingestion script (Redis publisher)
│   ├── models/event_schema.py  # Pydantic schemas
│   ├── preprocessing/
│   │   ├── cleaner.py          # Cleaning + PII masking
│   │   └── normalizer.py       # Field normalization
│   ├── connectors/json_connector.py
│   └── queue/redis_publisher.py
├── tests/                      # Pytest suite
├── Dockerfile
├── render.yaml
├── requirements.txt
└── .env.example
```

## Getting Started

```bash
git clone https://github.com/sagarsagun/SalesBrain_AI.git
cd SalesBrain_AI
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                              # Windows: copy .env.example .env
# add your GROQ_API_KEY to .env
uvicorn app.api:app --host 0.0.0.0 --port 8000 --reload
```

Run tests with `pytest` (83 passed, 1 skipped). Never commit your `.env` file.

## Engineering Highlights

- **PII masking layer** for contact, financial and health fields
- **Schema validation** with Pydantic before any processing
- **Server-side LLM calls**, so the API key never reaches the browser
- **83 automated tests** covering the API, pipeline, cleaner, normalizer, schema and connector
- **Dockerized deployment** on Render

Current status: working end-to-end prototype. Proposals are stored in memory for the demo.

## Roadmap

Planned, not part of the current API:

- RAG with FAISS for context-aware briefs
- Redis queue integration in the API
- Trained scoring models (e.g. XGBoost)
- WhatsApp bot and React dashboard

## Author

**Sagun Sagar**
[GitHub](https://github.com/sagarsagun) | [LinkedIn](https://www.linkedin.com/in/sagun-sagar-0274922bb)
