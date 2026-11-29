# models.py
# ---------------------------------------------------------------
# Each class below is ONE table in the database.
# Each variable inside a class is ONE column of that table.
# ---------------------------------------------------------------

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint
from database import Base


class User(Base):
    """Table 'users': holds both voters and the admin."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    username = Column(String, unique=True, nullable=False)   # no two users share a username
    email = Column(String, unique=True, nullable=False)      # no two users share an email
    password = Column(String, nullable=False)                # stores the HASH, never the real password
    role = Column(String, nullable=False)                    # "voter" or "admin"
    created_at = Column(DateTime, default=datetime.now)      # registration date


class Election(Base):
    """Table 'elections'."""
    __tablename__ = "elections"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String)
    start_date = Column(String)    # saved as text like "2026-10-01"
    end_date = Column(String)


class Candidate(Base):
    """Table 'candidates': every candidate belongs to one election."""
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    party = Column(String)
    description = Column(String)
    election_id = Column(Integer, nullable=False)   # which election this candidate is standing in


class Vote(Base):
    """Table 'votes': one row = one vote."""
    __tablename__ = "votes"

    id = Column(Integer, primary_key=True, index=True)
    voter_id = Column(Integer, nullable=False)
    candidate_id = Column(Integer, nullable=False)
    election_id = Column(Integer, nullable=False)

    # THIS IS THE RULE THAT STOPS DOUBLE VOTING:
    # the pair (voter_id, election_id) can only appear ONCE in the table.
    # If we try to insert a second vote by the same voter in the same
    # election, the database itself refuses and raises an error.
    __table_args__ = (
        UniqueConstraint("voter_id", "election_id", name="one_vote_per_election"),
    )
