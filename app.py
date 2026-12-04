import os
import secrets
import sqlite3
import time
import webbrowser
from datetime import date,datetime
from functools import wraps
from threading import Timer
from werkzeug.serving import make_server
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
import storage
import recognition as cv

app = Flask(__name__)
storage.DATA.mkdir(parents=True,exist_ok=True)
key = storage.DATA / "session.key"
try:
    with key.open("xb") as f:
        f.write(secrets.token_bytes(32))
except FileExistsError:
    pass
app.config.update(SECRET_KEY=key.read_bytes(), MAX_CONTENT_LENGTH=2*1024*1024, SESSION_COOKIE_SAMESITE="Strict")
storage.SCHEMA += """CREATE TABLE IF NOT EXISTS capture_draft(
 ticket TEXT NOT NULL, png BLOB NOT NULL, created INTEGER NOT NULL);"""
roles = ("admin","teacher","student")

@app.before_request
def prepare():
    if request.endpoint=="static":
        return
    g.db=storage.connect()
    g.ready=bool(g.db.execute("SELECT 1 FROM staff LIMIT 1").fetchone())
    session.setdefault("token",secrets.token_urlsafe(24))
    if request.method=="POST" and request.form.get("token")!=session["token"]:
        abort(403)
    g.role=session.get("role")
    g.user=None
    if g.role=="student":
        g.user=g.db.execute("SELECT * FROM students WHERE id=?",(session.get("uid"),)).fetchone()
    elif g.role in ("admin","teacher"):
        g.user=g.db.execute("SELECT * FROM staff WHERE username=? AND role=?",(session.get("uid"),g.role)).fetchone()

@app.teardown_request
def close(err):
    if "db" in g:
        g.db.close()

@app.after_request
def headers(resp):
    resp.headers["Cache-Control"]="no-store"
    resp.headers["X-Frame-Options"]="DENY"
    return resp

def only(role):
    def deco(fn):
        @wraps(fn)
        def route(*args,**kwargs):
            if not g.user:
                return redirect(url_for("login",role=role))
            if g.role!=role:
                abort(403)
            return fn(*args,**kwargs)
        return route
    return deco

@app.get("/")
def home():
    return render_template("home.html")

@app.route("/setup",methods=["GET","POST"])
def setup():
    if g.ready:
        return redirect("/")
    if request.method=="POST":
        passwords=[request.form.get(k,"") for k in ("admin","teacher","student")]
        if min(map(len,passwords))<8:
            flash("Each password must have at least 8 characters.")
        else:
            with g.db:
                g.db.execute("BEGIN IMMEDIATE")
                if not g.db.execute("SELECT 1 FROM staff").fetchone():
                    for role,pw in zip(("admin","teacher"),passwords):
                        g.db.execute("INSERT INTO staff VALUES(?,?,?,?)",(role,role.title(),storage.password_hash(pw),role))
                    for roll,name in [("59","Vansh Mishra"),("48","Sandeep Sharma"),("36","Mridul Agarwal")]:
                        g.db.execute("INSERT INTO students(roll,name,course,password,consent_at) VALUES(?,?,?,?,?)",
                                     (roll,name,"B.Tech CSE AIML · 2A",storage.password_hash(passwords[2]),""))
            flash("Accounts ready. Sign in as admin to enroll face photos.")
            return redirect("/login/admin")
    return render_template("setup.html")

@app.route("/login/<role>",methods=["GET","POST"])
def login(role):
    if role not in roles:
        abort(404)
    if not g.ready:
        return redirect("/setup")
    if request.method=="POST":
        identity=request.form.get("identity","").strip()
        query="SELECT * FROM students WHERE roll=?" if role=="student" else "SELECT * FROM staff WHERE username=? AND role=?"
        user=g.db.execute(query,(identity,) if role=="student" else (identity,role)).fetchone()
        if user and storage.verify(request.form.get("password",""),user["password"]):
            session.clear()
            session.update(role=role,uid=user["id"] if role=="student" else user["username"])
            return redirect("/"+role)
        flash("Check the selected portal, username and password.")
    return render_template("login.html",role=role)

@app.post("/logout")
def logout():
    if session.get("ticket"):
        with g.db:
            g.db.execute("DELETE FROM capture_draft WHERE ticket LIKE ?",(session["ticket"]+":%",))
    session.clear()
    return redirect("/")

