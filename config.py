"""
config.py - Central configuration file for the project.

Responsibility:
- Stores settings like the SQLite database path, secret key for
  sessions, debug mode flag, and any tunable constants
  (e.g., scoring weights, top-N recommendations count)
- Keeping these in one file means you change a setting once,
  not hunt through the whole codebase
"""
"""
config.py
Central app configuration. app.py loads this via app.config.from_object(Config).
"""

import os

# Absolute path to the project root, so the SQLite path works
# no matter where you run `python app.py` from.
BASEDIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Used for session cookies (login) and flash() messages.
    # In a real deployment, set this via an environment variable instead
    # of hardcoding it — e.g. os.environ.get('SECRET_KEY').
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-this-before-submission')

    # Points at your existing database/database.db file.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(BASEDIR, 'database', 'database.db')
    )

    # Disables a feature that tracks every object change for signals —
    # not needed here and just adds overhead.
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Flask debug mode: auto-reloads on code changes, shows detailed error pages.
    # Set to False before submitting/deploying.
    DEBUG = True