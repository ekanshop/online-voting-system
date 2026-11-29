# main.py
# ---------------------------------------------------------------
# This is the MAIN file. It contains every page (route) of VoteEase.
#
# How a page works in this project (no Jinja2, no JavaScript):
#   1. The browser asks for a URL, e.g. /voter/dashboard
#   2. FastAPI runs the Python function linked to that URL
#   3. The function reads from the database
#   4. It builds the HTML for the database items (cards, table rows)
#   5. It puts that HTML into a template file by replacing
#      placeholders like [[CANDIDATE_CARDS]]
#   6. The finished HTML page is sent back to the browser
# ---------------------------------------------------------------

import os
import re
import html
from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import engine, SessionLocal, get_db, Base
from models import User, Election, Candidate, Vote
from auth import (hash_password, verify_password,
                  get_logged_in_voter, get_logged_in_admin)

# ---------------------------------------------------------------
# SETUP
# ---------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

# Create the tables in database.db if they do not exist yet.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="VoteEase")

# SessionMiddleware gives every browser a small SIGNED cookie.
# We store the logged-in user's id inside it (request.session).
# The secret_key is used to sign the cookie so it cannot be faked.
# (For a real website you would keep this key secret.)
app.add_middleware(SessionMiddleware, secret_key="voteease-demo-secret-key")

# Make the /static folder available so pages can load style.css
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


# ---------------------------------------------------------------
# SMALL HELPER FUNCTIONS
# ---------------------------------------------------------------

def read_file(filename):
    """Read a template file from the templates folder and return its text."""
    path = os.path.join(TEMPLATES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def render(filename, **values):
    """Load a template and fill in its [[PLACEHOLDERS]].

    Example: render("x.html", TITLE="Hi") replaces [[TITLE]] with Hi.
    Placeholders we do not fill become empty text.
    """
    page = read_file(filename)

    # Shared pieces (navbar / sidebar) are kept in their own small files.
    page = page.replace("[[ADMIN_SIDEBAR]]", read_file("_admin_sidebar.html"))
    page = page.replace("[[VOTER_NAV]]", read_file("_voter_nav.html"))

    # Replace every [[NAME]] with the matching value in one pass.
    def fill(match):
        key = match.group(1)
        return str(values.get(key, ""))

    page = re.sub(r"\[\[(\w+)\]\]", fill, page)
    return HTMLResponse(page)


def safe(text):
    """Make text safe to put inside HTML.

    If a user types <script> as their name, this turns it into harmless
    text so it cannot break (or attack) our page.
    """
    if text is None:
        return ""
    return html.escape(str(text))


def alert(text, kind="error"):
    """Build a coloured message box. kind is 'error' or 'success'."""
    return '<div class="alert alert-' + kind + '">' + safe(text) + '</div>'


def go(url):
    """Send the browser to another page (a redirect)."""
    # 303 makes the browser use GET on the new page, which is what we want
    # after a form (POST) has been submitted.
    return RedirectResponse(url, status_code=303)


# ---------------------------------------------------------------
# SAMPLE DATA (runs every time the app starts, only adds if missing)
# ---------------------------------------------------------------

def create_sample_data():
    db = SessionLocal()

    # 1. Demo admin account
    admin = db.query(User).filter(User.username == "admin").first()
    if admin is None:
        admin = User(
            name="Administrator",
            username="admin",
            email="admin@voteease.local",
            password=hash_password("admin123"),   # stored as a hash
            role="admin",
        )
        db.add(admin)

    # 2. Sample election with three candidates (only if no elections exist)
    if db.query(Election).count() == 0:
        election = Election(
            name="College Student Council Election 2026",
            description="Vote for your preferred candidate for the Student Council.",
            start_date="2026-10-01",
            end_date="2026-12-31",
        )
        db.add(election)
        db.commit()   # commit now so the election gets its id number

        db.add(Candidate(name="Aarav Mehta", party="Independent",
                         description="Working for better student facilities.",
                         election_id=election.id))
        db.add(Candidate(name="Riya Sharma", party="Student Unity Party",
                         description="Focused on student activities.",
                         election_id=election.id))
        db.add(Candidate(name="Karan Singh", party="Progress Alliance",
                         description="Focused on improving campus life.",
                         election_id=election.id))

    db.commit()
    db.close()


create_sample_data()


# ===============================================================
#  PUBLIC PAGES
# ===============================================================

@app.get("/", response_class=HTMLResponse)
def home_page():
    return render("index.html")


# ---------------- Voter registration ----------------

@app.get("/register", response_class=HTMLResponse)
def register_page():
    return render("register.html")


# Form(...) tells FastAPI: "read this value from the submitted HTML form".
# The names (name, username, ...) must match the name="..." of the
# <input> tags in register.html.
@app.post("/register", response_class=HTMLResponse)
def register_submit(
    name: str = Form(...),
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
):
    name = name.strip()
    username = username.strip()
    email = email.strip().lower()

    # Helper: show the form again with an error, keeping what they typed.
    def show_error(message):
        return render("register.html",
                      MESSAGE=alert(message),
                      NAME=safe(name),
                      USERNAME=safe(username),
                      EMAIL=safe(email))

    # Validation is done here in Python (no JavaScript).
    if name == "" or username == "" or email == "":
        return show_error("Please fill in all fields.")

    if len(password) < 6:
        return show_error("Password must be at least 6 characters.")

    if password != confirm_password:
        return show_error("Passwords do not match.")

    if db.query(User).filter(User.username == username).first() is not None:
        return show_error("That username is already taken.")

    if db.query(User).filter(User.email == email).first() is not None:
        return show_error("An account with that email already exists.")

    # Everything is fine: save the new voter (with a HASHED password).
    new_voter = User(
        name=name,
        username=username,
        email=email,
        password=hash_password(password),
        role="voter",
    )
    db.add(new_voter)
    db.commit()

    return render("register_success.html")


# ---------------- Voter login / logout ----------------

@app.get("/voter/login", response_class=HTMLResponse)
def voter_login_page():
    return render("voter_login.html")


@app.post("/voter/login", response_class=HTMLResponse)
def voter_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip(),
                                 User.role == "voter").first()

    if user is None or not verify_password(password, user.password):
        return render("voter_login.html",
                      MESSAGE=alert("Invalid username or password."))

    # LOGIN: remember this user in the session cookie.
    request.session.clear()
    request.session["user_id"] = user.id
    return go("/voter/dashboard")


