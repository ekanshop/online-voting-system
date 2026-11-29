# VoteEase – Your Vote. Your Voice.

A simple online voting system for a college project.
Built with **only**: Python, FastAPI, HTML, CSS, SQLite and SQLAlchemy.
(No JavaScript, no Jinja2, no frameworks.)

## Folder structure

```
online-voting-system/
├── main.py              <- all routes (pages) of the website
├── database.py          <- connects Python to the SQLite file
├── models.py            <- the 4 database tables
├── auth.py              <- password hashing + "who is logged in" checks
├── database.db          <- created automatically on first run
├── requirements.txt
├── README.md
├── templates/           <- HTML pages with [[PLACEHOLDERS]]
│   ├── _voter_nav.html          (navbar shared by voter pages)
│   ├── _admin_sidebar.html      (sidebar shared by admin pages)
│   ├── index.html
│   ├── register.html
│   ├── register_success.html
│   ├── voter_login.html
│   ├── admin_login.html
│   ├── voter_dashboard.html
│   ├── voter_candidates.html
│   ├── confirmation.html
│   ├── admin_dashboard.html
│   ├── admin_elections.html
│   ├── add_election.html
│   ├── add_candidate.html
│   ├── admin_candidates.html
│   ├── admin_voters.html
│   └── admin_results.html
└── static/
    └── style.css        <- all the styling
```

## How to run

```bash
# 1. open a terminal inside the online-voting-system folder

# 2. (recommended) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac / Linux

# 3. install the libraries
pip install -r requirements.txt

# 4. start the server
uvicorn main:app --reload
```

Open **http://127.0.0.1:8000** in your browser.

## Demo accounts

| Role  | Username | Password   |
|-------|----------|------------|
| Admin | admin    | admin123   |

> **Note:** `admin / admin123` is only a **demo credential** for this college
> project. Never use a password like this on a real website.

Voters create their own account from the "Create Voter Account" button.
A sample election ("College Student Council Election 2026") with three
candidates is created automatically the first time the app starts.

To reset everything, stop the server and delete `database.db`.

## How it works (short version)

* **Pages without Jinja2:** each HTML file in `templates/` contains
  placeholders such as `[[CANDIDATE_CARDS]]`. `main.py` builds the HTML for
  database items in Python and the `render()` function swaps it in.
* **Registration:** the form posts to `POST /register`; FastAPI checks the
  fields, makes sure username/email are unused, hashes the password and saves
  the voter.
* **Login:** after a correct password, the user's id is stored in a signed
  session cookie. Protected pages read it back; `/logout` clears it.
* **Voting:** the VOTE button is a small form that posts to
  `/voter/vote/{candidate_id}`. FastAPI checks login, candidate, election and
  earlier votes, then saves the vote.
* **No double voting:** the `votes` table has
  `UNIQUE(voter_id, election_id)`, so the database itself refuses a second
  vote. The Python code also checks first to show a friendly message.
* **Results:** votes are counted per candidate; percentage =
  `candidate votes / total votes × 100`; CSS bars use that percentage as width.
* **Privacy:** no page shows which candidate a voter chose.