@app.route("/admin",methods=["GET","POST"])
@only("admin")
def admin():
    session.setdefault("ticket",secrets.token_urlsafe(24))
    with g.db:
        g.db.execute("DELETE FROM capture_draft WHERE created<?",(time.time()-1800,))
    if request.method=="POST":
        fields=[request.form.get(k,"").strip() for k in ("roll","name")]
        section=request.form.get("section","").strip()
        if section not in [f"2{letter}" for letter in "ABCDEF"]:
            flash("Choose a valid second-year section.")
            return redirect("/admin")
        fields.append("B.Tech CSE AIML · "+section)
        password=request.form.get("password","")
        if not all(0<len(v)<=100 for v in fields) or len(password)<8:
            flash("Enter all student details and a password of at least eight characters.")
        else:
            try:
                sid=storage.register(g.db,*fields,password,[])
                flash(f"Registered {fields[1]}. Enroll their face photos.")
                return redirect(url_for("admin",student=sid,section=section))
            except sqlite3.IntegrityError:
                flash("That student ID already exists.")
    all_students=g.db.execute("""SELECT s.id,s.roll,s.name,s.course,count(p.student) AS photos FROM students s
                           LEFT JOIN samples p ON p.student=s.id GROUP BY s.id ORDER BY s.id""").fetchall()
    sections=[f"2{letter}" for letter in "ABCDEF"]
    search=request.args.get("search","").strip()
    selected_section=request.args.get("section","")
    selected=request.args.get("student",type=int)
    if search:
        match=next((row for row in all_students if row["roll"].casefold()==search.casefold()),None)
        if match:
            selected=match["id"]
            selected_section=match["course"].rsplit(" · ",1)[-1]
        else:
            flash("No student found with that ID.")
    if selected_section not in sections:
        selected_section="2A"
    students=[row for row in all_students if row["course"].endswith(" · "+selected_section)]
    active=next((row for row in all_students if row["id"]==selected),None)
    if active and not search and active["course"].endswith(" · "+selected_section):
        selected=active["id"]
    elif not active:
        active=next((row for row in students if row["id"]==selected),None)
    if not active and students:
        active=students[0]
    if active and active["course"].rsplit(" · ",1)[-1] != selected_section:
        active=students[0] if students else None
    count=g.db.execute("SELECT count(*) FROM capture_draft WHERE ticket=?",(draft_key(active["id"]) if active else draft_key(0),)).fetchone()[0]
    return render_template("admin.html",students=students,all_students=all_students,active=active,count=count,
                           sections=sections,selected_section=selected_section,search=search,
                           student_count=len(students))

def draft_key(sid):
    return f"{session['ticket']}:{sid}"

@app.post("/capture")
@only("admin")
def capture():
    sid=request.form.get("student",type=int)
    if not g.db.execute("SELECT 1 FROM students WHERE id=?",(sid,)).fetchone():
        abort(404)
    ticket=draft_key(sid)
    if request.form.get("replace"):
        with g.db:
            g.db.execute("DELETE FROM samples WHERE student=?",(sid,))
            g.db.execute("DELETE FROM capture_draft WHERE ticket=?",(ticket,))
        return {"count":0,"message":"Previous face photos deleted. Start capturing the replacement set."}
    if request.form.get("consent")!="yes":
        abort(400)
    try:
        sample=cv.encode(cv.face(request.files.get("frame")))
    except ValueError as err:
        return {"message":str(err)}
    with g.db:
        g.db.execute("BEGIN IMMEDIATE")
        count=g.db.execute("SELECT count(*) FROM capture_draft WHERE ticket=?",(ticket,)).fetchone()[0]
        if count<cv.SHOTS:
            g.db.execute("INSERT INTO capture_draft VALUES(?,?,?)",(ticket,sample,int(time.time())))
            count+=1
        if count==cv.SHOTS:
            g.db.execute("INSERT INTO samples(student,png) SELECT ?,png FROM capture_draft WHERE ticket=?",(sid,ticket))
            g.db.execute("UPDATE students SET consent_at=? WHERE id=?",(datetime.now().isoformat(),sid))
            g.db.execute("DELETE FROM capture_draft WHERE ticket=?",(ticket,))
            total=g.db.execute("SELECT count(*) FROM samples WHERE student=?",(sid,)).fetchone()[0]
            return {"count":count,"saved":total,"message":"Capture complete. Ten face samples saved."}
    return {"count":count,"message":"Turn slightly, then look forward."}

