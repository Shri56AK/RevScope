# Contributing

## Development

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Run tests before opening a pull request:

```bash
python -m pytest -q
```

## Guidelines

- Keep business logic deterministic and testable.
- Add tests for scoring, forecasting and API changes.
- Avoid hard-coded secrets.
- Keep synthetic demo data clearly labeled.
- Update README documentation when behavior changes.
