from dotenv import load_dotenv
load_dotenv()
import os, json, uuid
from pathlib import Path
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, abort, send_file, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import Config
from models import db, User, Project, Proposal, Milestone, Message, ScopeChange, TransactionProof, CrossQuestion
from services import analyze_request, validate_answer
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from PIL import Image

app = Flask(__name__)
app.config.from_object(Config)
Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
Path(app.instance_path).mkdir(parents=True, exist_ok=True)
db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def role_required(role):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role != role:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator

@app.context_processor
def inject_globals():
    return {"app_name":"BriefReady"}

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        phone=request.form.get("phone","").strip()
        password=request.form.get("password","")
        role=request.form.get("role","client")
        if role not in ("client","developer") or not all([name,email,phone,password]):
            flash("Please complete all fields.", "error")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            user=User(name=name,email=email,phone=phone,role=role)
            user.set_password(password)
            db.session.add(user); db.session.commit()
            login_user(user)
            flash("Account created successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        role=request.form.get("role","client")
        user=User.query.filter_by(email=email,role=role).first()
        if user and user.check_password(password):
            login_user(user); return redirect(url_for("dashboard"))
        flash("Email, password or account type is incorrect.", "error")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user(); return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role=="client":
        projects=Project.query.filter_by(client_id=current_user.id).order_by(Project.created_at.desc()).all()
        developers=User.query.filter_by(role="developer").order_by(User.created_at.desc()).limit(6).all()
        return render_template("client_dashboard.html",projects=projects,developers=developers)
    projects=Project.query.filter((Project.status=="Open") | (Project.developer_id==current_user.id)).order_by(Project.created_at.desc()).all()
    return render_template("developer_dashboard.html",projects=projects)

@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():
    if request.method=="POST":
        current_user.name=request.form.get("name",current_user.name).strip()
        current_user.phone=request.form.get("phone",current_user.phone).strip()
        current_user.bio=request.form.get("bio","").strip()
        current_user.skills=request.form.get("skills","").strip()
        current_user.portfolio=request.form.get("portfolio","").strip()
        current_user.achievements=request.form.get("achievements","").strip()
        try: current_user.hourly_rate=float(request.form.get("hourly_rate") or 0)
        except ValueError: current_user.hourly_rate=0
        db.session.commit(); flash("Profile updated.","success"); return redirect(url_for("profile"))
    return render_template("profile.html")

@app.route("/developers")
@role_required("client")
def developers():
    category=request.args.get("category","")
    query=User.query.filter_by(role="developer")
    if category: query=query.filter_by(experience=category)
    return render_template("developers.html", developers=query.order_by(User.created_at.desc()).all(), category=category)

@app.route("/new-project", methods=["GET","POST"])
@role_required("client")
def new_project():
    if request.method=="POST":
        title=request.form.get("title","").strip()
        ptype=request.form.get("project_type","Other")
        original=request.form.get("description","").strip()
        if not title or not original:
            flash("Add a project title and description.","error")
            return render_template("new_project.html")
        analysis=analyze_request(original,ptype)
        analysis["clarification_queue"]=clarification_queue(analysis)
        translated = (analysis.get("translated_request") or original).strip()
        project=Project(client_id=current_user.id,title=title,project_type=ptype,
                        original_request=original,translated_request=translated,
                        analysis_json=json.dumps(analysis, ensure_ascii=False),completeness=analysis.get("score",0))
        db.session.add(project); db.session.commit()
        return redirect(url_for("project_detail",project_id=project.id))
    return render_template("new_project.html")


@app.route("/project/<int:project_id>/delete", methods=["POST"])
@role_required("client")
def delete_project(project_id):
    project=db.session.get(Project,project_id) or abort(404)
    if project.client_id != current_user.id: abort(403)
    if project.developer_id:
        flash("A project with an accepted developer cannot be deleted from the dashboard. Contact support if it must be removed.", "error")
        return redirect(url_for("dashboard"))
    # Remove related records first so this also works with SQLite foreign keys enabled.
    for model in (Proposal, Milestone, Message, ScopeChange, TransactionProof, CrossQuestion):
        db.session.query(model).filter_by(project_id=project.id).delete(synchronize_session=False)
    details=json.loads(project.analysis_json or "{}")
    for filename in details.get("reference_images", []):
        try: os.remove(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        except OSError: pass
    db.session.delete(project); db.session.commit()
    flash("Project request deleted.", "success")
    return redirect(url_for("dashboard"))

@app.route("/project/<int:project_id>")
@login_required
def project_detail(project_id):
    project=db.session.get(Project,project_id) or abort(404)
    if current_user.id not in (project.client_id, project.developer_id) and current_user.role!="developer":
        abort(403)
    analysis=json.loads(project.analysis_json or "{}")
    if project.developer_id and project.milestones:
        actual_status="Completed" if all(m.status=="Approved" for m in project.milestones) else "In Progress"
        if project.status != actual_status:
            project.status=actual_status
            db.session.commit()
    # Older projects may have been saved before clarification_queue was added.
    # Rebuild an empty/missing queue from the current Unclear and Missing items.
    questions = analysis.get("clarification_queue") or clarification_queue(analysis)
    return render_template("project_detail.html",project=project,analysis=analysis,
                           clarification_questions=questions)

def clarification_queue(analysis):
    """Create a stable, ordered list of questions for this clarification round."""
    questions=[]
    for item in analysis.get("unclear", []):
        questions.append({"item": item.get("item", "Unclear requirement"),
                          "question": item.get("question") or "Could you clarify this requirement?",
                          "priority": "Medium", "source": "Unclear"})
    for item in analysis.get("missing", []):
        questions.append({"item": item.get("item", "Missing detail"),
                          "question": item.get("question") or "Could you provide this detail?",
                          "priority": item.get("priority", "Medium"), "source": "Missing"})
    return questions

@app.route("/project/<int:project_id>/clarify", methods=["POST"])
@role_required("client")
def clarify(project_id):
    project=db.session.get(Project,project_id) or abort(404)
    if project.client_id != current_user.id: abort(403)
    data=json.loads(project.analysis_json or "{}")
    queue=data.get("clarification_queue") or clarification_queue(data)
    answers=data.setdefault("clarification_answers", [])

    # Find the first unanswered queue entry. This is safer than using len(answers),
    # because older saved answers may not have an index and queues can contain
    # repeated item labels from different clarification sources.
    answered_indexes=set()
    legacy_answer_pairs=set()
    for saved in answers:
        if isinstance(saved.get("question_index"), int):
            answered_indexes.add(saved["question_index"])
        else:
            legacy_answer_pairs.add((saved.get("item", ""), saved.get("question", "")))
    question_index=None
    for i, queued in enumerate(queue):
        if i not in answered_indexes and (queued.get("item", ""), queued.get("question", "")) not in legacy_answer_pairs:
            question_index=i
            break
    if question_index is None:
        flash("You have answered all clarification questions.", "success")
        return redirect(url_for("project_detail", project_id=project.id))

    answer=request.form.get("answer", "").strip()
    if not answer:
        flash("Please enter an answer before continuing.", "error")
        return redirect(url_for("project_detail", project_id=project.id))
    question=queue[question_index]
    valid, reason=validate_answer(question.get("question", ""), answer)
    if not valid:
        flash(reason, "error")
        return redirect(url_for("project_detail", project_id=project.id))

    answers.append({"question_index": question_index,
                    "question": question.get("question", ""),
                    "item": question.get("item", "Client clarification"),
                    "answer": answer})

    # Update the saved analysis incrementally. Re-running the analyzer over the
    # combined request used to rebuild/overwrite the confirmed list, which could
    # make the Confirmed counter appear unchanged after a valid client answer.
    source=question.get("source")
    bucket="unclear" if source=="Unclear" else "missing"
    target_item=question.get("item", "")
    data[bucket]=[x for x in data.get(bucket, []) if x.get("item") != target_item]

    confirmed=data.setdefault("confirmed", [])
    # Each answered clarification contributes exactly one confirmed record.
    # Include the queue index so distinct questions with the same display label
    # are still counted independently and duplicate POSTs cannot be confused.
    if not any(x.get("clarification_index")==question_index for x in confirmed):
        confirmed.append({"item": target_item,
                          "evidence": f"Client answer: {answer}",
                          "clarification_index": question_index})

    data["clarification_queue"]=queue
    data["clarification_answers"]=answers
    total=len(confirmed)+len(data.get("unclear", []))+len(data.get("missing", []))
    data["score"] = round((len(confirmed) / total) * 100) if total else 100
    project.analysis_json=json.dumps(data)
    project.completeness=data["score"]
    db.session.commit()

    remaining=any(i not in {a.get("question_index") for a in answers if isinstance(a.get("question_index"), int)}
                  and (queue[i].get("item", ""), queue[i].get("question", "")) not in legacy_answer_pairs
                  for i in range(len(queue)))
    if remaining:
        flash("Answer saved. Confirmed requirements have been updated. Here is your next question.", "success")
    else:
        flash("All clarification questions are answered. Confirmed requirements have been updated.", "success")
    return redirect(url_for("project_detail", project_id=project.id))

@app.route("/project/<int:project_id>/recheck", methods=["POST"])
@role_required("client")
def recheck(project_id):
    # Keep the previous endpoint working for bookmarks/forms from older versions.
    return clarify(project_id)

@app.route("/project/<int:project_id>/upload-reference", methods=["POST"])
@login_required
def upload_reference(project_id):
    project=db.session.get(Project,project_id) or abort(404)
    if current_user.id not in (project.client_id,project.developer_id): abort(403)
    f=request.files.get("reference")
    if not f or not f.filename:
        flash("Choose an image first.","error")
        return redirect(url_for("project_detail",project_id=project.id))
    ext=f.filename.rsplit(".",1)[-1].lower()
    if ext not in ("png","jpg","jpeg","webp"):
        flash("Only PNG, JPG and WEBP images are allowed.","error")
        return redirect(url_for("project_detail",project_id=project.id))
    try:
        f.stream.seek(0)
        image=Image.open(f.stream)
        image.verify()
        f.stream.seek(0)
    except Exception:
        flash("The selected file is not a valid image.","error")
        return redirect(url_for("project_detail",project_id=project.id))
    name=f"{uuid.uuid4().hex}.{ext}"
    f.save(os.path.join(app.config["UPLOAD_FOLDER"],name))
    data=json.loads(project.analysis_json or "{}")
    data.setdefault("reference_images", []).append(name)
    project.analysis_json=json.dumps(data)
    db.session.commit()
    flash("Reference image uploaded.","success")
    return redirect(url_for("project_detail",project_id=project.id))

@app.route("/project-image/<int:project_id>/<filename>")
@login_required
def project_image(project_id, filename):
    project=db.session.get(Project,project_id) or abort(404)
    if current_user.id not in (project.client_id, project.developer_id): abort(403)
    data=json.loads(project.analysis_json or "{}")
    if filename not in data.get("reference_images", []): abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/project/<int:project_id>/proposal", methods=["POST"])
@role_required("developer")
def submit_proposal(project_id):
    project=db.session.get(Project,project_id) or abort(404)
    if project.status not in ("Open","Proposal Review"): flash("This project is no longer accepting proposals.","error"); return redirect(url_for("project_detail",project_id=project.id))
    try: cost=float(request.form.get("cost",""))
    except ValueError: cost=0
    timeline=request.form.get("timeline","").strip()
    if cost<=0 or not timeline: flash("Enter a valid cost and timeline.","error")
    elif Proposal.query.filter_by(project_id=project.id,developer_id=current_user.id).first():
        flash("You have already submitted a proposal.","error")
    else:
        p=Proposal(project_id=project.id,developer_id=current_user.id,cost=cost,timeline=timeline,message=request.form.get("message","").strip())
        db.session.add(p); project.status="Proposal Review"; db.session.commit(); flash("Proposal submitted.","success")
    return redirect(url_for("project_detail",project_id=project.id))

@app.route("/proposal/<int:proposal_id>/select", methods=["POST"])
@role_required("client")
def select_proposal(proposal_id):
    proposal=db.session.get(Proposal,proposal_id) or abort(404)
    project=proposal.project
    if project.client_id!=current_user.id: abort(403)
    project.developer_id=proposal.developer_id; project.status="In Progress"
    proposal.status="Accepted"
    for other in project.proposals:
        if other.id!=proposal.id: other.status="Not selected"
    if not project.milestones:
        for title in ["Project planning and design","Development","Testing and review","Final delivery"]:
            db.session.add(Milestone(project_id=project.id,title=title))
    db.session.commit(); flash("Developer selected. Project workspace is ready.","success")
    return redirect(url_for("project_detail",project_id=project.id))

@app.route("/milestone/<int:milestone_id>/update", methods=["POST"])
@login_required
def update_milestone(milestone_id):
    m=db.session.get(Milestone,milestone_id) or abort(404)
    p=m.project
    if current_user.role!="developer" or current_user.id != p.developer_id: abort(403)
    status=request.form.get("status","Pending")
    if status not in ("Pending","In Progress","Submitted","Approved"): abort(400)
    m.status=status
    p.status="Completed" if p.milestones and all(x.status=="Approved" for x in p.milestones) else "In Progress"
    db.session.commit(); flash("Milestone updated.","success")
    return redirect(url_for("project_detail",project_id=p.id))

@app.route("/project/<int:project_id>/message", methods=["POST"])
@login_required
def send_message(project_id):
    p=db.session.get(Project,project_id) or abort(404)
    if current_user.id not in (p.client_id,p.developer_id): abort(403)
    body=request.form.get("body","").strip()
    if body:
        db.session.add(Message(project_id=p.id,sender_id=current_user.id,body=body)); db.session.commit()
    return redirect(url_for("project_detail",project_id=p.id))

@app.route("/project/<int:project_id>/transaction", methods=["POST"])
@role_required("client")
def transaction_upload(project_id):
    p=db.session.get(Project,project_id) or abort(404)
    if p.client_id != current_user.id: abort(403)
    try: amount=float(request.form.get("amount", ""))
    except ValueError: amount=0
    if amount<=0:
        flash("Enter a valid transaction amount.", "error")
    else:
        db.session.add(TransactionProof(project_id=p.id,uploaded_by=current_user.id,amount=amount,filename=""))
        db.session.commit(); flash("Transaction record added.", "success")
    return redirect(url_for("project_detail",project_id=p.id))

@app.route("/transaction/<int:transaction_id>/verify", methods=["POST"])
@role_required("developer")
def verify_transaction(transaction_id):
    transaction=db.session.get(TransactionProof, transaction_id) or abort(404)
    if transaction.project.developer_id != current_user.id: abort(403)
    if transaction.status == "Verified":
        flash("This transaction is already verified.", "info")
        return redirect(url_for("project_detail", project_id=transaction.project_id))
    transaction.status="Verified"
    db.session.commit()
    flash("Transaction marked as verified.", "success")
    return redirect(url_for("project_detail", project_id=transaction.project_id))

@app.route("/project/<int:project_id>/cross-question", methods=["POST"])
@role_required("developer")
def add_cross_question(project_id):
    p=db.session.get(Project,project_id) or abort(404)
    if p.developer_id != current_user.id: abort(403)
    try: qindex=int(request.form.get("question_index", "-1"))
    except ValueError: qindex=-1
    data=json.loads(p.analysis_json or "{}")
    queue=data.get("clarification_queue", [])
    if qindex<0 or qindex>=len(queue): abort(400)
    question=request.form.get("question", "").strip()
    if not question:
        flash("Enter your cross-question.", "error")
    else:
        db.session.add(CrossQuestion(project_id=p.id,question_index=qindex,question=question))
        db.session.commit(); flash("Cross-question sent to the client.", "success")
    return redirect(url_for("project_detail",project_id=p.id))

@app.route("/cross-question/<int:cross_id>/answer", methods=["POST"])
@role_required("client")
def answer_cross_question(cross_id):
    item=db.session.get(CrossQuestion,cross_id) or abort(404)
    if item.project.client_id != current_user.id: abort(403)
    answer=request.form.get("answer", "").strip()
    if not answer: flash("Please enter an answer.", "error")
    else:
        item.answer=answer; db.session.commit(); flash("Cross-question answered.", "success")
    return redirect(url_for("project_detail",project_id=item.project_id))

@app.route("/project/<int:project_id>/brief.pdf")
@login_required
def brief_pdf(project_id):
    p=db.session.get(Project,project_id) or abort(404)
    if current_user.id not in (p.client_id,p.developer_id): abort(403)
    if not p.milestones or not all(m.status=="Approved" for m in p.milestones) or p.status!="Completed":
        flash("The final PDF is available after every milestone is approved.", "error")
        return redirect(url_for("project_detail",project_id=p.id))
    path=os.path.join(app.instance_path,f"brief-{p.id}.pdf")
    c=canvas.Canvas(path,pagesize=A4); width,height=A4
    y=height-55
    c.setFont("Helvetica-Bold",18); c.drawString(48,y,"BriefReady - Project Brief"); y-=35
    c.setFont("Helvetica-Bold",12); c.drawString(48,y,p.title); y-=24
    c.setFont("Helvetica",9)
    text=f"Type: {p.project_type} | Status: {p.status} | Completeness: {p.completeness}/100"
    c.drawString(48,y,text); y-=25
    content=p.brief_text or p.translated_request or p.original_request
    for line in content.splitlines():
        if y<55: c.showPage(); y=height-55; c.setFont("Helvetica",9)
        c.drawString(48,y,line[:110]); y-=14
    data=json.loads(p.analysis_json or "{}")
    sections=[("Project overview",f"Type: {p.project_type}\nClient: {p.client.name}\nDeveloper: {p.developer.name if p.developer else 'Not assigned'}\nStatus: {p.status}\nCompleteness: {p.completeness}/100"),("Original request",p.original_request),("English version",p.translated_request)]
    for heading,key in [("Confirmed requirements","confirmed"),("Unclear requirements","unclear"),("Missing requirements","missing")]:
        sections.append((heading,"\n".join(str(x.get("item",""))+" — "+str(x.get("evidence",x.get("question",x.get("reason","")))) for x in data.get(key,[]))))
    sections.append(("Client answers","\n".join(f"{a.get('question')}: {a.get('answer')}" for a in data.get("clarification_answers",[]))))
    sections.append(("Developer cross-questions","\n".join(f"Q: {x.question}\nA: {x.answer or 'Not answered'}" for x in p.cross_questions)))
    sections.append(("Milestones", "\n".join(f"{m.title}: {m.status} | Due: {m.due_date or 'Not set'}" for m in p.milestones)))
    sections.append(("Transactions", "\n".join(f"INR {t.amount:.2f} — {t.status} — {t.created_at.strftime('%d %b %Y')}" for t in p.transaction_proofs)))
    sections.append(("Proposals", "\n".join(f"{x.developer.name}: INR {x.cost:.2f}, timeline {x.timeline}, status {x.status}. {x.message}" for x in p.proposals)))
    sections.append(("Project timeline",f"Created: {p.created_at.strftime('%d %b %Y %H:%M')}\nLast updated: {p.updated_at.strftime('%d %b %Y %H:%M')}\nTotal elapsed time: {str(p.updated_at-p.created_at)}"))
    for heading,body in sections:
        if y<85: c.showPage(); y=height-55; c.setFont("Helvetica",9)
        c.setFont("Helvetica-Bold",11); c.drawString(48,y,heading[:100]); y-=18; c.setFont("Helvetica",9)
        for line in (body or "Not provided").splitlines():
            if y<55: c.showPage(); y=height-55; c.setFont("Helvetica",9)
            c.drawString(48,y,line[:110]); y-=13
        y-=12
    c.save()
    return send_file(path,as_attachment=True,download_name=f"BriefReady-project-{p.id}.pdf")

@app.errorhandler(403)
def forbidden(e): return render_template("error.html",code=403,message="You do not have permission to view this page."),403
@app.errorhandler(404)
def not_found(e): return render_template("error.html",code=404,message="The page or project could not be found."),404

with app.app_context():
    db.create_all()

if __name__=="__main__":
    app.run(debug=True)
