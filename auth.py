# auth.py
# ---------------------------------------------------------------
# Everything about passwords and "who is logged in" lives here.
# ---------------------------------------------------------------

from passlib.context import CryptContext
from models import User

# --- PASSWORD HASHING -------------------------------------------
# We never store the real password. We store a "hash":
# a scrambled version that cannot be turned back into the password.
# When the user logs in, we hash what they typed and compare.
# "pbkdf2_sha256" is a safe, well-known hashing method.
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(plain_password):
    """Turn 'mypassword' into a long scrambled text we can store."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password, hashed_password):



    """Return True if the typed password matches the stored hash."""
    return pwd_context.verify(plain_password, hashed_password)


# --- LOGIN CHECKING ---------------------------------------------
# When someone logs in, main.py saves their user id in request.session
# (a small signed cookie in their browser). On every protected page we
# read that id back and find the user in the database.

def get_logged_in_user(request, db):
    """Return the logged-in User, or None if nobody is logged in."""
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    return db.query(User).filter(User.id == user_id).first()


def get_logged_in_voter(request, db):
    """Return the user only if they are a logged-in VOTER."""
    user = get_logged_in_user(request, db)
    if user is not None and user.role == "voter":
        return user
    return None


def get_logged_in_admin(request, db):
    """Return the user only if they are the logged-in ADMIN."""
    user = get_logged_in_user(request, db)
    if user is not None and user.role == "admin":
        return user
    return None
