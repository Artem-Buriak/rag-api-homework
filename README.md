# RAG API

Q&A bot про The Twelve-Factor App methodology. Приймає запит, шукає релевантні фрагменти в документі, повертає відповідь через SSE streaming.

## Стек

- **FastAPI** + Uvicorn — веб сервер
- **sentence-transformers** — локальні embeddings (all-MiniLM-L6-v2)
- **FAISS** — vector search для RAG
- **Qdrant** — semantic cache
- **SQLite** — cost tracking
- **OpenRouter** — LLM провайдер (gpt-4o-mini та інші)

## Запуск

### 1. Встановити залежності

```bash
pip install -r requirements.txt
```

### 2. Створити `.env` файл

```bash
cp .env.example .env
# вставити OPENROUTER_API_KEY
```

### 3. Запустити Qdrant

```bash
docker run -d -p 6333:6333 --name qdrant qdrant/qdrant
```

### 4. Проіндексувати документ

```bash
python scripts/index.py
```

### 5. Запустити сервер

```bash
uvicorn app.main:app --reload
```

## API Keys

| Ключ | Ліміт | Модель |
|------|-------|--------|
| `demo-free` | 5,000 tokens/min | gpt-4o-mini |
| `demo-pro` | 20,000 tokens/min | gpt-4o |
| `demo-enterprise` | 100,000 tokens/min | claude-sonnet-4-5 |

## Endpoints

```
POST /chat/stream       — RAG запит з SSE streaming
GET  /usage/today       — витрати за сьогодні
GET  /usage/breakdown   — розбивка по моделях
GET  /health            — liveness probe
```

## Приклади

```bash
# RAG запит
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-free" \
  -d '{"message": "What is the twelve-factor app?"}'

# Перевірка витрат
curl http://127.0.0.1:8000/usage/today \
  -H "X-API-Key: demo-free"

# Health check
curl http://127.0.0.1:8000/health
```

## Функціональність

- **SSE Streaming** — токени приходять по черзі
- **Semantic cache** — схожі запити повертають відповідь з кешу (Qdrant, threshold 0.80)
- **Multi-provider fallback** — якщо модель недоступна, автоматично переходить на наступну
- **Rate limiting** — token bucket per API key
- **Prompt injection defense** — блокує підозрілі запити, логує в `suspicious_requests.log`
- **Cost tracking** — логує кожен запит в SQLite
# rag-api-homework