@app.get("/logout")
def logout(request: Request):
    # LOGOUT: wipe everything stored in the session.
    request.session.clear()
    return go("/")


# ---------------- Admin login ----------------

@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page():
    return render("admin_login.html")


@app.post("/admin/login", response_class=HTMLResponse)
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip(),
                                 User.role == "admin").first()

    if user is None or not verify_password(password, user.password):
        return render("admin_login.html",
                      MESSAGE=alert("Invalid username or password."))

    request.session.clear()
    request.session["user_id"] = user.id
    return go("/admin/dashboard")


# ===============================================================
#  VOTER PAGES  (every one starts by checking the voter is logged in)
# ===============================================================

@app.get("/voter/dashboard", response_class=HTMLResponse)
def voter_dashboard(request: Request, db: Session = Depends(get_db)):
    voter = get_logged_in_voter(request, db)
    if voter is None:
        return go("/voter/login")

    elections = db.query(Election).all()

    # Build one card of HTML for every election in the database.
    cards = ""
    for election in elections:
        # Has this voter already voted in this election?
        old_vote = db.query(Vote).filter(Vote.voter_id == voter.id,
                                         Vote.election_id == election.id).first()
        if old_vote is None:
            status = '<span class="badge badge-pending">Not Voted</span>'
        else:
            status = '<span class="badge badge-done">Already Voted</span>'

        cards += (
            '<div class="card election-card">'
            '<h3>' + safe(election.name) + '</h3>'
            '<p class="muted">' + safe(election.start_date) + ' to ' + safe(election.end_date) + '</p>'
            '<p>' + safe(election.description) + '</p>'
            + status +
            '<a class="btn btn-primary" href="/voter/election/' + str(election.id) + '">View Candidates</a>'
            '</div>'
        )

    if cards == "":
        cards = '<p class="muted">No elections are available right now.</p>'

    return render("voter_dashboard.html",
                  VOTER_NAME=safe(voter.name),
                  ELECTION_CARDS=cards)