@app.get("/teacher/rehearsal")
@only("teacher")
def rehearsal():
    return render_template("rehearsal.html")

@app.route("/teacher",methods=["GET","POST"])
@only("teacher")
def teacher():
    courses=[r[0] for r in g.db.execute("SELECT DISTINCT course FROM students ORDER BY course")]
    course=request.values.get("course",courses[0] if courses else "")
    today=date.today().isoformat()
    period=request.values.get("period","Period 1")
    if period not in [f"Period {n}" for n in range(1,9)]: abort(400)
    if request.method=="POST":
        if course not in courses:
            abort(400)
        mid=storage.open_meeting(g.db,course,today,period)
        session.pop("candidate",None)
        with g.db:
            g.db.execute("UPDATE meetings SET closed=? WHERE id=?",(int(request.form.get("action")=="finish"),mid))
        if request.form.get("action")=="start":
            return {"meeting":mid,"period":period}
        return redirect(url_for("teacher",course=course))
    meeting=g.db.execute("SELECT id,closed,period FROM meetings WHERE course=? AND day=? AND period=?",(course,today,period)).fetchone()
    rows=g.db.execute("SELECT id,name,roll,NULL AS seen_at FROM students WHERE course=? ORDER BY id",(course,)).fetchall() if not meeting else g.db.execute("SELECT id,name,roll,seen_at FROM students JOIN roster ON student=id WHERE meeting=? ORDER BY id",(meeting[0],)).fetchall()
    return render_template("teacher.html",courses=courses,course=course,period=period,periods=[f"Period {n}" for n in range(1,9)],meeting=meeting,rows=rows,today=today)

@app.post("/recognize")
@only("teacher")
def recognize():
    previous=session.pop("candidate",None)
    mid=request.form.get("meeting",type=int)
    if mid and not g.db.execute("SELECT 1 FROM meetings WHERE id=? AND day=? AND closed=0",(mid,date.today().isoformat())).fetchone():
        abort(404)
    try:
        label=cv.predict(g.db,cv.face(request.files.get("frame")))
    except ValueError as err:
        return {"message":str(err)}
    if not label:
        return {"message":"Unknown or uncertain face."}
    student=g.db.execute("SELECT name,roll FROM students WHERE id=?",(label,)).fetchone()
    if not mid:
        return {"message":f"Rehearsal match: {student['name']} · {student['roll']}"}
    if not g.db.execute("SELECT 1 FROM roster WHERE student=? AND meeting=?",(label,mid)).fetchone():
        return {"message":"Student is outside this session’s register."}
    now=time.time()
    n=1
    if previous and previous[:2]==[mid,label] and now-previous[2]<5:
        n=previous[3]+1
    session["candidate"]=[mid,label,now,min(n,3)]
    if n<3:
        return {"message":f"Hold still · checking match {n}/3"}
    changed=storage.mark(g.db,mid,label,datetime.now().astimezone().isoformat(timespec="seconds"))
    stamp=g.db.execute("SELECT seen_at FROM roster WHERE meeting=? AND student=?",(mid,label)).fetchone()[0]
    if not stamp:
        return {"message":"Session finished."}
    stamp=stamp[11:19]
    return {"student":label,"stamp":stamp,"message":f"{'Marked present' if changed else 'Already present'} · {student['name']} · {student['roll']} · {stamp}"}

@app.get("/student")
@only("student")
def student():
    rows=storage.history(g.db,g.user["id"])
    present=sum(bool(r["seen_at"]) for r in rows)
    return render_template("student.html",rows=rows,present=present,total=sum(bool(r["closed"] or r["seen_at"]) for r in rows))

if __name__=="__main__":
    server = make_server("127.0.0.1", 0, app, threaded=True)
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"SmartVision Classroom is ready: {address}", flush=True)
    Timer(0.2, webbrowser.open, args=(address,)).start()
    server.serve_forever()
