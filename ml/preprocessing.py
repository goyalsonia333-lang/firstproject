"""
ml/preprocessing.py - Text and data cleaning for the ML pipeline.

Responsibility:
- Cleans raw skill/interest text (lowercase, remove punctuation,
  standardize synonyms like "ML" -> "machine learning")
- Combines multiple fields (skills + interests) into one text
  string per student/internship, ready for TF-IDF
- Loads student/internship data from the DB into Pandas DataFrames
"""
