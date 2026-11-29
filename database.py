# database.py
# ---------------------------------------------------------------
# This file connects our Python code to the SQLite database.
# SQLite stores everything in ONE normal file (database.db).
# SQLAlchemy lets us talk to that file using Python classes
# instead of writing raw SQL.
# ---------------------------------------------------------------

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Find the folder where this file lives, so database.db is always
# created inside the project folder (no matter where you run from).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# The address of our database. "sqlite:///" means "use a SQLite file".
DATABASE_URL = "sqlite:///" + os.path.join(BASE_DIR, "database.db")

# The engine is the actual connection to the database file.
# check_same_thread=False is needed because FastAPI may use
# different threads for different requests.
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# SessionLocal is a "factory" that gives us a database session.
# A session is like a conversation with the database:
# we add / read / delete things, then call commit() to save.
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

# Base is the parent class of all our table classes (see models.py).
Base = declarative_base()


def get_db():
    """Gives a database session to a route, and closes it afterwards.

    FastAPI calls this automatically when a route has:
        db: Session = Depends(get_db)
    """
    db = SessionLocal()
    try:
        yield db      # the route uses the session here
    finally:
        db.close()    # always close it when the route is finished
