from flask import Flask, render_template, g, request, url_for, redirect, flash, jsonify, abort
import secrets
import sqlite3
import requests

app = Flask(__name__)
app.config["SECRET_KEY"] = secrets.token_urlsafe(16)
DATABASE = 'chess.db'


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    win_count INTEGER NOT NULL,
    loss_count INTEGER NOT NULL,
    draw_count INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

def get_db():
    if "db" not in g:
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()

@app.cli.command("init-db")
def init_db_command():
    db = get_db()
    db.executescript(SCHEMA_SQL)
    db.commit()
    print("✔ Baza danych zainicjowana")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/list_history")
def list_history():
    db = get_db()
    searches = db.execute("SELECT * FROM history ORDER BY created_at DESC").fetchall()
    return render_template("list_history.html", searches=searches)

@app.route("/add_search", methods=["GET", "POST"])
def add_search():
    if request.method == "POST":
        username = request.form.get("username").strip().lower()        
        if len(username) < 3:
            flash("Nazwa użytkownika jest za krótka.", "error")
            return render_template("add_search.html")
        try:
            headers = {'User-Agent': 'MojaAppSzachowa'}
            r = requests.get(f"https://api.chess.com/pub/player/{username}/games/archives", headers=headers)            
            if r.status_code != 200:
                flash("Nie znaleziono gracza o takim nicku.", "error")
                return render_template("add_search.html")
            archives = r.json().get("archives", [])
            if not archives:
                flash("Gracz nie ma żadnych gier.", "info")
                return render_template("add_search.html")
            last_month = requests.get(archives[-1], headers=headers).json().get("games", [])
            w, l, d = 0, 0, 0
            for game in last_month:
                color = "white" if game["white"]["username"].lower() == username else "black"
                res = game[color]["result"]
                if res == "win": w += 1
                elif res in ["checkmated", "resigned", "timeout", "abandoned"]: l += 1
                else: d += 1
            db = get_db()
            db.execute("INSERT INTO history (username, win_count, loss_count, draw_count) VALUES (?, ?, ?, ?)", 
                       [username, w, l, d])
            db.commit()
            
            flash(f"Dodano statystyki dla {username}", "success")
            return redirect(url_for("list_history"))

        except Exception:
            flash("Błąd podczas pobierania danych z API.", "error")

    return render_template("add_search.html")

if __name__ == "__main__":
    app.run(debug=True)