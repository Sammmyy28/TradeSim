from cs50 import SQL
from flask import Flask, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""

    # selecting portfolio to display in index
    portfolio = db.execute("SELECT Symbol, Shares, Price, TOTAL FROM stocks WHERE id = ?", session["user_id"])

    cash = db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])
    c = float(cash[0]["cash"])

    if not portfolio:
        tot = c
    else:
        tot = portfolio[0]["TOTAL"] + c

    return render_template("index.html", portfolio=portfolio, cash=c, total=tot)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""

    if request.method == "POST":

        if not request.form.get("symbol"):
            return apology("must provide symbol", 400)

        elif not lookup(request.form.get("symbol")):
            return apology("invalid symbol", 400)

        elif not request.form.get("shares"):
            return apology("missing shares", 400)

        elif not request.form.get("shares").isdigit():
            return apology("cannot purchase partial shares / must be an integer", 400)

        symbol = request.form.get("symbol").upper()
        sh = int(request.form.get("shares"))
        price = float(lookup(symbol)["price"])

        user = db.execute("SELECT * FROM users WHERE id = ?", session["user_id"])

        if user[0]["cash"] - (sh*price) < 0:
            return apology("insufficient funds", 400)
        else:
            pass

        a = db.execute("SELECT Symbol FROM stocks WHERE id = ?", session["user_id"])

        if len(a) == 0:
            db.execute("INSERT INTO stocks (id, Symbol, Shares, Price, TOTAL) VALUES (?, ?, ?, ?, ?)",
                session["user_id"], symbol, sh, price, sh*price)

        elif symbol not in a[0]['Symbol']:
            db.execute("INSERT INTO stocks (id, Symbol, Shares, Price, TOTAL) VALUES (?, ?, ?, ?, ?)",
                session["user_id"], symbol, sh, price, sh*price)

        else:
            s = db.execute("SELECT Shares FROM stocks WHERE Symbol = ? AND id = ?", symbol, session["user_id"])[0]["Shares"]
            db.execute("UPDATE stocks SET Shares = ? WHERE Symbol = ? AND id = ?", s+sh, symbol, session["user_id"])
            db.execute("UPDATE stocks SET TOTAL = ? WHERE Symbol = ? AND id = ?", (s+sh)*price, symbol, session["user_id"])

        # updating user cash
        db.execute("UPDATE users SET cash = ? WHERE id = ?", user[0]["cash"] - (sh*price), session["user_id"])

        date = datetime.now()

        # updating transaction history
        db.execute("INSERT INTO history VALUES (?, ?, ?, ?, ?)", session["user_id"], symbol, sh, price, date)

        return redirect("/")

    else:
        return render_template("buy.html")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""

    if request.method == "GET":

        # getting transactions
        transaction = db.execute("SELECT * FROM history WHERE id = ?", session["user_id"])
        return render_template("history.html", transaction=transaction)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":

        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute("SELECT * FROM users WHERE username = ?", request.form.get("username"))

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], request.form.get("password")):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""

    if request.method == "POST":
        q = lookup(request.form.get("symbol").upper())

        if not q:
            return apology("invalid symbol", 400)

        share = q["name"]
        price = usd(q["price"])

        # returning quoted stock
        return render_template("quoted.html", share=share, price=price)

    else:
        return render_template("quote.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""

    if request.method == "POST":

        check = db.execute("SELECT username FROM users WHERE username = ?", request.form.get("username"))

        if not request.form.get("username"):
            return apology("must create username", 400)

        elif not request.form.get("password"):
            return apology("must create password", 400)

        elif not request.form.get("confirmation"):
            return apology("must re-enter password", 400)

        elif request.form.get("password") != request.form.get("confirmation"):
            return apology("passwords do not match", 400)

        # hashing password
        hash_password = generate_password_hash(request.form.get("password"))

        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?, ?)", request.form.get("username"), hash_password)
        except:
            return apology("username already exists")

        return redirect("/")

    else:
        return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""

    user = db.execute("SELECT * FROM users WHERE id = ?", session["user_id"])
    stocks = db.execute("SELECT * FROM stocks WHERE id = ?", session["user_id"])
    sym = db.execute("SELECT Symbol FROM stocks WHERE id = ?", session["user_id"])

    if request.method == "POST":

        shares = db.execute("SELECT Shares FROM stocks WHERE id = ?", session["user_id"])

        if not request.form.get("symbol"):
            return apology("missing symbol", 400)

        elif not request.form.get("shares"):
            return apology("missing shares", 400)

        elif int(request.form.get("shares")) > shares[0]["Shares"]:
            return apology("not enough shares", 400)

        elif not request.form.get("shares").isdigit():
            return apology("cannot sell partial shares / must be an integer", 400)

        symbol = request.form.get("symbol")
        share = int(request.form.get("shares"))
        price = float(lookup(symbol)["price"])

        # updating sold stocks
        s = db.execute("SELECT Shares FROM stocks WHERE Symbol = ?", symbol)[0]["Shares"]
        db.execute("UPDATE stocks SET Shares = ? WHERE Symbol = ? AND id = ?", s - share, symbol, user[0]["id"])
        db.execute("UPDATE stocks SET TOTAL = ? WHERE Symbol = ? AND id = ?", (s-share)*price, symbol, user[0]["id"])

        # updating user cash
        db.execute("UPDATE users SET cash = ? WHERE id = ?", user[0]["cash"] + price*share, user[0]["id"])

        date = datetime.now()

        # updating transaction history
        db.execute("INSERT INTO history VALUES (?, ?, ?, ?, ?)", session["user_id"], symbol, share*-1, price, date)


        return redirect("/")

    else:
        return render_template("sell.html", sym=sym)
