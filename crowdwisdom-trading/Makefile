.PHONY: install test lint seed run pipeline docker-up

install:
	pip install -r requirements.txt

test:
	OPENROUTER_API_KEY=test APIFY_API_TOKEN=test pytest tests/ -v

lint:
	python -c "import ast,os,sys; errors=[]; [errors.append(p+': '+str(e)) for r,d,fs in os.walk('.') for f in fs if f.endswith('.py') for p,e in [(os.path.join(r,f), None)] if not (lambda: ast.parse(open(p).read()))() or False]; print('OK')"

seed:
	python demo_seed.py

run:
	python main.py

pipeline:
	python main.py --pipeline --no-server

docker-up:
	docker compose up --build
