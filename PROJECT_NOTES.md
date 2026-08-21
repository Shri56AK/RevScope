# RevScope — Project Notes

## Portfolio positioning

RevScope is intended to demonstrate GTM / RevOps product thinking plus practical software engineering.

## Core story

A GTM team needs to answer four questions quickly:

1. Which accounts deserve attention?
2. Why are they high priority?
3. What should happen next?
4. What revenue is realistically represented by the current pipeline?

RevScope answers these with explainable scoring, stage-aware actions, probability-weighted pipeline and scenario forecasts.

## Key implementation choices

- Flask REST API + SQLite for a low-friction local demo.
- Vanilla HTML/CSS/JavaScript to keep the product easy to inspect.
- No external AI or paid API dependencies.
- ICP scoring is a normalized weighted heuristic.
- Stage probabilities are explicit assumptions.
- Stage changes automatically create activity events.
- Input validation is enforced server-side.
- Forecast scenarios are monotonic: Conservative ≤ Expected ≤ Optimistic.

## Interview talking points

- Explainable account prioritization rather than a black-box score.
- Revenue impact of stage movement.
- Why weighted pipeline differs from raw pipeline.
- Why forecasts need visible assumptions.
- Why SQLite is appropriate for a portfolio demo but not a multi-user production system.
- How the persistence layer could move to PostgreSQL.
