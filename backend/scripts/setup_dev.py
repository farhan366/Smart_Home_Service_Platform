"""One-shot DEV setup: python -m scripts.setup_dev --yes
Drops ALL tables, recreates them from the models, then seeds Module 1, 2 & 3 demo data.
WARNING: wipes the database named in DATABASE_URL. Use only for local development.
"""
import sys

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.db.base import Base
from app.db.session import engine
from scripts import seed, seed_demo, seed_module3

if __name__ == "__main__":
    if "--yes" not in sys.argv:
        answer = input(f"This DROPS every table in {engine.url.render_as_string(hide_password=True)}. Type 'yes' to continue: ")
        if answer.strip().lower() != "yes":
            raise SystemExit("Cancelled.")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed.run()
    seed_demo.run()
    seed_module3.run()
    print("Database ready (Modules 1, 2 & 3). Start the API: uvicorn app.main:app --reload")
