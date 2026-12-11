test:      ; python -m unittest tests.test_platform -v
e2e:       ; python tests/e2e.py
run:       ; MSY_SECRET_KEY=$${MSY_SECRET_KEY:?} python manage.py serve
backup:    ; python manage.py backup