@app.get("/voter/election/{election_id}", response_class=HTMLResponse)
def voter_candidates(election_id: int, request: Request, msg: str = "",
                     db: Session = Depends(get_db)):
    voter = get_logged_in_voter(request, db)
    if voter is None:
        return go("/voter/login")

    election = db.get(Election, election_id)
    if election is None:
        return go("/voter/dashboard")

    candidates = db.query(Candidate).filter(Candidate.election_id == election.id).all()

    old_vote = db.query(Vote).filter(Vote.voter_id == voter.id,
                                     Vote.election_id == election.id).first()
    already_voted = old_vote is not None

    # Message at the top of the page
    message = ""
    if already_voted:
        message = alert("You have already voted in this election.", "success")
    elif msg == "already":
        message = alert("You have already voted in this election.")

    # Build one card per candidate, using data from the database.
    cards = ""
    for candidate in candidates:
        first_letter = candidate.name[0].upper() if candidate.name else "?"

        if already_voted:
            vote_button = '<span class="badge badge-done">Voting closed for you</span>'
        else:
            # A normal HTML form: pressing the button sends a POST request
            # to /voter/vote/<candidate id>.
            vote_button = (
                '<form method="post" action="/voter/vote/' + str(candidate.id) + '">'
                '<button class="btn btn-primary" type="submit">VOTE</button>'
                '</form>'
            )

        cards += (
            '<div class="candidate-card">'
            '<div class="avatar">' + safe(first_letter) + '</div>'
            '<h3>' + safe(candidate.name) + '</h3>'
            '<p class="party">' + safe(candidate.party) + '</p>'
            '<p class="candidate-desc">"' + safe(candidate.description) + '"</p>'
            + vote_button +
            '</div>'
        )

    if cards == "":
        cards = '<p class="muted">No candidates have been added to this election yet.</p>'

    return render("voter_candidates.html",
                  VOTER_NAME=safe(voter.name),
                  ELECTION_NAME=safe(election.name),
                  ELECTION_DESCRIPTION=safe(election.description),
                  MESSAGE=message,
                  CANDIDATE_CARDS=cards)


@app.post("/voter/vote/{candidate_id}")
def cast_vote(candidate_id: int, request: Request, db: Session = Depends(get_db)):
    # Check 1: is the voter logged in?
    voter = get_logged_in_voter(request, db)
    if voter is None:
        return go("/voter/login")

    # Check 2: does the candidate exist?
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        return go("/voter/dashboard")

    # Check 3: does the candidate's election exist?
    election = db.get(Election, candidate.election_id)
    if election is None:
        return go("/voter/dashboard")

    # Check 4: has this voter already voted in this election?
    old_vote = db.query(Vote).filter(Vote.voter_id == voter.id,
                                     Vote.election_id == election.id).first()
    if old_vote is not None:
        return go("/voter/election/" + str(election.id) + "?msg=already")

    # Everything is OK: save the vote.
    new_vote = Vote(voter_id=voter.id,
                    candidate_id=candidate.id,
                    election_id=election.id)
    db.add(new_vote)

    try:
        db.commit()
    except IntegrityError:
        # SAFETY NET: if two requests arrive at the same moment, the
        # database UNIQUE(voter_id, election_id) rule still rejects the
        # second vote. We undo it and show the "already voted" message.
        db.rollback()
        return go("/voter/election/" + str(election.id) + "?msg=already")

    return go("/voter/confirmation")


@app.get("/voter/confirmation", response_class=HTMLResponse)
def vote_confirmation(request: Request, db: Session = Depends(get_db)):
    voter = get_logged_in_voter(request, db)
    if voter is None:
        return go("/voter/login")
    # Note: we deliberately do NOT show who the voter voted for.
    return render("confirmation.html")


# ===============================================================
#  ADMIN PAGES  (every one starts by checking the admin is logged in)
# ===============================================================

