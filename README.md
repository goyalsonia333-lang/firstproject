# AI-Based Smart Allocation Engine for PM Internship Scheme

A web-based AI/ML system that matches students with internship
opportunities using TF-IDF + cosine similarity and a seat-constrained
allocation algorithm.

## Project Structure
See folder structure documentation for details on each file's role.

## Tech Stack
Python, Flask, SQLite, HTML/CSS/JS, Pandas, NumPy, Scikit-learn, Chart.js
# AI-Based Smart Allocation Engine for PM Internship Scheme

A web application that matches students to internships based on skills, CGPA,
location preference, and interests, using a rule-based scoring algorithm.

## Tech Stack

- **Backend:** Flask (Python)
- **Database:** SQLite via Flask-SQLAlchemy
- **Frontend:** Server-rendered HTML templates (Jinja2), internal CSS per page
- **Matching logic:** Custom weighted scoring algorithm (not a trained ML model)
  — see `ml/matching.py` for the exact scoring rules.

## Project Structure

```
smart-allocation-engine/
├── app.py                     # Main Flask app — routes and request handling
├── config.py                  # App configuration (secret key, DB path)
├── seed.py                    # Loads data/internships.csv into the database
├── make_admin.py              # One-off script to create the first admin account
├── requirements.txt
│
├── database/
│   ├── db.py                  # Shared SQLAlchemy instance
│   └── database.db            # SQLite database file (auto-generated)
│
├── models/
│   ├── student.py              # Student table schema + password hashing
│   └── internship.py           # Internship table schema
│
├── ml/
│   ├── matching.py             # Scores a single student-internship pair (0-100)
│   └── allocation.py           # Assigns students to internships using those scores
│
├── data/
│   ├── students.csv             # Sample/test student data (50 rows)
│   └── internships.csv          # Real internship data, loaded via seed.py
│
├── templates/
│   ├── index.html
│   ├── register.html
│   ├── login.html
│   ├── student_dashboard.html
│   ├── complete_profile.html
│   ├── internships.html
│   ├── internship_details.html
│   ├── allocation_results.html
│   └── admin_dashboard.html
│
├── static/
│   ├── css/style.css           # Currently unused — pages use internal <style> blocks
│   └── js/dashboard.js         # Currently unused
│
└── tests/
    ├── test_matching.py         # Unit tests for the scoring algorithm
    └── test_allocation.py       # Unit tests for the allocation algorithm
```

## Setup

1. **Install dependencies**
   ```
   pip install -r requirements.txt
   ```

2. **Load sample internship data into the database**
   ```
   py seed.py
   ```
   This reads `data/internships.csv` and inserts all 50 internships into `database.db`.
   Safe to re-run — it skips internships that already exist.

3. **Create the first admin account**
   ```
   py make_admin.py
   ```
   Default credentials (change them in `make_admin.py` before running if you want your own):
   - Email: `admin@example.com`
   - Password: `admin1234`

   Public registration always creates a `student` account — there is no way to
   self-register as admin, by design.

4. **Run the app**
   ```
   py app.py
   ```
   Visit `http://127.0.0.1:5000` in your browser.

## How It Works

1. A student registers an account (`/register`) with their name, email, phone,
   institute, and password.
2. After logging in, the student completes their profile (`/profile/complete`)
   with branch, CGPA, skills, interests, and preferred location — this is the
   data the matching algorithm actually uses.
3. An admin logs in and visits `/admin/dashboard`, which shows all students,
   all internships, and allocation status.
4. Clicking **Run Allocation**:
   - Scores every eligible student against every internship with an open seat,
     using `ml/matching.py`'s weighted rules (skills 50%, location 15%,
     interests 15%, experience 10%, CGPA margin 10%). Students below an
     internship's minimum CGPA are excluded entirely from that internship.
   - Sorts all student-internship pairs by score, globally, and greedily
     assigns the best available match first, respecting each internship's
     capacity (`ml/allocation.py`).
5. Students can view their result at `/allocation-results` or on their own
   dashboard.

## Running Tests

```
py -m unittest discover tests -v
```

Tests use lightweight fake Student/Internship objects rather than the real
database, so they run independently of whatever data is currently seeded.

## Known Limitations / Possible Future Work

- Matching is rule-based (weighted scoring), not a trained ML model — the
  "AI" in the project name refers to the automated decision-making logic,
  not a neural network or classifier.
- The greedy allocation algorithm assigns the best-scoring pairs first; it
  is not a globally optimal stable matching (unlike, e.g., Gale-Shapley).
- Match scores are computed at allocation time but not persisted — the
  allocation results page shows *what* a student was matched to, not the
  numeric score behind it.
- `static/css/style.css` and `static/js/dashboard.js` are currently unused;
  each page's styling is written as an internal `<style>` block instead.
