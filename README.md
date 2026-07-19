# Soft-Empower Coding Study

The complete research protocol, run command, and results layout are in
[`EXPERIMENT.md`](EXPERIMENT.md).

## Start the Application

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/study` for the human study. Configure the OpenRouter
key and model in `.env` before running either study phase.
