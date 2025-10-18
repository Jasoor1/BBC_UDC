from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required
import google.generativeai as genai
import json

genai.configure(api_key='AIzaSyC0DybWUq0UFtxiz03d1oagWOzwO4YiECA')
app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_BINDS'] = {
    'bbk': 'sqlite:///bbk_full.db',
    'udk': 'sqlite:///udk.db'
}

app.config['SECRET_KEY'] = 'Jonathan_Joestar'

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)


class UDK(db.Model):
    __bind_key__ = "udk"
    __tablename__ = "udk"
    id = db.Column(db.Integer, primary_key=True)
    udk_code = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(255), nullable=False)
    keywords = db.Column(db.String(255), nullable=True)


class BBK(db.Model):
    __bind_key__ = "bbk"
    __tablename__ = "bbk"
    id = db.Column(db.Integer, primary_key=True)
    bbk_code = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(255), nullable=False)
    keywords = db.Column(db.String(255), nullable=True)





@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def search_db_udk(query):
    categories = [query]

    results = []

    for cat in categories:
        rows = UDK.query.filter(
            (UDK.category.ilike(f"%{cat.lower()}%")) |
            (UDK.keywords.ilike(f"%{cat.lower()}%"))
        ).all()
        if not rows:
            for word in cat.split():
                rows.extend(
                    UDK.query.filter(
                        (UDK.category.ilike(f"%{word.lower()}%")) |
                        (UDK.keywords.ilike(f"%{word.lower()}%"))
                    ).all()
                )
        for r in rows:
            if r not in results:
                results.append(r)
    return results


def search_db_bbk(query):
    categories = [query]

    results = []

    for cat in categories:
        rows = BBK.query.filter(
            (BBK.category.ilike(f"%{cat.lower()}%")) |
            (BBK.keywords.ilike(f"%{cat.lower()}%"))
        ).all()

        if not rows:
            for word in cat.split():
                rows.extend(
                    BBK.query.filter(
                        (BBK.category.ilike(f"%{word.lower()}%")) |
                        (BBK.keywords.ilike(f"%{word.lower()}%"))
                    ).all()
                )
        for r in rows:
            if r not in results:
                results.append(r)
    return results



@app.route("/udk", methods=["GET"])
def udk_index():
    query = request.args.get("q", "")
    if query:
        udk_list = search_db_udk(query)
    else:
        udk_list = UDK.query.all()

    return render_template("udk.html", udk_list=udk_list, query=query, result=None)


@app.route("/", methods=["GET"])
def bbk_index():

    query = request.args.get("q", "")
    if query:
        bbk_list = search_db_bbk(query)
    else:
        bbk_list = BBK.query.all()

    return render_template("bbk.html", bbk_list=bbk_list, query=query, result=None)


@app.route("/ai_search_udk", methods=["POST"])
def ai_search_udk():
    query = request.form["query"]

    model = genai.GenerativeModel("gemini-2.5-flash-lite")


    udk_records = UDK.query.all()


    db_data = []
    for record in udk_records:
        db_data.append({
            "id": record.id,
            "udk_code": record.udk_code,
            "category": record.category,
            "keywords": record.keywords
        })

    db_text = json.dumps(db_data, ensure_ascii=False, indent=2)

    prompt = f"""
Пользователь ввёл запрос: "{query}".
Вот база данных (UDK):
{db_text}

Твоя задача:
1. Определи наиболее релевантные категории УДК для этого запроса.
2. Верни список кодов, без лишних объяснений.
"""

    response = model.generate_content(
        contents=[{"parts": [{"text": prompt}]}]
    )

    categories_text = response.text.strip() if response and response.text else "Эта информация мне не доступна"
    results=[]
    for i in range(len(categories_text)):
        rows=(UDK.query.filter(
            (UDK.id.ilike(f'{categories_text[i]}'))
        ).all())
        for r in rows:
            if r not in results:
                results.append(r)
    return render_template(
        "udk.html",
        result=results,
        debug=f"Ответ ИИ:\n{categories_text}\n\nИспользуется Gemini-2.5-flash",
        udk_list=[],
        query=query
    )





