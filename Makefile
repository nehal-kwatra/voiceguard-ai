.PHONY: install test run demo demo-run live-integration live-benchmark compose-up compose-down

install:
	.venv/Scripts/python.exe -m pip install --require-hashes -r requirements-dev.lock

test:
	.venv/Scripts/python.exe -m pytest

run:
	.venv/Scripts/python.exe -m uvicorn src.main:app --reload

demo:
	docker compose up --build --abort-on-container-exit --exit-code-from demo demo worker frontend

demo-run:
	docker compose up --build --abort-on-container-exit --exit-code-from demo demo worker frontend

benchmark:
	.venv/Scripts/python.exe scripts/load_test.py --calls 1000

live-integration:
	set VOICEGUARD_LIVE_INTEGRATION=1&& set DATABASE_URL=postgresql://voiceguard:voiceguard@localhost:5432/voiceguard&& set REDIS_URL=redis://localhost:6379/0&& .venv/Scripts/python.exe -m pytest tests/integration/test_live_services.py -q

live-benchmark:
	.venv/Scripts/python.exe scripts/live_load_test.py --calls 100

compose-up:
	docker compose up --build

compose-down:
	docker compose down
