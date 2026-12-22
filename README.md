# Delivery receiving

`app.py` contains the API and in-memory storage. `tests/test_api.py` contains API tests. Each delivery holds its invoice and scans. Data resets on restart. The service uses one process and expects sequential requests. Summary generation loops over the scans and sorts SKUs.

## Run

With Docker:

```sh
docker build -t delivery-receiving .
docker run --rm -p 8000:8000 delivery-receiving
```

Or locally with uv and Python 3.10+:

```sh
uv sync --locked
uv run --locked uvicorn app:app --host 0.0.0.0 --port 8000
```

## Test

```sh
uv run --locked python -m pytest -q
```

## Example

```sh
curl --json '{"scan_id":"R1","sku":"A1","quantity":3}' http://localhost:8000/deliveries/D-101/scans
curl http://localhost:8000/deliveries/D-101/summary
```

I checked whether a plain Pydantic `int` rejects booleans. It converted `True` to `1`, so I used `strict=True` for `quantity`. The tests check that `true` and `2.0` return 422 and leave the summary unchanged.