@app.route("/ai_search_bbk", methods=["POST"])
@app.route("/ai_search_bbk", methods=["POST"])
def ai_search_bbk():
    query = request.form["query"]

    model = genai.GenerativeModel("gemini-2.5-flash-lite")


    bbk_records = UDK.query.all()


    db_data = []
    for record in bbk_records:
        db_data.append({
            "id": record.id,
            "bbk_code": record.bbk_code,
            "category": record.category,
            "keywords": record.keywords
        })

    db_text = json.dumps(db_data, ensure_ascii=False, indent=2)

    prompt = f"""
Пользователь ввёл запрос: "{query}".
Вот база данных (UDK):
{db_text}

Твоя задача:
1. Найди наиболее подходящие записи по смыслу.
2. Верни только значение поля "bbk_code" (одно или несколько, через запятую).
3. Не добавляй текст или пояснения.
4. Выдавай результат по релевантности
"""

    response = model.generate_content(
        contents=[{"parts": [{"text": prompt}]}]
    )

    categories_text = response.text.strip() if response and response.text else ""
    codes = [c.strip() for c in re.split(r"[,\n;]+", categories_text) if c.strip()]
    results = []
    for code in codes:
        rows = BBK.query.filter(BBK.bbk_code.ilike(f"%{code}%")).all()
        for r in rows:
            if r not in results:
                results.append(r)
    results = results[:5]

    return render_template(
        "bbk.html",
        result=results,
        debug=f"Ответ ИИ:\n{categories_text}\n\nИспользуется Gemini-2.5-flash",
        udk_list=[],
        query=query
    )


@app.route("/add_bbk", methods=["GET", "POST"])
@login_required
def add_bbk():
    if request.method == "POST":
        bbk_code = request.form["bbk_code"]
        category = request.form["category"]
        keywords = request.form["keywords"]
        existing_bbk = BBK.query.filter_by(bbk_code=bbk_code).first()
        if existing_bbk:
            flash("ББК код уже существует!", "warning")
            return redirect(url_for("add_bbk"))
        new_bbk = BBK(bbk_code=bbk_code, category=category, keywords=keywords)
        db.session.add(new_bbk)
        db.session.commit()
        flash("Запись ББК успешно добавлена!", "success")
        return redirect(url_for("bbk_index"))

    return render_template("add_bbk.html")


@app.route("/add_udk", methods=["GET", "POST"])
@login_required
def add_udk():
    if request.method == "POST":
        udk_code = request.form["udk_code"]
        category = request.form["category"]
        keywords = request.form["keywords"]
        existing_udk = UDK.query.filter_by(udk_code=udk_code).first()
        if existing_udk:
            flash("УДК код уже существует!", "warning")
            return redirect(url_for("add_udk"))
        new_udk = UDK(udk_code=udk_code, category=category, keywords=keywords)
        db.session.add(new_udk)
        db.session.commit()
        flash("Запись УДК успешно добавлена!", "success")
        return redirect(url_for("udk_index"))

    return render_template("add_udk.html")


@app.route("/edit_bbk/<int:id>", methods=["GET", "POST"])
@login_required
def edit_bbk(id):
    bbk = BBK.query.get_or_404(id)
    if request.method == "POST":
        bbk.bbk_code = request.form["bbk_code"]
        bbk.category = request.form["category"]
        bbk.keywords = request.form["keywords"]
        db.session.commit()
        return redirect(url_for("bbk_index"))
    return render_template("edit_bbk.html", bbk=bbk)


@app.route("/edit_udk/<int:id>", methods=["GET", "POST"])
@login_required
def edit_udk(id):
    udk = UDK.query.get_or_404(id)
    if request.method == "POST":
        udk.udk_code = request.form["udk_code"]
        udk.category = request.form["category"]
        udk.keywords = request.form["keywords"]
        db.session.commit()
        return redirect(url_for("udk_index"))
    return render_template("edit_udk.html", udk=udk)


@app.route("/delete_bbk/<int:id>", methods=["POST"])
@login_required
def delete_bbk(id):
    bbk = BBK.query.get_or_404(id)
    db.session.delete(bbk)
    db.session.commit()
    flash("Запись ББК удалена!", "success")
    return redirect(url_for("bbk_index"))


@app.route("/delete_udk/<int:id>", methods=["POST"])
@login_required
def delete_udk(id):
    udk = UDK.query.get_or_404(id)
    db.session.delete(udk)
    db.session.commit()
    flash("Запись УДК удалена!", "success")
    return redirect(url_for("udk_index"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("bbk_index"))
        flash("Неверные данные", "danger")
    return render_template("login.html")

@app.route("/about_author")
def about_author():
    return render_template("about_author.html")

@app.route("/about_project")
def about_project():
    return render_template("about_project.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("bbk_index"))

if __name__ == "__main__":
    app.run(debug=True)

