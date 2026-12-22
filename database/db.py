"""
database/db.py
Single shared SQLAlchemy instance.
Import `db` from here in every model file AND in app.py — never create
a second SQLAlchemy() instance anywhere else, or you'll get circular imports
or duplicate metadata errors.
"""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()