@app.get("/admin/dashboard", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    total_voters = db.query(User).filter(User.role == "voter").count()
    total_elections = db.query(Election).count()
    total_candidates = db.query(Candidate).count()
    total_votes = db.query(Vote).count()

    return render("admin_dashboard.html",
                  TOTAL_VOTERS=total_voters,
                  TOTAL_ELECTIONS=total_elections,
                  TOTAL_CANDIDATES=total_candidates,
                  TOTAL_VOTES=total_votes)


# ---------------- Elections ----------------

@app.get("/admin/elections", response_class=HTMLResponse)
def admin_elections(request: Request, msg: str = "", db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    message = ""
    if msg == "created":
        message = alert("Election created successfully.", "success")

    rows = ""
    for election in db.query(Election).all():
        how_many = db.query(Candidate).filter(Candidate.election_id == election.id).count()
        rows += (
            '<tr>'
            '<td>' + safe(election.name) + '</td>'
            '<td>' + safe(election.description) + '</td>'
            '<td>' + safe(election.start_date) + '</td>'
            '<td>' + safe(election.end_date) + '</td>'
            '<td>' + str(how_many) + '</td>'
            '</tr>'
        )
    if rows == "":
        rows = '<tr><td colspan="5">No elections yet.</td></tr>'

    return render("admin_elections.html", MESSAGE=message, ELECTION_ROWS=rows)


@app.get("/admin/elections/add", response_class=HTMLResponse)
def add_election_page(request: Request, db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")
    return render("add_election.html")


@app.post("/admin/elections/add", response_class=HTMLResponse)
def add_election_submit(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    start_date: str = Form(...),
    end_date: str = Form(...),
    db: Session = Depends(get_db),
):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    name = name.strip()
    description = description.strip()

    def show_error(message):
        return render("add_election.html",
                      MESSAGE=alert(message),
                      NAME=safe(name),
                      DESCRIPTION=safe(description),
                      START_DATE=safe(start_date),
                      END_DATE=safe(end_date))

    if name == "":
        return show_error("Election name cannot be empty.")

    # Dates look like 2026-10-01, so comparing them as text works fine.
    if end_date < start_date:
        return show_error("End date cannot be before the start date.")

    election = Election(name=name, description=description,
                        start_date=start_date, end_date=end_date)
    db.add(election)
    db.commit()

    return go("/admin/elections?msg=created")


# ---------------- Candidates ----------------

@app.get("/admin/candidates", response_class=HTMLResponse)
def admin_candidates(request: Request, msg: str = "", db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    message = ""
    if msg == "added":
        message = alert("Candidate added successfully.", "success")
    elif msg == "deleted":
        message = alert("Candidate deleted.", "success")

    rows = ""
    for candidate in db.query(Candidate).all():
        election = db.get(Election, candidate.election_id)
        election_name = election.name if election is not None else "(deleted election)"
        rows += (
            '<tr>'
            '<td>' + safe(candidate.name) + '</td>'
            '<td>' + safe(candidate.party) + '</td>'
            '<td>' + safe(election_name) + '</td>'
            '<td>'
            # A plain HTML form: clicking Delete sends a POST request.
            '<form method="post" action="/admin/candidates/delete/' + str(candidate.id) + '">'
            '<button class="btn btn-danger btn-small" type="submit">Delete</button>'
            '</form>'
            '</td>'
            '</tr>'
        )
    if rows == "":
        rows = '<tr><td colspan="4">No candidates yet.</td></tr>'

    return render("admin_candidates.html", MESSAGE=message, CANDIDATE_ROWS=rows)


def build_election_options(db, selected_id=0):
    """Build <option> tags for the election drop-down list."""
    options = ""
    for election in db.query(Election).all():
        selected = ' selected' if election.id == selected_id else ''
        options += ('<option value="' + str(election.id) + '"' + selected + '>'
                    + safe(election.name) + '</option>')
    return options


@app.get("/admin/candidates/add", response_class=HTMLResponse)
def add_candidate_page(request: Request, db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    message = ""
    if db.query(Election).count() == 0:
        message = alert("Please create an election first.")

    return render("add_candidate.html",
                  MESSAGE=message,
                  ELECTION_OPTIONS=build_election_options(db))


@app.post("/admin/candidates/add", response_class=HTMLResponse)
def add_candidate_submit(
    request: Request,
    name: str = Form(...),
    party: str = Form(""),
    description: str = Form(""),
    election_id: int = Form(...),
    db: Session = Depends(get_db),
):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    name = name.strip()

    def show_error(message):
        return render("add_candidate.html",
                      MESSAGE=alert(message),
                      NAME=safe(name),
                      PARTY=safe(party),
                      DESCRIPTION=safe(description),
                      ELECTION_OPTIONS=build_election_options(db, election_id))

    if name == "":
        return show_error("Candidate name cannot be empty.")

    if db.get(Election, election_id) is None:
        return show_error("Please choose a valid election.")

    candidate = Candidate(name=name, party=party.strip(),
                          description=description.strip(),
                          election_id=election_id)
    db.add(candidate)
    db.commit()

    return go("/admin/candidates?msg=added")


@app.post("/admin/candidates/delete/{candidate_id}")
def delete_candidate(candidate_id: int, request: Request, db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    candidate = db.get(Candidate, candidate_id)
    if candidate is not None:
        # First remove any votes for this candidate, then the candidate.
        db.query(Vote).filter(Vote.candidate_id == candidate.id).delete()
        db.delete(candidate)
        db.commit()

    return go("/admin/candidates?msg=deleted")


# ---------------- Voters ----------------

@app.get("/admin/voters", response_class=HTMLResponse)
def admin_voters(request: Request, db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    rows = ""
    for voter in db.query(User).filter(User.role == "voter").all():
        registered = voter.created_at.strftime("%d %b %Y") if voter.created_at else "-"
        rows += (
            '<tr>'
            '<td>' + safe(voter.name) + '</td>'
            '<td>' + safe(voter.username) + '</td>'
            '<td>' + safe(voter.email) + '</td>'
            '<td>' + registered + '</td>'
            '</tr>'
        )
    if rows == "":
        rows = '<tr><td colspan="4">No voters have registered yet.</td></tr>'

    # Note: this page never shows WHO a voter voted for.
    return render("admin_voters.html", VOTER_ROWS=rows)


# ---------------- Results ----------------

@app.get("/admin/results", response_class=HTMLResponse)
def admin_results(request: Request, election_id: int = 0,
                  db: Session = Depends(get_db)):
    admin = get_logged_in_admin(request, db)
    if admin is None:
        return go("/admin/login")

    elections = db.query(Election).all()
    if len(elections) == 0:
        return render("admin_results.html",
                      ELECTION_OPTIONS="",
                      RESULTS_HTML='<p class="muted">No elections yet.</p>')

    # Use the chosen election, or the first one if nothing was chosen.
    chosen = db.get(Election, election_id)
    if chosen is None:
        chosen = elections[0]

    candidates = db.query(Candidate).filter(Candidate.election_id == chosen.id).all()

    # Count the votes of every candidate.
    results = []
    total_votes = 0
    for candidate in candidates:
        count = db.query(Vote).filter(Vote.candidate_id == candidate.id).count()
        results.append([candidate, count])
        total_votes += count

    # Put the candidate with the most votes first.
    results.sort(key=lambda item: item[1], reverse=True)

    # Build one result row (with a CSS bar) for each candidate.
    rows = ""
    for candidate, count in results:
        if total_votes > 0:
            percent = round(count * 100 / total_votes, 1)   # votes / total * 100
        else:
            percent = 0

        rows += (
            '<div class="result-row">'
            '<div class="result-top">'
            '<strong>' + safe(candidate.name) + '</strong>'
            '<span>' + str(count) + ' votes &middot; ' + str(percent) + '%</span>'
            '</div>'
            '<div class="bar-track">'
            '<div class="bar-fill" style="width: ' + str(percent) + '%;"></div>'
            '</div>'
            '<p class="muted">' + safe(candidate.party) + '</p>'
            '</div>'
        )

    if rows == "":
        rows = '<p class="muted">This election has no candidates yet.</p>'

    results_html = ('<h2>' + safe(chosen.name) + '</h2>'
                    '<p class="muted">Total votes: ' + str(total_votes) + '</p>'
                    + rows)

    return render("admin_results.html",
                  ELECTION_OPTIONS=build_election_options(db, chosen.id),
                  RESULTS_HTML=results_html)
