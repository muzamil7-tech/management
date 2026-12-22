# Campus Canteen Management System (CCMS)

A web prototype that lets UMT students pre-book canteen food, lets the kitchen follow
orders on a live screen, and lets the administrator manage the menu.

Course: SE282 Software Requirement Engineering, Assignment 03, Section W2

## Team

- M Muzamil Khalil
- CH Saifullah Baatth
- M Rizwan Mahmood

## Screens

| Screen | Address | What it does |
| --- | --- | --- |
| Order food | `/` | Browse the menu, choose a pickup time, place an order, get a token and QR code |
| Kitchen | `/kitchen` | See orders by pickup time, update their status, hand over by token |
| Manage menu | `/admin/menu` | Add, view, edit and delete menu items |

## Run it

Needs Python 3.10 or newer.

```
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. The database file `ccms.db` is created on the first run with
ten sample menu items. To start again with fresh data, stop the app and delete `ccms.db`.

## Test it

```
python -m unittest discover -s tests -v
```

## Project structure

```
app.py            Routes for the three screens
db.py             All SQL queries and order rules
validation.py     Input checks
schema.sql        Tables and constraints
seed.sql          Sample menu
templates/        HTML pages
static/           Stylesheet
tests/            Automated tests
docs/mockups/     Mock screens (SVG, can be imported into Figma)
```

## Not included yet

- UMT Portal / SIS login. Any visitor can open the kitchen and menu management screens.
- Real JazzCash, EasyPaisa and wallet payments. The chosen method is only recorded.
- Staff discount, receipt printing, nightly backup and sales reports.
