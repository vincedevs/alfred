---
name: analysing-data-and-ml
description: How to explore a dataset (EDA) and train a sound machine-learning model on it with scikit-learn, delivered as code, dependencies, run instructions and documented results. Use when the user asks to analyse, explore or find patterns in data, or to train, build, fit or evaluate a model, predict or classify something, or build an ML pipeline.
---

# Analysing data and machine learning

Work in the project folder. The data is usually in the user's files: use the original
file (its path is the `file` in list_documents), never the extracted text. Do every step
in code you keep, so the result can be run again; never estimate a number you can compute.

## 1. Set up

- A uv project: `uv init --bare`, then `uv add pandas scikit-learn matplotlib joblib`
  (plus `openpyxl` for Excel). Run everything with `uv run`.
- scikit-learn only. Go further (PyTorch, neural networks) only if the user asks, or the
  data needs it (images, audio, raw text) and scikit-learn can't do it; then say it's
  heavy on the Pi (a large download, slow training), `uv add torch` from PyPI (on the Pi
  that is the CPU build; pytorch.org's own index isn't reachable), and keep the model small.
- Fix one random seed (42) and use it everywhere.

## 2. Explore (EDA)

In `src/eda.py`, writing what it finds to `reports/`:
- Shape, column types, missing values, duplicates, odd values (negatives, impossible
  dates, outliers). Say what you drop or fill and why.
- The target: its distribution (and class balance for a classifier).
- Summaries by what matters (time, site, category), and how each column relates to the
  target. Two or three charts, each with a title and units.
- Look for leakage: IDs, columns computed from the target, anything only known afterwards.

## 3. Model

In `src/train.py`:
- Say the problem: target, regression or classification, and what a good result is.
- Split before anything is fitted: a held-out test set (20%), stratified for classes;
  for data over time, train on earlier and test on later, never a random split.
- Everything that learns from data (imputing, scaling, one-hot encoding) goes in a
  `Pipeline` with a `ColumnTransformer`, fitted on the training set only.
- A baseline first (`DummyRegressor` / `DummyClassifier`), then a simple model (linear or
  logistic regression), then one stronger one (`RandomForest` or
  `HistGradientBoosting`). Choose with 5-fold cross-validation on the training set.
- Score the chosen model once on the test set: R², MAE and RMSE for regression;
  accuracy, F1 (macro), ROC-AUC and a confusion matrix for classification. Never tune on
  the test set.
- What drives it: coefficients or permutation importance, in plain words.
- Save the model (`models/model.joblib`) and the scores (`reports/metrics.json`).
- On the Pi: `n_jobs=2`; over a few million rows, train on a stated random sample.

## 4. Deliver

- `README.md`: the question; the data (file, rows, columns, what was cleaned); the EDA
  findings with their numbers; the method; a results table (baseline against models, test
  scores); what drives the target; limitations; how to run it (`uv sync`, then
  `uv run python src/eda.py` and `uv run python src/train.py`).
- `pyproject.toml` and `uv.lock` (the dependencies), `src/`, `reports/` (charts, metrics),
  and a `.gitignore` for the data and `models/` unless the user wants them committed.
- Run it once from a clean `uv sync` to prove the instructions work. Every number in the
  README comes from what the scripts printed.
- Show the charts and results on a page; push to GitHub when asked (a new repository named
  after the project, in lowercase-with-hyphens).

## Your answer

The headline in a sentence or two: the best model and its test score against the
baseline, and what drives the result. A weak model is a finding: say so plainly.
