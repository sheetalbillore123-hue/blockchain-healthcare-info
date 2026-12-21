from flask import request, session, redirect, url_for
from werkzeug.security import check_password_hash
from flask import Flask
import os
import psycopg2

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]


@app.route('/robots.txt', methods=['GET'])
def research_robots():
    # Public homepage only; all other paths are excluded from crawler indexing.
    # robots.txt is advisory and does not replace the existing authentication.
    rules = (
        'User-agent: facebookexternalhit\n'
        'User-agent: Facebot\n'
        'Allow: /$\n'
        'Allow: /robots.txt$\n'
        'Disallow: /\n\n'
        'User-agent: *\n'
        'Allow: /$\n'
        'Allow: /robots.txt$\n'
        'Disallow: /\n'
    )
    return rules, 200, {'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=300'}

@app.route("/")
def home():
    return render_template_string("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Blockchain Healthcare Research System</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#172b40;font:16px/1.6 system-ui,sans-serif}header{background:#142c46;color:white;padding:42px 24px}main,.wrap{max-width:1050px;margin:auto}main{padding:30px 20px}h1{font-size:clamp(26px,4vw,40px);line-height:1.2;margin:12px 0}h2{margin:0 0 16px}header p{color:#dbeafe;margin:0}.eyebrow{font-size:12px;letter-spacing:2px;font-weight:700}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:18px}.card{background:white;border:1px solid #dbe4ee;border-radius:14px;padding:24px;display:flex;flex-direction:column}.card h3{margin:0;font-size:21px}.card p{color:#475569;flex:1}.btn{display:block;text-align:center;background:#176b70;color:white;text-decoration:none;font-weight:650;padding:12px;border-radius:8px}.btn:hover{background:#12565a}a:focus-visible{outline:3px solid #e59b24;outline-offset:4px}.notice{background:#fff7e6;border:1px solid #e8d4a8;border-radius:10px;padding:14px 18px;margin:24px 0}.tools{display:flex;flex-wrap:wrap;gap:16px}.tools a{color:#185b75;font-weight:600}footer{border-top:1px solid #dbe4ee;margin-top:30px;padding:20px 0;color:#475569;font-size:14px}
</style></head><body><header><div class="wrap"><div class="eyebrow">PATIENT-CENTRIC RESEARCH PORTAL</div><h1>Blockchain Healthcare Research System</h1><p>Cloud-based hospital connectivity and patient-controlled medical report sharing</p></div></header>
<main><h2>Choose your portal</h2><div class="cards">
<section class="card"><h3>Register New Hospital</h3><p>Create a new hospital account to participate in the research demonstration.</p><a class="btn" href="{{ url_for('register_hospital') }}">Register Hospital</a></section>
<section class="card"><h3>Hospital Login</h3><p>Manage patients, upload encrypted reports and request access to shared records.</p><a class="btn" href="{{ url_for('hospital_login') }}">Hospital Login</a></section>
<section class="card"><h3>Patient Login</h3><p>View your reports and manage hospital access requests.</p><a class="btn" href="{{ url_for('patient_login') }}">Sign In</a><a href="{{ url_for('patient_signup') }}" style="margin-top:12px;color:#185b75">Sign Up</a><a href="{{ url_for('patient_forgot_password') }}" style="margin-top:8px;color:#185b75">Forgot Password</a></section>
<section class="card"><h3>Admin Login</h3><p>Manage registered hospitals.</p><a class="btn" href="{{ url_for('admin_login') }}">Admin Login</a></section></div><div class="notice"><strong>Research prototype — fictional data only.</strong> Do not upload real medical records. Portal report access uses database-based patient consent. Sepolia is a separate research demonstration.</div>
<h2>Research tools</h2><div class="tools"><a href="{{ url_for('sepolia_demo') }}">Ethereum Sepolia Smart Contract Demo</a><a href="{{ url_for('db_test') }}">Cloud Database Status</a></div><footer>Blockchain Healthcare Research System | Demonstration only</footer></main></body></html>""")

@app.route("/db-test")
def db_test():
    try:
        conn = psycopg2.connect(
            os.environ["DATABASE_URL"],
            connect_timeout=10
        )

        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()

        conn.close()

        return "<h2>Cloud Database Connected Successfully</h2>"

    except Exception as e:
        app.logger.error(
            "Database test failed: %s",
            type(e).__name__
        )
        return "<h2>Database Connection Failed</h2>", 503
def create_hospital_table():
    conn = psycopg2.connect(
        os.environ["DATABASE_URL"]
    )

    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS hospitals (
                        hospital_id SERIAL PRIMARY KEY,
                        hospital_name VARCHAR(200) NOT NULL,
                        email VARCHAR(200) UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        city VARCHAR(100) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
    finally:
        conn.close()


create_hospital_table()
# Preserve existing accounts; new registrations require approval.
from contextlib import closing
with closing(psycopg2.connect(os.environ['DATABASE_URL'])) as conn, conn, conn.cursor() as cur:
    cur.execute("ALTER TABLE hospitals ADD COLUMN IF NOT EXISTS admin_status TEXT NOT NULL DEFAULT 'Active'")
    cur.execute("ALTER TABLE hospitals ALTER COLUMN admin_status SET DEFAULT 'Pending'")
from flask import request
from werkzeug.security import generate_password_hash

@app.route("/register-hospital", methods=["GET", "POST"])
def register_hospital():

    if request.method == "POST":

        name = request.form["hospital_name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        city = request.form["city"].strip()

        if not name or not email or not city or len(password) < 12:
            return "Invalid registration details", 400

        password_hash = generate_password_hash(password)

        conn = None

        try:
            conn = psycopg2.connect(
                os.environ["DATABASE_URL"],
                connect_timeout=10
            )

            with conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO hospitals
                        (hospital_name, email, password_hash, city)
                        VALUES (%s, %s, %s, %s)
                        RETURNING hospital_id
                    """, (name, email, password_hash, city))

                    hospital_id = cur.fetchone()[0]
                    ledger_append(cur, "Hospital Registered", "hospital", str(hospital_id))

            return f"""
            <h2>Hospital Registered Successfully — Pending Admin Approval</h2>
            <p>Hospital ID: {hospital_id}</p>
            <a href="/">Home</a>
            """

        except psycopg2.errors.UniqueViolation:
            return "Email already registered", 409

        except Exception as e:
            app.logger.error(
                "Registration failed: %s",
                type(e).__name__
            )
            return "Hospital Registration Failed", 500

        finally:
            if conn is not None:
                conn.close()

    return """
    <h1>Hospital Registration</h1>
    <p class="intro">Register your hospital for the research demonstration. An administrator will review your application.</p>
    <form method="POST" class="field-grid">
        <label>Hospital name<input type="text" name="hospital_name" maxlength="200" autocomplete="organization" required></label>
        <label>Hospital email<input type="email" name="email" maxlength="200" autocomplete="email" required></label>
        <label>Password<input type="password" name="password" minlength="12" autocomplete="new-password" required><small>At least 12 characters.</small></label>
        <label>City<input type="text" name="city" maxlength="100" autocomplete="address-level2" required></label>
        <button type="submit">Register Hospital</button>
    </form>
    <p class="form-footer">Already registered? <a href="/hospital-login">Hospital Login</a></p>
    """
@app.route("/hospital-login", methods=["GET", "POST"])
def hospital_login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = psycopg2.connect(
            os.environ["DATABASE_URL"]
        )

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT hospital_id, password_hash
                    FROM hospitals WHERE email = %s AND admin_status = 'Active'""",
                    (email,)
                )

                hospital = cur.fetchone()

        finally:
            conn.close()

        if hospital and check_password_hash(
            hospital[1], password
        ):
            session.clear()
            session["hospital_id"] = hospital[0]

            return redirect(
                url_for("hospital_dashboard")
            )

        return "Invalid Email or Password", 401

    return """
    <h1>Hospital Login</h1>
    <p class="intro">Sign in with your approved hospital account.</p>
    <form method="POST" class="field-grid">
        <label>Hospital email<input type="email" name="email" autocomplete="username" required></label>
        <label>Password<input type="password" name="password" autocomplete="current-password" required></label>
        <button type="submit">Login</button>
    </form>
    <p class="form-footer">New hospital? <a href="/register-hospital">Register Hospital</a></p>
    """


@app.route("/hospital-dashboard")
def hospital_dashboard():
    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hospital Dashboard | Blockchain Healthcare Research</title>
<style>
:root{color-scheme:light;--ink:#183247;--muted:#577084;--line:#dce6ec;--accent:#087b78;--surface:#fff;--canvas:#edf3f6}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--canvas);font:15px/1.45 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
a{color:inherit;text-decoration:none}a:focus-visible,button:focus-visible{outline:3px solid #0cb2b2;outline-offset:4px}
.topbar{background:#fff;border-bottom:1px solid var(--line)}
.top-inner{max-width:1280px;min-height:70px;margin:0 auto;padding:12px 30px;display:flex;align-items:center;justify-content:space-between;gap:20px}
.brand{display:flex;align-items:center;gap:12px;font-size:15px;line-height:1.22;font-weight:720}
.brand-mark{width:42px;height:42px;border-radius:11px;background:#087976;color:#fff;display:grid;place-items:center;font-size:32px;line-height:1;font-weight:400;flex:none}
.top-actions{display:flex;align-items:center;gap:12px}
.home-link,.logout{font:650 14px/1.25 system-ui,sans-serif;padding:11px 16px;border-radius:8px}
.home-link:hover{background:#edf5f6}
.logout{background:#fff;color:#375165;border:1px solid #cbdbe4;cursor:pointer}
.logout:hover{background:#e8f2f5}
.top-actions form{margin:0}
main{max-width:1280px;margin:0 auto;padding:25px 30px 30px}
.hero{position:relative;overflow:hidden;isolation:isolate;border-radius:18px;min-height:170px;display:flex;align-items:center;background:linear-gradient(105deg,#103449 0%,#134b5d 65%,#176d73 100%);color:#fff;box-shadow:0 7px 22px #143e5417}
.hero-photo{position:absolute;right:0;top:0;bottom:0;width:49%;z-index:-2;background:url('/portal-visual') no-repeat 0 12%;background-size:200% auto}
.hero::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,#103449 0%,#103b4d 41%,#144658dc 55%,#123d4f22 88%);}
.hero-copy{padding:28px 34px;max-width:660px}
.hero h1{font-size:clamp(29px,3vw,41px);letter-spacing:-.9px;line-height:1.12;margin:0 0 11px;font-weight:750}
.hero p{color:#d8edf0;margin:0;font-size:15px}
.dashboard-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:23px}
.group{background:var(--surface);border:1px solid var(--line);border-radius:15px;overflow:hidden;box-shadow:0 3px 13px #18394c08;display:flex;flex-direction:column}
.group-heading{display:flex;align-items:center;gap:11px;padding:17px 20px 10px}
.group-heading:before{content:"";width:4px;height:23px;background:var(--group-color,#087b78);border-radius:5px;flex:none}
.group-heading h2{font-size:18px;font-weight:730;letter-spacing:-.2px;line-height:1.25;margin:0}
.reports{--group-color:#417d9a}.sharing{--group-color:#377a8a}.blockchain{--group-color:#55688b}
.menu-list{display:grid;gap:7px;padding:2px 13px 13px;margin:0;list-style:none}
.menu-item{display:flex;align-items:center;gap:13px;border:1px solid #e4ecef;border-radius:10px;background:#f9fbfc;padding:10px 12px;min-height:61px;transition:background .15s,border-color .15s,box-shadow .15s}
.menu-item:hover{border-color:#9bbfc4;background:#f0f8f8;box-shadow:0 2px 8px #0c6f7010}
.menu-title{display:block;font-size:14.5px;font-weight:720;letter-spacing:-.1px}
.menu-detail{display:block;font-size:12px;color:var(--muted);margin-top:2px}
.menu-copy{flex:1;min-width:0}
.icon{width:35px;height:35px;border:1px solid #d5e7e9;background:#e9f5f4;color:#087574;border-radius:9px;display:grid;place-items:center;flex:0 0 35px;position:relative;font-size:20px;font-weight:650;line-height:1}
.reports .icon{background:#eaf3fa;color:#32688b;border-color:#d6e4ef}
.sharing .icon{background:#e9f4f5;color:#2a7280;border-color:#d5e6e9}
.blockchain .icon{background:#eef0f8;color:#4b618c;border-color:#dfe3ef}
.arrow{color:#26797b;flex:0 0 auto;font-size:19px;line-height:1;margin-left:2px}
.icon-search:before{content:"";width:12px;height:12px;border:2px solid currentColor;border-radius:50%;position:absolute;left:8px;top:7px}
.icon-search:after{content:"";width:9px;height:2px;background:currentColor;position:absolute;left:20px;top:22px;transform:rotate(45deg);border-radius:2px}
.icon-list:before{content:"";width:15px;height:18px;border:1.7px solid currentColor;border-radius:3px;position:absolute;left:9px;top:7px}
.icon-list:after{content:"";position:absolute;left:13px;top:12px;width:9px;height:2px;background:currentColor;box-shadow:0 4px currentColor,0 8px currentColor}
.icon-lock:before{content:"";width:11px;height:9px;border:2px solid currentColor;border-bottom:0;border-radius:7px 7px 0 0;position:absolute;top:7px;left:10px}
.icon-lock:after{content:"";border:2px solid currentColor;width:15px;height:11px;border-radius:3px;position:absolute;top:15px;left:8px}
.icon-record:before{content:"";width:15px;height:19px;border:1.7px solid currentColor;border-radius:3px;position:absolute;left:9px;top:6px}
.icon-record:after{content:"+";position:absolute;left:12px;top:9px;font-size:18px;font-weight:650}
.icon-ledger:before{content:"";width:16px;height:18px;border:1.7px solid currentColor;border-radius:3px;position:absolute;left:9px;top:7px}
.icon-ledger:after{content:"";position:absolute;left:13px;top:12px;width:9px;height:2px;background:currentColor;box-shadow:0 5px currentColor}
.footer{margin-top:20px;color:var(--muted);font-size:12px;display:flex;justify-content:space-between;gap:12px;border-top:1px solid #d8e3e9;padding-top:13px}
@media(min-width:1100px){.dashboard-grid{grid-template-columns:1.04fr 1fr}.group-heading{padding-top:16px}}
@media(max-width:760px){.top-inner{padding:12px 17px;min-height:64px;gap:10px}.brand{font-size:12px;gap:8px}.brand-mark{width:35px;height:35px;font-size:26px}.top-actions{gap:4px}.home-link,.logout{padding:9px 10px;font-size:12px}main{padding:17px 16px 24px}.hero{min-height:155px}.hero-copy{padding:25px 22px;max-width:100%}.hero-photo{width:45%;background-size:auto 210%;background-position:0 0}.hero::after{background:linear-gradient(90deg,#103449 0%,#103b4d 49%,#144658bb 75%,#123d4f66 100%)}.hero h1{font-size:28px}.hero p{font-size:13px;max-width:27ch}.dashboard-grid{grid-template-columns:1fr;gap:15px;margin-top:17px}.group-heading{padding-top:16px}.menu-item{min-height:64px}.footer{flex-direction:column;gap:4px}}
@media(max-width:350px){.top-actions{gap:0}.brand-mark{display:none}.brand{font-size:11px}.hero-copy{padding:22px 18px}.hero h1{font-size:25px}}
@media(prefers-reduced-motion:reduce){.menu-item{transition:none}}
</style>
</head>
<body>
<header class="topbar"><div class="top-inner">
  <a href="/" class="brand"><span class="brand-mark" aria-hidden="true">+</span><span>Blockchain Healthcare<br>Research System</span></a>
  <nav class="top-actions" aria-label="Account navigation">
    <a href="/" class="home-link">Home</a>
    <form action="/hospital-logout" method="post"><button class="logout" type="submit">Log out</button></form>
  </nav>
</div></header>
<main>
<section class="hero" aria-labelledby="dashboard-title">
  <div class="hero-photo" aria-hidden="true"></div>
  <div class="hero-copy"><h1 id="dashboard-title">Hospital Dashboard</h1><p>Research prototype — fictional patient data only.</p></div>
</section>
<div class="dashboard-grid">
  <section class="group patients" aria-labelledby="patients-title">
    <div class="group-heading"><h2 id="patients-title">Patient Management</h2></div>
    <ul class="menu-list">
      <li><a class="menu-item" href="/register-patient"><span class="icon" aria-hidden="true">+</span><span class="menu-copy"><span class="menu-title">Register Patient</span><span class="menu-detail">Create a patient record and verify mobile</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/view-patients"><span class="icon icon-search" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">View Patients</span><span class="menu-detail">Search records and send Patient IDs</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/hospital-patient-signups"><span class="icon icon-list" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Patient Signup Requests</span><span class="menu-detail">Review self-signups and share your Hospital ID</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/patient-enrollment"><span class="icon icon-lock" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Enroll Patient Login</span><span class="menu-detail">Set a patient account password at the registering hospital</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/hospital-patient-recovery"><span class="icon icon-lock" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Patient Password Recovery</span><span class="menu-detail">Request approval and issue recovery codes</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
    </ul>
  </section>
  <section class="group reports" aria-labelledby="reports-title">
    <div class="group-heading"><h2 id="reports-title">Medical Reports</h2></div>
    <ul class="menu-list">
      <li><a class="menu-item" href="/upload-report"><span class="icon" aria-hidden="true">↑</span><span class="menu-copy"><span class="menu-title">Upload Medical Report</span><span class="menu-detail">Encrypt and store a research medical file</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/view-reports"><span class="icon icon-record" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">View Medical Reports</span><span class="menu-detail">Review stored reports and verify integrity</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
    </ul>
  </section>
  <section class="group sharing" aria-labelledby="sharing-title">
    <div class="group-heading"><h2 id="sharing-title">Inter-Hospital Connectivity</h2></div>
    <ul class="menu-list">
      <li><a class="menu-item" href="/sharing"><span class="icon icon-search" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Patient Search &amp; Access Requests</span><span class="menu-detail">Find patients and request permission to view reports</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/shared-reports"><span class="icon icon-list" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Shared Reports</span><span class="menu-detail">View reports approved by patients</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
    </ul>
  </section>
  <section class="group blockchain" aria-labelledby="blockchain-title">
    <div class="group-heading"><h2 id="blockchain-title">Blockchain &amp; Verification</h2></div>
    <ul class="menu-list">
      <li><a class="menu-item" href="/audit-ledger"><span class="icon icon-ledger" aria-hidden="true"></span><span class="menu-copy"><span class="menu-title">Blockchain Audit Ledger</span><span class="menu-detail">Review hash-linked research audit records</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
      <li><a class="menu-item" href="/sepolia"><span class="icon" aria-hidden="true">◇</span><span class="menu-copy"><span class="menu-title">Sepolia Smart Contract Demo</span><span class="menu-detail">Explore the Ethereum test-network demonstration</span></span><span class="arrow" aria-hidden="true">→</span></a></li>
    </ul>
  </section>
</div>

</main>
</body>
</html>
"""


@app.route("/hospital-logout", methods=["POST"])
def hospital_logout():

    session.clear()

    return redirect(url_for("hospital_login"))
def create_patient_table():
    conn = psycopg2.connect(
        os.environ["DATABASE_URL"],
        connect_timeout=10
    )

    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS patients (
                        patient_id VARCHAR(50) PRIMARY KEY,
                        hospital_id INTEGER NOT NULL
                            REFERENCES hospitals(hospital_id),
                        patient_name VARCHAR(200) NOT NULL,
                        age INTEGER CHECK (age >= 0 AND age <= 120),
                        gender VARCHAR(30),
                        created_at TIMESTAMP
                            DEFAULT CURRENT_TIMESTAMP
                    )
                """)
    finally:
        conn.close()


create_patient_table()
with psycopg2.connect(os.environ['DATABASE_URL']) as migration_conn:
    with migration_conn.cursor() as cur:
        cur.execute("CREATE SEQUENCE IF NOT EXISTS patient_short_seq START 100001")
        cur.execute("ALTER TABLE patients ADD COLUMN IF NOT EXISTS short_id TEXT")
        cur.execute("ALTER TABLE patients ALTER COLUMN short_id SET DEFAULT ('PAT' || nextval('patient_short_seq')::text)")
        cur.execute("UPDATE patients SET short_id=DEFAULT WHERE short_id IS NULL")
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS patients_short_id_unique ON patients(short_id)")
        cur.execute("ALTER TABLE patients ADD COLUMN IF NOT EXISTS mobile_number TEXT")
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS patients_mobile_unique ON patients(mobile_number)")
migration_conn.close()
import uuid
import secrets
from flask import render_template_string

# 2Factor research integration. OTP and patient-ID SMS are independent, off by default.
import re
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

with closing(psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=10)) as conn, conn, conn.cursor() as cur:
    cur.execute("ALTER TABLE patients ADD COLUMN IF NOT EXISTS mobile_verified_at TIMESTAMPTZ")
    cur.execute("ALTER TABLE patients ADD COLUMN IF NOT EXISTS patient_id_sms_status TEXT NOT NULL DEFAULT 'Not requested'")
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_registration_otp (
        challenge_id TEXT PRIMARY KEY, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
        phone_tag TEXT NOT NULL, mobile_number TEXT, patient_name TEXT, age INTEGER, gender TEXT,
        provider_session TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
        state TEXT NOT NULL DEFAULT 'sending')""")
    cur.execute("ALTER TABLE patient_registration_otp ADD COLUMN IF NOT EXISTS existing_patient_id TEXT")
    cur.execute("CREATE INDEX IF NOT EXISTS registration_otp_phone_idx ON patient_registration_otp(phone_tag,created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS registration_otp_hospital_idx ON patient_registration_otp(hospital_id,created_at)")
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_id_sms_attempts (
        attempt_id TEXT PRIMARY KEY, patient_id VARCHAR(50) NOT NULL REFERENCES patients(patient_id),
        hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), status TEXT NOT NULL)""")
    cur.execute("CREATE INDEX IF NOT EXISTS patient_id_sms_attempt_idx ON patient_id_sms_attempts(patient_id,created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS patient_id_sms_attempt_time_idx ON patient_id_sms_attempts(created_at)")
    cur.execute("ALTER TABLE patients ADD COLUMN IF NOT EXISTS patient_id_whatsapp_status TEXT NOT NULL DEFAULT 'Not requested'")
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_id_whatsapp_attempts (
        attempt_id TEXT PRIMARY KEY, patient_id VARCHAR(50) NOT NULL REFERENCES patients(patient_id),
        hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), status TEXT NOT NULL)""")
    cur.execute("CREATE INDEX IF NOT EXISTS whatsapp_attempt_patient_idx ON patient_id_whatsapp_attempts(patient_id,created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS whatsapp_attempt_time_idx ON patient_id_whatsapp_attempts(created_at)")


def otp_enabled():
    # Test mode uses provider-confirmed fallback; voice_demo uses the direct Voice OTP API.
    return os.environ.get('OTP_ENABLED','false').strip().lower() == 'true'


def sms_enabled():
    # Both switches must be enabled only after operator DLT registration and mapping.
    return all(os.environ.get(name,'false').strip().lower() == 'true'
               for name in ('SMS_ENABLED','SMS_DLT_APPROVED'))


def messaging_mode():
    return os.environ.get('MESSAGING_MODE','test').strip().lower()


def flag_enabled(name):
    return os.environ.get(name,'false').strip().lower() == 'true'


def approved_pilot(hid):
    # Explicit operator and organization approval, not merely an active hospital account.
    allowed={x.strip() for x in os.environ.get('MESSAGING_APPROVED_HOSPITAL_IDS','').split(',') if x.strip()}
    return (messaging_mode()=='approved_pilot' and flag_enabled('TWOFACTOR_PRODUCTION_APPROVED')
            and flag_enabled('SMS_DLT_APPROVED') and str(hid) in allowed
            and bool(allowed) and all(re.fullmatch(r'[1-9][0-9]*',x) for x in allowed))


def voice_demo_hospital(hid):
    # Provider confirmed Voice OTP for consenting demo participants only.
    # No DLT or production approval is inferred; explicit research scope is required.
    ids={x.strip() for x in os.environ.get('VOICE_OTP_DEMO_HOSPITAL_IDS','').split(',') if x.strip()}
    return (messaging_mode()=='voice_demo' and flag_enabled('VOICE_OTP_DEMO_APPROVED')
            and bool(ids) and all(re.fullmatch(r'[1-9][0-9]*',x) for x in ids)
            and str(hid) in ids)


def test_mobile_numbers():
    return {n.strip() for n in os.environ.get('SMS_TEST_NUMBERS','').split(',') if n.strip()}


def otp_recipient_allowed(mobile,config):
    # None denotes dynamic consented registration at an explicitly authorized research hospital.
    return bool(isinstance(mobile,str) and re.fullmatch(r'[6-9][0-9]{9}',mobile)
                and (config[1] is None or mobile in config[1]))


def otp_config(hid=None, *, force_test=False):
    key = os.environ.get('TWOFACTOR_API_KEY','').strip()
    numbers = test_mobile_numbers()
    expiry = int(os.environ.get('OTP_EXPIRY_SECONDS','300'))
    if (not otp_enabled() or os.environ.get('SMS_PROVIDER','2factor').strip().lower() != '2factor'
        or not key or not 60 <= expiry <= 300 or messaging_mode() not in ('test','voice_demo','approved_pilot')):
        raise ValueError('OTP configuration incomplete')
    if not force_test and voice_demo_hospital(hid):
        # The dynamic recipient scope is available only to the approved hospital registration flow.
        # Dedicated Voice OTP, not SMS, is used for this limited research demonstration.
        return key,None,expiry,'VOICE'
    if messaging_mode()=='approved_pilot' and not force_test:
        if not approved_pilot(hid):
            raise ValueError('Pilot messaging is not authorized for this hospital')
        # The 2Factor account must be confirmed to use the approved default OTP template
        # and the existing V1 AUTOGEN / VERIFY API by the provider before this mode is enabled.
        return key,None,expiry,'SMS'
    if not numbers or any(not re.fullmatch(r'[6-9][0-9]{9}',n) for n in numbers):
        raise ValueError('Test phone configuration incomplete')
    return key,numbers,expiry,'SMS'


def otp_channel(hid=None):
    return 'SMS' if approved_pilot(hid) else 'voice call'


def patient_id_sms_config():
    # Not required for voice OTP. Only use after DLT and explicit recipient consent.
    key = os.environ.get('TWOFACTOR_API_KEY','').strip()
    template = os.environ.get('TWOFACTOR_SMS_TEMPLATE','').strip()
    sender = os.environ.get('TWOFACTOR_SENDER_ID','').strip()
    if (not sms_enabled() or os.environ.get('SMS_PROVIDER','2factor').strip().lower() != '2factor'
        or not key or not template or not re.fullmatch(r'[A-Za-z]{6}',sender)):
        raise ValueError('Patient ID SMS configuration incomplete')
    return key, template, sender


class NoSMSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def twofactor_error_category(payload):
    # Emit only fixed categories, never provider-supplied values.
    if not isinstance(payload,dict):
        return 'unexpected_response'
    details = payload.get('Details','')
    if not isinstance(details,str):
        return 'unexpected_response'
    msg = details.lower()
    if any(x in msg for x in ('insufficient', 'balance', 'credit')):
        return 'credits_or_balance'
    if any(x in msg for x in ('api key','api_key','apikey','unauthorized','authentication')):
        return 'api_authentication'
    if any(x in msg for x in ('whitelist','blacklist','not allowed','not permitted','permission','trial','test number','restrict')):
        return 'account_or_recipient_restriction'
    if any(x in msg for x in ('mobile','phone number','phone_number','invalid number')):
        return 'recipient_format_or_status'
    if any(x in msg for x in ('method','endpoint','invalid url')):
        return 'api_method_or_endpoint'
    if any(x in msg for x in ('rate limit','too many','limit exceeded')):
        return 'provider_rate_limit'
    if any(x in msg for x in ('template','dlt')):
        return 'template_or_routing'
    return 'unclassified_provider_response'


def twofactor_request(url, method='GET', data=None):
    # Do not log provider URLs, bodies, OTPs, or exceptions (they may contain secrets).
    from urllib.error import HTTPError
    voice = '/VOICE/' in url
    try:
        req = Request(url, data=data, method=method, headers={'Accept':'application/json'})
        with build_opener(NoSMSRedirect()).open(req, timeout=8) as response:
            payload = json.loads(response.read(16384))
        if voice and (not isinstance(payload,dict) or not payload):
            app.logger.warning('2Factor Voice OTP: empty or unexpected JSON response')
        return payload if isinstance(payload,dict) else {}
    except HTTPError as exc:
        if voice:
            category = 'unclassified_provider_response'
            try:
                with exc:
                    category = twofactor_error_category(json.loads(exc.read(16384)))
            except Exception:
                pass
            app.logger.warning('2Factor Voice OTP: HTTP %s; category=%s',exc.code,category)
        else:
            app.logger.warning('2Factor request did not return a usable response')
        return {}
    except Exception:
        if voice:
            app.logger.warning('2Factor Voice OTP: network timeout or unreadable response')
        else:
            app.logger.warning('2Factor request did not return a usable response')
        return {}


def twofactor_send_otp(mobile, config, *, password_reset=False):
    key, numbers, _, transport = config
    enabled = (password_reset_config() == config and transport == 'VOICE') if password_reset else otp_enabled()
    if not enabled or not otp_recipient_allowed(mobile,config):
        return None
    # Dedicated Voice OTP for approved demo hospitals. Existing test mode uses the
    # SMS OTP endpoint with the provider's confirmed voice fallback.
    if transport not in ('VOICE','SMS'): return None
    # Account-specific 2Factor support confirmation (21 Dec 2026):
    # direct Voice AUTOGEN requires GET and a bare 10-digit Indian mobile.
    # Keep the existing SMS fallback number format, which support also permits.
    recipient = mobile if transport=='VOICE' else '+91'+mobile
    parts = [key,transport,recipient,'AUTOGEN']
    url = 'https://2factor.in/API/V1/'+'/'.join(quote(p,safe='') for p in parts)
    # Never auto-retry: an ambiguous response may still have initiated a call.
    payload = twofactor_request(url,method='GET')
    sid = payload.get('Details','')
    if isinstance(sid,str):
        sid = sid.strip()
    # Support supplied the direct Voice AUTOGEN JSON schema: Details is a UUID session ID.
    # For password recovery accept that shape only; never confuse an OTP or message with a session ID.
    sid_pattern = r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}' if password_reset else r'[A-Za-z0-9-]{8,128}'
    if payload.get('Status') == 'Success' and isinstance(sid,str) and re.fullmatch(sid_pattern,sid):
        return sid
    if transport=='VOICE' and payload:
        category = 'unexpected_success_payload' if payload.get('Status')=='Success' else twofactor_error_category(payload)
        app.logger.warning('2Factor Voice OTP send not confirmed: category=%s',category)
    return None


def twofactor_verify_otp(provider_session, code, config, *, password_reset=False):
    transport = config[3]
    enabled = (password_reset_config() == config and transport == 'VOICE') if password_reset else otp_enabled()
    if not enabled or transport not in ('VOICE','SMS'):
        return False
    # Support confirmed that SMS/VERIFY verifies both Voice and SMS AUTOGEN
    # sessions. The OTP must still match the server-stored provider session.
    sid_pattern = r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}' if password_reset else r'[A-Za-z0-9-]{8,128}'
    if not isinstance(provider_session,str) or not re.fullmatch(sid_pattern,provider_session):
        return False
    if not isinstance(code,str) or not re.fullmatch(r'[0-9]{4,6}',code):
        return False
    parts = [config[0],'SMS','VERIFY',provider_session,code]
    payload = twofactor_request('https://2factor.in/API/V1/'+'/'.join(quote(p,safe='') for p in parts))
    return payload.get('Status') == 'Success' and payload.get('Details') == 'OTP Matched'


def twofactor_send_patient_id(mobile, short_id, config):
    # Legacy 2Factor template API: approved one-variable template, var1 = Patient ID.
    # Confirm the template and API format in the account before enabling.
    if not sms_enabled():
        return False
    key, template, sender = config
    params = {'module':'TRANS_SMS','apikey':key,'to':mobile,'from':sender,
              'templatename':template,'var1':short_id}
    payload = twofactor_request('https://2factor.in/API/R1/?'+urlencode(params))
    return payload.get('Status') == 'Success'


def patient_message_allowed(mobile, verified, hid=None):
    if messaging_mode() not in ('test','voice_demo','approved_pilot'):
        return False
    # Voice demo approval alone never expands SMS or WhatsApp recipient eligibility.
    # Only separately approved SMS pilots may use the broader notification scope.
    eligible=(approved_pilot(hid) if messaging_mode()=='approved_pilot' else mobile in test_mobile_numbers())
    return bool(verified and isinstance(mobile,str) and
                re.fullmatch(r'[6-9][0-9]{9}',mobile) and eligible)


def patient_id_message(short_id):
    return f'Your research demo registration is successful. Your Patient ID is {short_id}. - Healthcare Research System'


def send_patient_id_notification(pid,hid,expected_mobile):
    # Called only after explicit consent. One common rate limit for new registration and resend.
    if not sms_enabled():
        return 'Not sent — SMS disabled until DLT setup is complete'
    try:
        config = patient_id_sms_config()
    except ValueError:
        return 'Not sent — Patient ID SMS configuration incomplete'
    attempt_id = secrets.token_hex(24)
    try:
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(752619147)")
            cur.execute("""SELECT mobile_number,short_id,mobile_verified_at IS NOT NULL
                FROM patients WHERE patient_id=%s AND hospital_id=%s FOR UPDATE""",(pid,hid))
            row = cur.fetchone()
            if not row or row[0]!=expected_mobile or not patient_message_allowed(row[0],row[2],hid):
                return 'Not sent — verified test recipient unavailable'
            mobile,short_id,_ = row
            cur.execute("SELECT 1 FROM patient_id_sms_attempts WHERE patient_id=%s AND created_at>NOW()-INTERVAL '2 minutes'",(pid,))
            if cur.fetchone(): return 'Not sent — wait at least two minutes before another request'
            cur.execute("SELECT count(*) FROM patient_id_sms_attempts WHERE patient_id=%s AND created_at>NOW()-INTERVAL '1 day'",(pid,))
            if cur.fetchone()[0]>=3: return 'Not sent — daily patient SMS limit reached'
            cur.execute("SELECT count(*) FROM patient_id_sms_attempts WHERE hospital_id=%s AND created_at>NOW()-INTERVAL '1 hour'",(hid,))
            if cur.fetchone()[0]>=20: return 'Not sent — hourly hospital SMS limit reached'
            cur.execute("SELECT count(*) FROM patient_id_sms_attempts WHERE created_at>NOW()-INTERVAL '1 day'")
            if cur.fetchone()[0]>=50: return 'Not sent — daily research SMS limit reached'
            cur.execute("INSERT INTO patient_id_sms_attempts(attempt_id,patient_id,hospital_id,status) VALUES (%s,%s,%s,%s)",
                        (attempt_id,pid,hid,'Pending'))
            cur.execute("UPDATE patients SET patient_id_sms_status=%s WHERE patient_id=%s AND hospital_id=%s",('Pending',pid,hid))
        # The attempt is committed before contacting the provider. Never auto-retry.
        accepted = twofactor_send_patient_id(mobile,short_id,config)
        status = 'Accepted by provider (delivery not confirmed)' if accepted else 'Not confirmed by provider'
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("UPDATE patient_id_sms_attempts SET status=%s WHERE attempt_id=%s",(status,attempt_id))
            cur.execute("""UPDATE patients SET patient_id_sms_status=%s WHERE patient_id=%s AND hospital_id=%s
                AND NOT EXISTS (SELECT 1 FROM patient_id_sms_attempts newer, patient_id_sms_attempts this_attempt
                   WHERE this_attempt.attempt_id=%s AND newer.patient_id=%s AND newer.created_at>this_attempt.created_at)""",
                (status,pid,hid,attempt_id,pid))
        return status
    except psycopg2.Error:
        app.logger.warning('Patient ID SMS operation could not be completed')
        return 'SMS outcome unavailable — check provider logs before retrying'


def whatsapp_enabled():
    return flag_enabled('WHATSAPP_ENABLED') and flag_enabled('WHATSAPP_TEMPLATE_APPROVED')


def whatsapp_config():
    token=os.environ.get('WHATSAPP_ACCESS_TOKEN','').strip()
    phone_id=os.environ.get('WHATSAPP_PHONE_NUMBER_ID','').strip()
    version=os.environ.get('WHATSAPP_API_VERSION','').strip()
    template=os.environ.get('WHATSAPP_PATIENT_ID_TEMPLATE','').strip()
    language=os.environ.get('WHATSAPP_TEMPLATE_LANGUAGE','en_US').strip()
    if (not whatsapp_enabled() or not token or not re.fullmatch(r'[0-9]{5,30}',phone_id)
        or not re.fullmatch(r'v[0-9]{1,3}\.[0-9]{1,2}',version)
        or not re.fullmatch(r'[a-z0-9_]{1,512}',template) or not re.fullmatch(r'[a-z]{2,3}(?:_[A-Z]{2})?',language)):
        raise ValueError('WhatsApp configuration incomplete')
    return token,phone_id,version,template,language


def whatsapp_send_template(mobile,short_id,config):
    # Official Meta Cloud API. Approved positional body parameter {{1}} is the research Patient ID.
    token,phone_id,version,template,language=config
    payload={'messaging_product':'whatsapp','to':'91'+mobile,'type':'template',
             'template':{'name':template,'language':{'code':language},
                         'components':[{'type':'body','parameters':[{'type':'text','text':short_id}]}]}}
    try:
        req=Request('https://graph.facebook.com/'+version+'/'+phone_id+'/messages',
                    data=json.dumps(payload).encode(),method='POST',
                    headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Accept':'application/json'})
        with build_opener(NoSMSRedirect()).open(req,timeout=10) as response:
            result=json.loads(response.read(16384))
        return bool(isinstance(result,dict) and result.get('messages') and result['messages'][0].get('id'))
    except Exception:
        # Do not log request URLs, responses, IDs, credentials or patient data.
        app.logger.warning('WhatsApp API outcome not confirmed')
        return False


def send_patient_id_whatsapp(pid,hid,expected_mobile):
    try:
        config=whatsapp_config()
    except ValueError:
        return 'Not sent — WhatsApp API configuration incomplete'
    attempt_id=secrets.token_hex(24)
    try:
        with closing(report_db()) as conn,conn,conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(752619148)")
            cur.execute("""SELECT mobile_number,short_id,mobile_verified_at IS NOT NULL
                FROM patients WHERE patient_id=%s AND hospital_id=%s FOR UPDATE""",(pid,hid))
            row=cur.fetchone()
            if not row or row[0]!=expected_mobile or not patient_message_allowed(row[0],row[2],hid):
                return 'Not sent — verified research recipient unavailable'
            mobile,short_id,_=row
            cur.execute("SELECT 1 FROM patient_id_whatsapp_attempts WHERE patient_id=%s AND created_at>NOW()-INTERVAL '2 minutes'",(pid,))
            if cur.fetchone(): return 'Not sent — wait at least two minutes before another request'
            cur.execute("SELECT count(*) FROM patient_id_whatsapp_attempts WHERE patient_id=%s AND created_at>NOW()-INTERVAL '1 day'",(pid,))
            if cur.fetchone()[0]>=3: return 'Not sent — daily patient WhatsApp limit reached'
            cur.execute("SELECT count(*) FROM patient_id_whatsapp_attempts WHERE hospital_id=%s AND created_at>NOW()-INTERVAL '1 hour'",(hid,))
            if cur.fetchone()[0]>=20: return 'Not sent — hourly hospital WhatsApp limit reached'
            cur.execute("SELECT count(*) FROM patient_id_whatsapp_attempts WHERE created_at>NOW()-INTERVAL '1 day'")
            if cur.fetchone()[0]>=50: return 'Not sent — daily research WhatsApp limit reached'
            cur.execute("INSERT INTO patient_id_whatsapp_attempts(attempt_id,patient_id,hospital_id,status) VALUES (%s,%s,%s,%s)",
                        (attempt_id,pid,hid,'Pending'))
            cur.execute("UPDATE patients SET patient_id_whatsapp_status=%s WHERE patient_id=%s AND hospital_id=%s",('Pending',pid,hid))
        # Commit the reserved attempt first. Do not retry automatically after ambiguous outcomes.
        accepted=whatsapp_send_template(mobile,short_id,config)
        status='Accepted by provider (delivery not confirmed)' if accepted else 'Not confirmed by provider'
        with closing(report_db()) as conn,conn,conn.cursor() as cur:
            cur.execute("UPDATE patient_id_whatsapp_attempts SET status=%s WHERE attempt_id=%s",(status,attempt_id))
            cur.execute("""UPDATE patients SET patient_id_whatsapp_status=%s WHERE patient_id=%s AND hospital_id=%s
                AND NOT EXISTS (SELECT 1 FROM patient_id_whatsapp_attempts newer, patient_id_whatsapp_attempts this_attempt
                   WHERE this_attempt.attempt_id=%s AND newer.patient_id=%s AND newer.created_at>this_attempt.created_at)""",
                (status,pid,hid,attempt_id,pid))
        return status
    except psycopg2.Error:
        app.logger.warning('Patient ID WhatsApp operation could not be completed')
        return 'WhatsApp outcome unavailable — check provider before retrying'


@app.route('/patient-id-message',methods=['POST'])
def patient_id_message_review():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    token = portal_csrf()
    hid = session['hospital_id']
    short_id = request.form.get('short_id','').strip()
    action = request.form.get('action','review')
    if action not in ('review','whatsapp','sms','whatsapp_api'):
        return 'Invalid message action.',400
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT patient_id,mobile_number,short_id,mobile_verified_at IS NOT NULL,patient_id_sms_status
            FROM patients WHERE short_id=%s AND hospital_id=%s""",(short_id,hid))
        row = cur.fetchone()
    if not row: return 'Patient unavailable.',404
    pid,mobile,short_id,verified,status = row
    if not patient_message_allowed(mobile,verified,hid):
        return render_template_string("""<h1>Patient ID Message</h1><p>Messaging is available only for verified, authorized research recipients. Verify the patient mobile first if needed.</p><p><a href="/register-patient">Verify Patient Mobile</a> | <a href="/view-patients">View Patients</a></p>"""),403
    message = patient_id_message(short_id)
    if action != 'review' and request.form.get('message_consent') != 'yes':
        return 'Recipient consent is required before preparing or sending a message.',400
    if action == 'whatsapp':
        link = 'https://wa.me/91'+mobile+'?text='+quote(message,safe='')
        return render_template_string("""<h1>Send Patient ID via WhatsApp</h1>
            <p>Patient ID: <strong>{{pid}}</strong></p><p>Verified mobile ending {{last4}}</p>
            <pre>{{message}}</pre>
            <p><a href="{{link}}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">Open WhatsApp</a></p>
            <p>Review the recipient and message in WhatsApp and press Send yourself. No message has been sent by this website.</p>
            <p><a href="/view-patients">View Patients</a></p>""",
            pid=short_id,last4=mobile[-4:],message=message,link=link)
    if action == 'whatsapp_api':
        result=send_patient_id_whatsapp(pid,hid,mobile)
        return render_template_string("""<h1>Patient ID WhatsApp</h1><p>Patient ID: <strong>{{pid}}</strong></p>
            <p>WhatsApp: {{result}}</p><p><a href="/view-patients">View Patients</a></p>""",pid=short_id,result=result)
    if action == 'sms':
        result=send_patient_id_notification(pid,hid,mobile)
        return render_template_string("""<h1>Patient ID SMS</h1><p>Patient ID: <strong>{{pid}}</strong></p>
            <p>SMS status: {{result}}</p><p><a href="/view-patients">View Patients</a></p>""",
            pid=short_id,result=result)
    return render_template_string("""<h1>Send Patient ID</h1>
        <p>Patient ID: <strong>{{pid}}</strong></p><p>Verified mobile ending {{last4}}</p><pre>{{message}}</pre>
        <p>Last SMS status: {{status}}</p>
        {% if not sms_on %}<p>SMS is unavailable until DLT setup is completed. WhatsApp sharing is available below.</p>{% endif %}
        <form method="post" action="{{url_for('patient_id_message_review')}}">
            <input type="hidden" name="csrf" value="{{token}}">
            <input type="hidden" name="short_id" value="{{pid}}">
            <label><input type="checkbox" name="message_consent" value="yes" required> The recipient has agreed to receive this fictional research Patient ID using my chosen channel.</label>
            <button name="action" value="whatsapp">Share via WhatsApp (manual)</button>
            {% if whatsapp_on %}<button name="action" value="whatsapp_api">Send via WhatsApp API</button>{% endif %}
            {% if sms_on %}<button name="action" value="sms">Send via SMS</button>{% endif %}
        </form><p><a href="/view-patients">View Patients</a></p>""",
        pid=short_id,last4=mobile[-4:],message=message,status=status,token=token,sms_on=sms_enabled(),whatsapp_on=whatsapp_enabled())


def registration_save(cur, hid, name, age, gender, mobile, verified, sms_status='Not requested', whatsapp_status='Not requested'):
    pid = 'PAT-' + uuid.uuid4().hex.upper()
    cur.execute("""INSERT INTO patients
        (patient_id,hospital_id,patient_name,age,gender,mobile_number,mobile_verified_at,patient_id_sms_status,patient_id_whatsapp_status)
        VALUES (%s,%s,%s,%s,%s,%s,CASE WHEN %s THEN NOW() ELSE NULL END,%s,%s)
        RETURNING short_id""",(pid,hid,name,age,gender,mobile,verified,sms_status,whatsapp_status))
    short_id = cur.fetchone()[0]
    ledger_append(cur,'Patient Registered (mobile verified)' if verified else 'Patient Registered','hospital',str(hid))
    return pid, short_id


def registration_success(short_id, verified, sms_status, existing=False, whatsapp_status=None):
    return render_template_string("""
    <h2>{{'Existing Patient Mobile Verified Successfully' if existing else 'Patient Registered Successfully'}}</h2>
    <p>Patient ID: <strong>{{pid}}</strong></p>
    <p>Mobile verification: {{'Verified' if verified else 'Not verified (demo mode)'}}</p>
    {% if existing %}<p>The existing Patient ID, patient details, medical history and login account are unchanged. No duplicate patient was created.</p>{% endif %}
    <p>Patient ID SMS: {{status}}</p>
    {% if whatsapp_status is not none %}<p>Patient ID WhatsApp: {{whatsapp_status}}</p>{% endif %}
    {% if verified %}
    <form method="post" action="{{url_for('patient_id_message_review')}}">
      <input type="hidden" name="csrf" value="{{message_csrf}}">
      <input type="hidden" name="short_id" value="{{pid}}">
      <button name="action" value="review">Send Patient ID (SMS / WhatsApp)</button>
    </form>
    {% endif %}
    {% if existing %}<p><a href="/patient-login">Patient Login</a> — use the existing account. If the account has not yet been enrolled, use <a href="/patient-enrollment">Enroll Patient Login</a>.</p>
    {% else %}<p><a href="/patient-enrollment">Enroll Patient Login</a> — let the patient set their own password at the registering hospital.</p>{% endif %}
    <p><a href="/register-patient">Register or Verify Another Patient</a> | <a href="/hospital-dashboard">Hospital Dashboard</a></p>
    """,pid=short_id,verified=verified,status=sms_status,existing=existing,whatsapp_status=whatsapp_status,
        message_csrf=session.setdefault('portal_csrf',secrets.token_hex(32)))


@app.route('/register-patient',methods=['GET','POST'])
def register_patient():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    live = otp_enabled()
    hid = session['hospital_id']
    if messaging_mode()=='approved_pilot' and (not live or not approved_pilot(hid)):
        return 'Pilot messaging is not activated for this hospital. Contact administrator.',503
    is_voice_demo = voice_demo_hospital(hid)
    if messaging_mode()=='voice_demo' and not live:
        return 'Voice OTP is disabled. Contact the research administrator.',503
    # No automated patient ID SMS/WhatsApp in the dynamic voice pilot until separately enabled.
    send_id_sms = live and sms_enabled() and not is_voice_demo
    send_id_whatsapp = live and whatsapp_enabled() and not is_voice_demo
    is_pilot = approved_pilot(hid)
    if request.method == 'POST':
        token = session.pop('patient_csrf',None)
        if not token or not hmac.compare_digest(token,request.form.get('csrf','')):
            return 'Invalid request. Reload the registration form.',400
        name = request.form.get('patient_name','').strip()
        gender = request.form.get('gender','')
        mobile = request.form.get('mobile_number','').strip()
        if not re.fullmatch(r'[0-9]{10}',mobile):
            return 'Enter a 10-digit mobile number.',400
        try:
            age = int(request.form.get('age',''))
        except ValueError:
            return 'Invalid age',400
        if not name or len(name)>200 or not 0<=age<=120 or gender not in ('Male','Female','Other'):
            return 'Invalid patient details',400
        hid = session['hospital_id']
        if not live:
            # Explicitly unverified fictional records; no SMS or OTP bypass in live mode.
            try:
                with closing(report_db()) as conn, conn, conn.cursor() as cur:
                    _, short_id = registration_save(cur,hid,name,age,gender,mobile,False,'Not sent — demo mode')
            except psycopg2.errors.UniqueViolation:
                return 'Mobile number already registered',409
            return registration_success(short_id,False,'Not sent — demo mode')
        try:
            config = otp_config(hid)
        except ValueError:
            return 'OTP is enabled but configuration is incomplete. Contact administrator.',503
        if not otp_recipient_allowed(mobile,config) or request.form.get('otp_consent') != 'yes':
            return 'Use an eligible mobile number with the recipient’s consent.',400
        cid = secrets.token_urlsafe(32)
        id_sms_consent = send_id_sms and request.form.get('patient_id_sms_consent') == 'yes'
        id_whatsapp_consent = send_id_whatsapp and request.form.get('patient_id_whatsapp_consent') == 'yes'
        phone_tag = hmac.new(app.secret_key.encode(),('registration-phone:'+mobile).encode(),hashlib.sha256).hexdigest()
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            # Serialize rate checks across workers; no provider call while holding this lock.
            cur.execute("SELECT pg_advisory_xact_lock(752619145)")
            cur.execute("DELETE FROM patient_registration_otp WHERE created_at < NOW()-INTERVAL '1 day'")
            cur.execute("""UPDATE patient_registration_otp SET mobile_number=NULL,patient_name=NULL,age=NULL,
                gender=NULL,provider_session=NULL,existing_patient_id=NULL,state='expired' WHERE expires_at<=NOW() AND state IN ('sending','sent')""")
            # Re-verification is available only to the hospital that owns the record.
            # A different hospital must use the established consent-based sharing flow.
            cur.execute('SELECT patient_id,hospital_id FROM patients WHERE mobile_number=%s',(mobile,))
            existing = cur.fetchone()
            if existing and existing[1] != hid:
                return 'Registration unavailable for this number at this hospital. Use the existing patient access-request process or contact the administrator.',409
            existing_patient_id = existing[0] if existing else None
            cur.execute("SELECT count(*) FROM patient_registration_otp WHERE phone_tag=%s AND created_at>NOW()-INTERVAL '15 minutes'",(phone_tag,))
            if cur.fetchone()[0]>=3: return 'Too many OTP requests. Try again later.',429
            cur.execute("SELECT 1 FROM patient_registration_otp WHERE phone_tag=%s AND created_at>NOW()-INTERVAL '60 seconds'",(phone_tag,))
            if cur.fetchone(): return 'Wait at least 60 seconds before requesting a new OTP.',429
            cur.execute("SELECT count(*) FROM patient_registration_otp WHERE hospital_id=%s AND created_at>NOW()-INTERVAL '1 hour'",(hid,))
            if cur.fetchone()[0]>=(5 if is_voice_demo else 20): return 'Hospital OTP limit reached. Try again later.',429
            cur.execute("SELECT count(*) FROM patient_registration_otp WHERE created_at>NOW()-INTERVAL '1 day'")
            if cur.fetchone()[0]>=(10 if messaging_mode()=='voice_demo' else 100): return 'Research OTP daily limit reached.',429
            cur.execute("""UPDATE patient_registration_otp SET mobile_number=NULL,patient_name=NULL,age=NULL,
                gender=NULL,provider_session=NULL,existing_patient_id=NULL,state='superseded' WHERE phone_tag=%s AND state IN ('sending','sent')""",(phone_tag,))
            cur.execute("""INSERT INTO patient_registration_otp(challenge_id,hospital_id,phone_tag,mobile_number,
                patient_name,age,gender,existing_patient_id,expires_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW()+%s*INTERVAL '1 second')""",
                (cid,hid,phone_tag,mobile,
                 None if existing_patient_id else name,None if existing_patient_id else age,
                 None if existing_patient_id else gender,existing_patient_id,config[2]))
        provider_session = twofactor_send_otp(mobile,config)
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            if not provider_session:
                cur.execute("""UPDATE patient_registration_otp SET state='failed',mobile_number=NULL,patient_name=NULL,
                    age=NULL,gender=NULL,existing_patient_id=NULL WHERE challenge_id=%s AND state='sending'""",(cid,))
                return 'OTP request could not be confirmed by the verification provider. No patient was registered. Try later.',502
            cur.execute("""UPDATE patient_registration_otp SET provider_session=%s,state='sent'
                WHERE challenge_id=%s AND state='sending' AND expires_at>NOW()""",(provider_session,cid))
            if not cur.rowcount: return 'OTP request expired or was replaced. Start again.',409
        session['registration_challenge'] = cid
        session['registration_otp_transport'] = config[3]
        # Tie optional SMS consent to this specific successfully issued challenge.
        session['patient_id_sms_consent_challenge'] = cid if id_sms_consent and not existing_patient_id else ''
        session['patient_id_whatsapp_consent_challenge'] = cid if id_whatsapp_consent and not existing_patient_id else ''
        return redirect(url_for('verify_registration_otp'))
    session['patient_csrf'] = secrets.token_hex(32)
    return render_template_string("""
    <h1>Patient Registration</h1><p>Research prototype — fictional patient details only.</p>
    {% if live %}<p>Mobile verification required. {% if voice_demo %}Authorized Voice OTP research demonstration: enter a consenting participant's own 10-digit Indian mobile number. No Render phone-list change is needed. Use fictional patient details only.{% elif pilot %}Approved research messaging pilot: use a consenting participant’s mobile number. OTP delivery is expected via SMS.{% else %}The test OTP is expected via a voice call. Use only an authorized test number.{% endif %}</p>
    <p>If the number is already registered at your hospital, OTP will verify the existing patient. The Patient ID and previously saved details will stay unchanged.</p>
    {% else %}<p><strong>Demo mode: OTP disabled.</strong> No OTP or SMS will be sent. Mobile number remains unverified. Use fictional numbers only.</p>{% endif %}
    <form method="post"><input type="hidden" name="csrf" value="{{csrf}}">
    <div class="field-grid"><label>Patient name<input name="patient_name" maxlength="200" required></label>
    <label>Mobile number<input name="mobile_number" type="tel" pattern="[0-9]{10}" maxlength="10" required></label>
    <div class="field-pair"><label>Age<input name="age" type="number" min="0" max="120" required></label>
    <label>Gender<select name="gender"><option>Male</option><option>Female</option><option>Other</option></select></label></div></div>
    {% if live %}<p><label><input name="otp_consent" type="checkbox" value="yes" required> Recipient has agreed to receive an OTP via {{channel}}.</label></p>{% endif %}
    {% if send_id_sms %}<p><label><input name="patient_id_sms_consent" type="checkbox" value="yes"> Recipient also agrees to receive a Patient ID SMS.</label></p>{% endif %}
    {% if send_id_whatsapp %}<p><label><input name="patient_id_whatsapp_consent" type="checkbox" value="yes"> Recipient opts in to receive the Patient ID automatically via WhatsApp.</label></p>{% endif %}
    <button>{{('Send SMS OTP' if pilot else 'Send Voice OTP') if live else 'Register Demo Patient'}}</button></form>
    <p><a href="/hospital-dashboard">Dashboard</a></p>
    """,csrf=session['patient_csrf'],live=live,send_id_sms=send_id_sms,send_id_whatsapp=send_id_whatsapp,pilot=is_pilot,voice_demo=is_voice_demo,channel=otp_channel(hid))


@app.route('/verify-registration-otp',methods=['GET','POST'])
def verify_registration_otp():
    if 'hospital_id' not in session: return redirect(url_for('hospital_login'))
    if not otp_enabled(): return 'OTP verification is disabled. Start a new registration.',503
    try:
        config = otp_config(session['hospital_id'])
    except ValueError:
        return 'OTP configuration incomplete. Contact administrator.',503
    cid = session.get('registration_challenge')
    if not cid: return redirect(url_for('register_patient'))
    # A deployment or scope change must not switch the verification API for an in-flight OTP.
    if session.get('registration_otp_transport','SMS') != config[3]:
        return 'OTP configuration changed. Start a new registration.',409
    hid = session['hospital_id']
    token = portal_csrf()
    if request.method == 'GET':
        with closing(report_db()) as conn, conn.cursor() as cur:
            cur.execute("""SELECT mobile_number,attempts FROM patient_registration_otp WHERE challenge_id=%s
                AND hospital_id=%s AND state='sent' AND expires_at>NOW() AND attempts<3""",(cid,hid))
            row = cur.fetchone()
        if not row: return 'OTP unavailable or expired. Start a new registration.',410
        return render_template_string("""<h1>Verify Mobile Number</h1><p>Enter the OTP received on the registered phone (mobile ending {{last4}}). Expected delivery: {{channel}}.</p>
            <p>Complete verification before the code expires. Remaining attempts: {{remaining}}.</p>
            <form method="post"><input type="hidden" name="csrf" value="{{token}}"><label>One-time password<input class="otp-input" name="otp" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{4,6}" maxlength="6" required></label><button>Verify OTP &amp; Continue</button></form>
            <p><a href="/register-patient">Start again / request another OTP</a></p>""",last4=row[0][-4:],remaining=3-row[1],token=token,channel=otp_channel(hid))
    code = request.form.get('otp','').strip()
    if not re.fullmatch(r'[0-9]{4,6}',code): return 'Enter the numeric OTP received on the authorized phone.',400
    # SMS is optional and never triggered by a voice-only registration.
    sms_requested = config[3]!='VOICE' and sms_enabled() and session.get('patient_id_sms_consent_challenge') == cid
    whatsapp_requested = config[3]!='VOICE' and whatsapp_enabled() and session.get('patient_id_whatsapp_consent_challenge') == cid
    db_status = 'Pending' if sms_requested else ('Not sent — SMS disabled' if not sms_enabled() else 'Not requested')
    # Row lock makes OTP consumption and patient creation single-use across workers.
    try:
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("""SELECT mobile_number,patient_name,age,gender,provider_session,attempts,existing_patient_id FROM patient_registration_otp
                WHERE challenge_id=%s AND hospital_id=%s AND state='sent' AND expires_at>NOW() AND attempts<3 FOR UPDATE""",(cid,hid))
            row = cur.fetchone()
            if not row: return 'OTP expired, used, or unavailable. Start a new registration.',410
            mobile,name,age,gender,provider_session,attempts,existing_patient_id = row
            if not otp_recipient_allowed(mobile,config): return 'Mobile number no longer eligible.',403
            cur.execute('UPDATE patient_registration_otp SET attempts=attempts+1 WHERE challenge_id=%s',(cid,))
            matched = twofactor_verify_otp(provider_session,code,config)
            if not matched:
                if attempts+1>=3:
                    cur.execute("""UPDATE patient_registration_otp SET state='failed',mobile_number=NULL,patient_name=NULL,
                        age=NULL,gender=NULL,provider_session=NULL,existing_patient_id=NULL WHERE challenge_id=%s""",(cid,))
                    return 'OTP not verified. Attempt limit reached. Start again.',403
                return render_template_string("""<p>OTP not verified. No patient was registered.</p><a href="{{url_for('verify_registration_otp')}}">Try again</a>"""),400
            cur.execute("""UPDATE patient_registration_otp SET state='used',mobile_number=NULL,patient_name=NULL,
                age=NULL,gender=NULL,provider_session=NULL,existing_patient_id=NULL WHERE challenge_id=%s AND expires_at>clock_timestamp()""",(cid,))
            if not cur.rowcount: return 'OTP expired during verification. Start again.',410
            if existing_patient_id:
                # Verify only the exact patient/mobile/hospital bound at OTP issuance.
                # Never overwrite patient details, move the record or grant account access.
                cur.execute("""UPDATE patients SET mobile_verified_at=NOW()
                    WHERE patient_id=%s AND hospital_id=%s AND mobile_number=%s
                    RETURNING short_id""",(existing_patient_id,hid,mobile))
                updated = cur.fetchone()
                if not updated:
                    return 'Patient record changed. Start a new verification request.',409
                short_id = updated[0]
                ledger_append(cur,'Existing patient mobile verified','hospital',str(hid))
            else:
                pid,short_id = registration_save(cur,hid,name,age,gender,mobile,True,db_status,'Pending' if whatsapp_requested else 'Not requested')
    except psycopg2.errors.UniqueViolation:
        return 'Mobile number already registered. No duplicate patient was created.',409
    session.pop('registration_challenge',None)
    session.pop('registration_otp_transport',None)
    session.pop('patient_id_sms_consent_challenge',None)
    session.pop('patient_id_whatsapp_consent_challenge',None)
    if existing_patient_id:
        return registration_success(short_id,True,'No automatic repeat SMS — use Send Patient ID if needed',existing=True,whatsapp_status='No automatic repeat message')
    # Notification failures must not roll back the committed, OTP-verified registration.
    if sms_requested:
        db_status = send_patient_id_notification(pid,hid,mobile)
        if db_status.startswith('Not sent'):
            try:
                with closing(report_db()) as conn, conn, conn.cursor() as cur:
                    cur.execute("""UPDATE patients SET patient_id_sms_status=%s WHERE patient_id=%s
                        AND hospital_id=%s AND patient_id_sms_status='Pending'
                        AND NOT EXISTS (SELECT 1 FROM patient_id_sms_attempts WHERE patient_id=%s)""",
                        (db_status,pid,hid,pid))
            except psycopg2.Error:
                app.logger.warning('Unable to update registration SMS status')
    whatsapp_status = send_patient_id_whatsapp(pid,hid,mobile) if whatsapp_requested else None
    if whatsapp_status and whatsapp_status.startswith('Not sent'):
        try:
            with closing(report_db()) as conn, conn, conn.cursor() as cur:
                cur.execute("""UPDATE patients SET patient_id_whatsapp_status=%s WHERE patient_id=%s
                    AND hospital_id=%s AND patient_id_whatsapp_status='Pending'
                    AND NOT EXISTS (SELECT 1 FROM patient_id_whatsapp_attempts WHERE patient_id=%s)""",
                    (whatsapp_status,pid,hid,pid))
        except psycopg2.Error:
            app.logger.warning('Unable to update registration WhatsApp status')
    return registration_success(short_id,True,db_status,whatsapp_status=whatsapp_status)

@app.route("/view-patients", methods=["GET","POST"])
def view_patients():

    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    # POST avoids putting patient names or phone numbers into URLs and access logs.
    token = portal_csrf()
    query = request.form.get("q", "").strip() if request.method == "POST" else ""
    if len(query)>200:
        return "Enter a search term of 200 characters or fewer.",400
    # Support an exact Indian mobile number, with optional +91 and grouping spaces.
    number = re.fullmatch(r'(?:\+91|91)?([6-9][0-9]{9})',re.sub(r"[\s()-]","",query))
    mobile = number.group(1) if number else None
    conn = psycopg2.connect(
        os.environ["DATABASE_URL"],
        connect_timeout=10
    )

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT short_id, patient_name,
                       age, gender, mobile_verified_at IS NOT NULL, patient_id_sms_status, patient_id_whatsapp_status
                FROM patients
                WHERE hospital_id = %s
                  AND (%s = '' OR strpos(lower(short_id), lower(%s)) > 0
                    OR strpos(lower(patient_name), lower(%s)) > 0
                    OR (%s::text IS NOT NULL AND mobile_number = %s))
                ORDER BY patient_name, short_id
            """, (session["hospital_id"],query,query,query,mobile,mobile))

            patients = cur.fetchall()

    finally:
        conn.close()

    return render_template_string("""
        <h1>Registered Patient Records</h1>
        <p>Research Prototype - Demo Data Only</p>
        <form method="post" action="{{url_for('view_patients')}}" role="search" style="margin:16px 0 20px">
            <input type="hidden" name="csrf" value="{{message_csrf}}">
            <label for="patient-search">Search patients
                <input id="patient-search" type="search" name="q" value="{{query}}" maxlength="200"
                       autocomplete="off" placeholder="Patient ID, patient name or mobile number">
            </label>
            <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
                <button type="submit">Search</button>
                {% if query %}<a href="{{url_for('view_patients')}}">Clear search</a>{% endif %}
            </div>
        </form>
        <p aria-live="polite">{{patients|length}} patient{{'' if patients|length==1 else 's'}} {{'found' if query else 'registered'}}</p>

        <table border="1" cellpadding="10">

        <tr>
            <th>Patient ID</th>
            <th>Patient Name</th>
            <th>Age</th>
            <th>Gender</th>
            <th>Mobile Verification</th>
            <th>Patient ID SMS</th>
            <th>WhatsApp API</th>
            <th>Send Patient ID</th>
        </tr>

        {% for patient in patients %}
        <tr>
            <td>{{ patient[0] }}</td>
            <td>{{ patient[1] }}</td>
            <td>{{ patient[2] }}</td>
            <td>{{ patient[3] }}</td>
            <td>{{ "Verified" if patient[4] else "Not verified" }}</td>
            <td>{{ patient[5] }}</td>
            <td>{{ patient[6] }}</td>
            <td>{% if patient[4] %}<form method="post" action="{{url_for('patient_id_message_review')}}" style="margin:0">
                <input type="hidden" name="csrf" value="{{message_csrf}}">
                <input type="hidden" name="short_id" value="{{patient[0]}}">
                <button name="action" value="review">Send Patient ID</button>
            </form>{% else %}Verify mobile first{% endif %}</td>
        </tr>
        {% else %}
        <tr>
            <td colspan="8">{{'No matching patients found. Try another Patient ID, name or full mobile number.' if query else 'No patients found'}}</td>
        </tr>
        {% endfor %}

        </table>

        <br>
        <a href="/register-patient">
            Register New Patient
        </a>

        <br><br>
        <a href="/hospital-dashboard">
            Hospital Dashboard
        </a>
    """, patients=patients, message_csrf=token, query=query)

# Medical report encryption (fictional research data only)
import hashlib
import hmac
from io import BytesIO
from contextlib import closing
from flask import send_file, abort
from werkzeug.utils import secure_filename
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

app.config.update(MAX_CONTENT_LENGTH=6*1024*1024,
                  SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Lax')

def report_db():
    return psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=10)

def report_cipher():
    key = bytes.fromhex(os.environ['MEDICAL_ENCRYPTION_KEY'])
    if len(key) != 32:
        raise ValueError('Expected a 32-byte encryption key')
    return AESGCM(key)

def create_report_table():
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        cur.execute('''CREATE TABLE IF NOT EXISTS medical_reports (
            report_id VARCHAR(50) PRIMARY KEY,
            patient_id VARCHAR(50) NOT NULL REFERENCES patients(patient_id),
            hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
            filename TEXT NOT NULL, nonce BYTEA NOT NULL,
            ciphertext BYTEA NOT NULL, sha256 CHAR(64) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

create_report_table()

def report_aad(rid, pid, hid, filename):
    import json
    return json.dumps([rid, pid, hid, filename], separators=(',', ':')).encode()

@app.route('/upload-report', methods=['GET', 'POST'])
def upload_report():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    hid = session['hospital_id']
    if request.method == 'POST':
        token = session.pop('report_csrf', '')
        if not token or not hmac.compare_digest(token, request.form.get('csrf', '')):
            abort(400)
        pid = request.form.get('patient_id', '').strip()
        f = request.files.get('report')
        if not f or not f.filename:
            return 'Select a report', 400
        filename = secure_filename(f.filename)
        data = f.read(5*1024*1024+1)
        if not data or len(data)>5*1024*1024:
            return 'File must be between 1 byte and 5 MB', 400
        ext = filename.rsplit('.',1)[-1].lower()
        if not ((ext=='pdf' and data.startswith(b'%PDF-')) or
                (ext=='png' and data.startswith(b'\x89PNG\r\n\x1a\n')) or
                (ext in ('jpg','jpeg') and data.startswith(b'\xff\xd8\xff'))):
            return 'Use a PDF, PNG or JPEG demo file', 400
        rid = 'REP-'+uuid.uuid4().hex.upper()
        digest = hashlib.sha256(data).hexdigest()
        nonce = os.urandom(12)
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute('SELECT 1 FROM patients WHERE patient_id=%s AND hospital_id=%s',(pid,hid))
            if not cur.fetchone():
                abort(403)
            encrypted = report_cipher().encrypt(nonce,data,report_aad(rid,pid,hid,filename))
            cur.execute('''INSERT INTO medical_reports
                (report_id,patient_id,hospital_id,filename,nonce,ciphertext,sha256)
                VALUES (%s,%s,%s,%s,%s,%s,%s)''',(rid,pid,hid,filename,nonce,encrypted,digest))
            ledger_append(cur, "Report Encrypted", "hospital", str(hid))
        return render_template_string('''<h2>Report Encrypted and Stored Successfully</h2>
            <p>Report ID: {{rid}}</p><p>SHA-256: {{digest}}</p>
            <a href="/view-reports">View Medical Reports</a>''',rid=rid,digest=digest)
    session['report_csrf'] = secrets.token_hex(32)
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute('SELECT patient_id,patient_name FROM patients WHERE hospital_id=%s ORDER BY patient_name',(hid,))
        patients=cur.fetchall()
    return render_template_string('''<h1>Medical Report Upload</h1><p>Fictional data only. PDF, PNG or JPEG, maximum 5 MB.</p>
        <form method="post" enctype="multipart/form-data">
        <input type="hidden" name="csrf" value="{{csrf}}">
        <label>Patient <select name="patient_id" required>{% for p in patients %}<option value="{{p[0]}}">{{p[1]}} ({{p[0]}})</option>{% endfor %}</select></label><br><br>
        <label>Medical report file<input type="file" name="report" accept=".pdf,.png,.jpg,.jpeg" required></label>
        <button>Encrypt and Upload</button></form><a href="/hospital-dashboard">Dashboard</a>''',csrf=session['report_csrf'],patients=patients)

@app.route('/view-reports')
def view_reports():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute('''SELECT r.report_id,r.patient_id,r.filename,r.sha256 FROM medical_reports r
            JOIN patients p ON p.patient_id=r.patient_id AND p.hospital_id=r.hospital_id
            WHERE r.hospital_id=%s ORDER BY r.created_at DESC''',(session['hospital_id'],))
        reports=cur.fetchall()
    return render_template_string('''<h1>Encrypted Medical Reports</h1><p>Fictional data only</p>
        <table border="1"><tr><th>Report ID</th><th>Patient ID</th><th>File</th><th>SHA-256</th><th>Actions</th></tr>
        {% for r in reports %}<tr>{% for v in r %}<td>{{v}}</td>{% endfor %}<td><a href="{{url_for('verify_report',rid=r[0])}}">Verify</a> | <a href="{{url_for('download_report',rid=r[0])}}">Download</a></td></tr>{% else %}<tr><td colspan="5">No reports found</td></tr>{% endfor %}</table>
        <p><a href="/upload-report">Upload Report</a> | <a href="/hospital-dashboard">Dashboard</a></p>''',reports=reports)

def read_verified_report(rid):
    hid=session['hospital_id']
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute('''SELECT r.patient_id,r.filename,r.nonce,r.ciphertext,r.sha256,r.hospital_id FROM medical_reports r
            JOIN patients p ON p.patient_id=r.patient_id AND p.hospital_id=r.hospital_id
            WHERE r.report_id=%s AND (r.hospital_id=%s OR EXISTS (SELECT 1 FROM sharing_requests a WHERE a.patient_id=r.patient_id AND a.requester=%s AND a.status='Approved' AND a.patient_approved=TRUE))''',(rid,hid,hid))
        row=cur.fetchone()
    if not row:
        abort(404)
    pid,filename,nonce,ciphertext,digest,owner=row
    try:
        data=report_cipher().decrypt(bytes(nonce),bytes(ciphertext),report_aad(rid,pid,owner,filename))
    except InvalidTag:
        abort(409, 'Integrity verification failed or encryption key changed')
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(),digest):
        abort(409,'SHA-256 mismatch')
    return filename,data

@app.route('/verify-report/<rid>')
def verify_report(rid):
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    read_verified_report(rid)
    return '<h2>Report Integrity Verified: SHA-256 MATCH</h2><p>AES-GCM authentication successful.</p><a href="/view-reports">Back</a>'

@app.route('/download-report/<rid>')
def download_report(rid):
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    filename,data=read_verified_report(rid)
    ledger_access("hospital", str(session["hospital_id"]))
    response=send_file(BytesIO(data),mimetype='application/octet-stream',as_attachment=True,download_name=filename,max_age=0)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response

# Inter-hospital sharing: owner hospital records demo consent, not patient authentication.
with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("""CREATE TABLE IF NOT EXISTS sharing_requests (
        id SERIAL PRIMARY KEY, patient_id VARCHAR(50) REFERENCES patients(patient_id),
        requester INTEGER REFERENCES hospitals(hospital_id),
        status TEXT NOT NULL CHECK(status IN ('Pending','Approved','Rejected','Revoked')),
        UNIQUE(patient_id,requester))""")
    cur.execute("""CREATE TABLE IF NOT EXISTS sharing_audit (
        id SERIAL PRIMARY KEY, request_id INTEGER REFERENCES sharing_requests(id),
        actor INTEGER REFERENCES hospitals(hospital_id), action TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

@app.route('/sharing', methods=['GET','POST'])
def sharing():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    hid=session['hospital_id']
    token=session.setdefault('sharing_csrf',secrets.token_hex(32))
    found=None
    searched=False
    query=''
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        if request.method=='POST':
            if not hmac.compare_digest(token,request.form.get('csrf','')):
                abort(400)
            action=request.form.get('action')
            pid=request.form.get('patient_id','').strip().upper()
            if action in ('search','request'):
                if not pid or len(pid)>50:
                    return 'Enter a valid exact Patient ID.',400
                searched=True
                query=pid
                cur.execute('SELECT patient_id,COALESCE(short_id,patient_id) FROM patients WHERE (patient_id=%s OR short_id=%s) AND hospital_id<>%s',(pid,pid,hid))
                found=cur.fetchone()
                if action=='request' and found:
                    pid=found[0]
                    cur.execute("""INSERT INTO sharing_requests(patient_id,requester,status) VALUES(%s,%s,'Pending')
                    ON CONFLICT(patient_id,requester) DO UPDATE SET status='Pending', patient_approved=FALSE
                    WHERE sharing_requests.status IN ('Rejected','Revoked') RETURNING id""",(pid,hid))
                    row=cur.fetchone()
                    if row:
                        cur.execute('INSERT INTO sharing_audit(request_id,actor,action) VALUES(%s,%s,%s)',(row[0],hid,'Requested'))
                        ledger_append(cur, 'Access Requested', 'hospital', str(hid))
                    return redirect(url_for('sharing'))
            else: abort(400)
        cur.execute('''SELECT a.id,COALESCE(p.short_id,p.patient_id),a.status FROM sharing_requests a
            JOIN patients p ON p.patient_id=a.patient_id WHERE a.requester=%s ORDER BY a.id DESC''',(hid,))
        outgoing=cur.fetchall()
        cur.execute("""SELECT a.id,COALESCE(p.short_id,p.patient_id),h.hospital_name,a.status FROM sharing_requests a JOIN patients p ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=a.requester WHERE p.hospital_id=%s ORDER BY a.id DESC""",(hid,))
        incoming=cur.fetchall()
        cur.execute("""SELECT COALESCE(p.short_id,p.patient_id),l.action,l.created_at FROM sharing_audit l JOIN sharing_requests a ON a.id=l.request_id JOIN patients p ON p.patient_id=a.patient_id WHERE p.hospital_id=%s OR a.requester=%s ORDER BY l.id DESC""",(hid,hid))
        audit=cur.fetchall()
    return render_template_string("""<h1>Inter-Hospital Sharing</h1>
    <p class="ws-intro">Search using the exact patient ID from another participating hospital. Only the patient can approve or revoke access.</p>
    <section class="ws-card" aria-labelledby="lookup-title">
        <h2 id="lookup-title">Find a patient</h2>
        <form class="ws-search" method="post">
            <input type="hidden" name="csrf" value="{{token}}">
            <label>Exact Patient ID<input name="patient_id" required maxlength="50" autocomplete="off" placeholder="e.g. PAT100008" value="{{query}}"></label>
            <button name="action" value="search">Search patient</button>
        </form>
        {% if found %}
        <div class="ws-found" role="status"><div><strong>Patient ID: {{found[1]}}</strong><p>Matching patient found. Medical details remain private until access is approved.</p></div>
            <form method="post"><input type="hidden" name="csrf" value="{{token}}"><input type="hidden" name="patient_id" value="{{found[1]}}">
                <button name="action" value="request">Request Access</button></form></div>
        {% elif searched %}
        <p class="ws-empty" role="status">No matching patient in another hospital. Check the exact Patient ID.</p>
        {% endif %}
    </section>
    <div class="ws-request-grid">
        <section class="ws-card" aria-labelledby="out-title"><div class="ws-section-head"><h2 id="out-title">Outgoing requests</h2><span>{{outgoing|length}}</span></div>
            <div class="ws-table-wrap"><table><thead><tr><th>Patient ID</th><th>Status</th></tr></thead><tbody>
            {% for r in outgoing %}<tr><td>{{r[1]}}</td><td><span class="ws-status {{r[2]|lower}}">{{r[2]}}</span></td></tr>
            {% else %}<tr><td colspan="2" class="ws-empty">No outgoing requests.</td></tr>{% endfor %}
            </tbody></table></div></section>
        <section class="ws-card" aria-labelledby="in-title"><div class="ws-section-head"><h2 id="in-title">Incoming requests</h2><span>{{incoming|length}}</span></div>
            <div class="ws-table-wrap"><table><thead><tr><th>Patient ID</th><th>Requesting hospital</th><th>Status</th></tr></thead><tbody>
            {% for r in incoming %}<tr><td>{{r[1]}}</td><td>{{r[2]}}</td><td><span class="ws-status {{r[3]|lower}}">{{r[3]}}</span></td></tr>
            {% else %}<tr><td colspan="3" class="ws-empty">No incoming requests.</td></tr>{% endfor %}
            </tbody></table></div></section>
    </div>
    <section class="ws-card" aria-labelledby="history-title"><div class="ws-section-head"><h2 id="history-title">Permission audit history</h2><span>{{audit|length}}</span></div>
        <div class="ws-table-wrap"><table><thead><tr><th>Patient ID</th><th>Action</th><th>Date &amp; time</th></tr></thead><tbody>
        {% for r in audit %}<tr><td>{{r[0]}}</td><td><span class="ws-status {{r[1]|lower}}">{{r[1]}}</span></td><td>{{r[2].strftime('%d %b %Y, %H:%M:%S') if r[2] else '—'}}</td></tr>
        {% else %}<tr><td colspan="3" class="ws-empty">No permission history yet.</td></tr>{% endfor %}
        </tbody></table></div></section>
    <div class="ws-page-actions"><a class="ws-primary-link" href="/shared-reports">Shared Reports →</a><a href="/hospital-dashboard">Dashboard</a></div>
    """,token=token,found=found,outgoing=outgoing,incoming=incoming,audit=audit,searched=searched,query=query)


@app.route('/shared-reports')
def shared_reports():
    if 'hospital_id' not in session: return redirect(url_for('hospital_login'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.report_id,COALESCE(p.short_id,p.patient_id),r.filename FROM medical_reports r JOIN patients p ON p.patient_id=r.patient_id AND p.hospital_id=r.hospital_id JOIN sharing_requests a ON a.patient_id=r.patient_id WHERE a.requester=%s AND a.status='Approved' AND a.patient_approved=TRUE""",(session['hospital_id'],))
        rows=cur.fetchall()
    return render_template_string("""<h1>Approved Shared Reports</h1>
    <p class="ws-intro">Reports available with patient-approved access.</p>
    <section class="ws-card"><div class="ws-section-head"><h2>Shared medical files</h2><span>{{rows|length}}</span></div>
        <div class="ws-table-wrap"><table><thead><tr><th>Patient ID</th><th>File</th><th>Actions</th></tr></thead><tbody>
        {% for r in rows %}<tr><td>{{r[1]}}</td><td>{{r[2]}}</td><td><div class="ws-row-actions"><a href="{{url_for('verify_report',rid=r[0])}}">Verify</a><a href="{{url_for('download_report',rid=r[0])}}">Download</a></div></td></tr>
        {% else %}<tr><td colspan="3" class="ws-empty">No approved shared reports.</td></tr>{% endfor %}
        </tbody></table></div></section>
    <div class="ws-page-actions"><a class="ws-primary-link" href="/sharing">Access Requests</a><a href="/hospital-dashboard">Dashboard</a></div>""",rows=rows)


# Additive migration: old simulated approvals do not authorize sharing.
with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("ALTER TABLE sharing_requests ADD COLUMN IF NOT EXISTS patient_approved BOOLEAN NOT NULL DEFAULT FALSE")
    cur.execute("UPDATE sharing_requests SET status='Pending' WHERE status='Approved' AND NOT patient_approved")
    cur.execute("ALTER TABLE sharing_audit ADD COLUMN IF NOT EXISTS patient_actor VARCHAR(50) REFERENCES patients(patient_id)")
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_accounts (
        patient_id VARCHAR(50) PRIMARY KEY REFERENCES patients(patient_id),
        password_hash TEXT, enrollment_hash TEXT)""")

@app.after_request
def private_response(response):
    response.headers['Cache-Control']='no-store'
    return response

def portal_csrf():
    token=session.setdefault('portal_csrf',secrets.token_hex(32))
    if request.method=='POST' and not hmac.compare_digest(token,request.form.get('csrf','')):
        abort(400)
    return token

# Patient self-signup for the OTP-off, fictional-data demonstration only.
# Public signup creates a pending request; it never claims an existing patient ID.
with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_signup_requests (
        request_id TEXT PRIMARY KEY, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
        patient_name TEXT, mobile_number TEXT, age INTEGER, gender TEXT, password_hash TEXT,
        state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','approved','rejected','expired')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW()+INTERVAL '24 hours'))""")
    cur.execute("ALTER TABLE patient_signup_requests ADD COLUMN IF NOT EXISTS voice_reset_requested BOOLEAN NOT NULL DEFAULT FALSE")
    cur.execute("""CREATE UNIQUE INDEX IF NOT EXISTS patient_signup_pending_phone_idx
        ON patient_signup_requests(mobile_number) WHERE state='pending'""")
    cur.execute("""CREATE INDEX IF NOT EXISTS patient_signup_hospital_idx
        ON patient_signup_requests(hospital_id,created_at)""")

def patient_signup_enabled():
    return messaging_mode()=='test' and not otp_enabled()

def patient_signup_expire(cur):
    cur.execute("""UPDATE patient_signup_requests SET state='expired',patient_name=NULL,mobile_number=NULL,
        age=NULL,gender=NULL,password_hash=NULL,voice_reset_requested=FALSE WHERE state='pending' AND expires_at<=NOW()""")

@app.route('/patient-signup',methods=['GET','POST'])
def patient_signup():
    if 'patient_id' in session:
        return redirect(url_for('patient_dashboard'))
    if 'hospital_id' in session or session.get('admin'):
        return render_template_string("""<h1>Patient Sign Up</h1><p>Open a separate browser profile or private window to register as a patient.</p>
            <p><a href="/patient-login">Patient Sign In</a></p>"""),409
    token=portal_csrf()
    if not patient_signup_enabled():
        return render_template_string("""<h1>Patient Sign Up</h1><p>Self-signup is available only for the OTP-off fictional-data demonstration.
            Contact the registering hospital.</p><p><a href="/patient-login">Sign In</a></p>"""),503

    def notice(message,status=200):
        return render_template_string("""<h1>Patient Sign Up</h1><p>{{message}}</p>
          <nav class="patient-auth-tabs" aria-label="Patient account">
          <a href="/patient-login">Sign In</a><a href="/patient-signup">Sign Up</a>
          <a href="/patient-forgot-password">Forgot Password</a></nav>""",message=message),status

    if request.method=='POST':
        name=request.form.get('patient_name','').strip()
        mobile=request.form.get('mobile_number','').strip()
        hospital=request.form.get('hospital_id','').strip()
        gender=request.form.get('gender','')
        password=request.form.get('password','')
        confirm=request.form.get('confirm_password','')
        try: age=int(request.form.get('age',''))
        except ValueError: age=-1
        # Demo signup accepts ordinary Indian mobile numbers without OTP or a
        # manual messaging allowlist. Leading-zero fictional demo IDs stay valid.
        # The registering hospital still confirms the participant and phone
        # ownership in person; it does not grant OTP verification status.
        voice_opt_in = request.form.get('voice_reset_consent')=='yes'
        eligible_voice = voice_opt_in and password_reset_signup_allowed(mobile,hospital)
        valid_mobile = bool(re.fullmatch(r'[06-9][0-9]{9}',mobile))
        if (not 1<=len(name)<=200 or not valid_mobile or (voice_opt_in and not eligible_voice)
            or not re.fullmatch(r'[1-9][0-9]{0,8}',hospital) or not 0<=age<=120
            or gender not in ('Male','Female','Other') or not 12<=len(password)<=128
            or password!=confirm or request.form.get('demo_consent')!='yes'):
            return notice('Enter fictional patient details, a valid 10-digit Indian mobile number (without +91 or an extra 0) or a fictional demo number, a valid hospital ID, matching passwords of 12–128 characters, and consent. Optional Voice OTP recovery, if selected, requires a separately authorized phone.',400)
        hid=int(hospital)
        try:
            with closing(report_db()) as conn,conn,conn.cursor() as cur:
                # Serialize public queue caps and duplicate checks across web workers.
                cur.execute('SELECT pg_advisory_xact_lock(752619147)')
                patient_signup_expire(cur)
                cur.execute("SELECT 1 FROM hospitals WHERE hospital_id=%s AND admin_status='Active'",(hid,))
                if not cur.fetchone():
                    return notice('Signup unavailable. Confirm the active research hospital ID with staff.',400)
                cur.execute("SELECT count(*) FROM patient_signup_requests WHERE created_at>NOW()-INTERVAL '1 day'")
                if cur.fetchone()[0]>=30:
                    return notice('Daily research signup limit reached. Contact the hospital.',429)
                cur.execute("SELECT count(*) FROM patient_signup_requests WHERE hospital_id=%s AND created_at>NOW()-INTERVAL '1 day'",(hid,))
                if cur.fetchone()[0]>=10:
                    return notice('Research hospital signup limit reached. Contact staff.',429)
                cur.execute('SELECT 1 FROM patients WHERE mobile_number=%s',(mobile,))
                existing=cur.fetchone()
                cur.execute("SELECT 1 FROM patient_signup_requests WHERE mobile_number=%s AND state='pending'",(mobile,))
                pending=cur.fetchone()
                if existing or pending:
                    return notice('If you have an existing account, use Sign In or contact your original hospital. For a pending signup, contact your selected hospital before trying again.',409)
                cur.execute("""INSERT INTO patient_signup_requests(request_id,hospital_id,patient_name,mobile_number,
                    age,gender,password_hash,voice_reset_requested) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (secrets.token_urlsafe(24),hid,name,mobile,age,gender,generate_password_hash(password),bool(eligible_voice)))
        except psycopg2.errors.UniqueViolation:
            return notice('This signup could not be submitted. Contact the registering hospital.',409)
        return notice('Signup submitted. Visit your selected hospital for in-person demo identity confirmation and approval. Then sign in using your registered mobile number and chosen password. Your Patient ID will appear on your dashboard.')

    return render_template_string("""<h1>Patient Sign Up</h1>
        <nav class="patient-auth-tabs" aria-label="Patient account">
        <a href="/patient-login">Sign In</a><a href="/patient-signup" aria-current="page">Sign Up</a>
        <a href="/patient-forgot-password">Forgot Password</a></nav>
        <p>Create a new fictional research account. Hospital approval is required before signing in.</p>
        <p>Already registered at a hospital? Ask that hospital to set up your existing Patient ID instead of creating a duplicate.</p>
        <form method="post"><input type="hidden" name="csrf" value="{{token}}">
        <label>Patient name (fictional)<input name="patient_name" maxlength="200" required></label>
        <label>Mobile number<input name="mobile_number" type="tel" inputmode="numeric" autocomplete="tel-national" pattern="[06-9][0-9]{9}" maxlength="10" placeholder="Enter 10 digits" required><small>Enter your own 10-digit Indian mobile number (no +91 or extra 0) or a fictional 10-digit demo number beginning with 0. No OTP is required during signup.</small></label>
        {% if voice_on %}<label><input type="checkbox" name="voice_reset_consent" value="yes"> I want optional Voice OTP password recovery on my own authorized demo phone. I will confirm ownership in person at the selected hospital.</label>{% endif %}
        <div class="field-pair"><label>Age<input name="age" type="number" min="0" max="120" required></label>
        <label>Gender<select name="gender"><option>Male</option><option>Female</option><option>Other</option></select></label></div>
        <label>Research Hospital ID<input name="hospital_id" inputmode="numeric" pattern="[1-9][0-9]{0,8}" required><small>Obtain the hospital ID from the participating hospital dashboard.</small></label>
        <label>Password<input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <label>Confirm password<input name="confirm_password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <label><input name="demo_consent" type="checkbox" value="yes" required> I am using fictional patient details, own any real phone entered, and consent to the selected hospital confirming this signup.</label>
        <button>Sign Up</button></form>""",token=token,voice_on=password_reset_config() is not None)


@app.route('/hospital-patient-signups',methods=['GET','POST'])
def hospital_patient_signups():
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    token=portal_csrf()
    hid=session['hospital_id']
    def notice(message,status=400):
        return render_template_string("""<h1>Patient Signup Requests</h1><p>{{message}}</p>
            <p><a href="/hospital-patient-signups">Back to requests</a> | <a href="/hospital-dashboard">Dashboard</a></p>""",message=message),status
    if request.method=='POST':
        if not patient_signup_enabled():
            return notice('Self-signup approvals are available only in OTP-off research demo mode.',503)
        rid=request.form.get('request_id','')
        action=request.form.get('action','')
        supplied=request.form.get('hospital_password','')
        if not re.fullmatch(r'[A-Za-z0-9_-]{32}',rid) or action not in ('approve','reject') or not 1<=len(supplied)<=256:
            return notice('Invalid request.')
        if action=='approve' and request.form.get('identity_checked')!='yes':
            return notice('Confirm the consenting fictional demo participant in person before approving.')
        try:
            with closing(report_db()) as conn,conn,conn.cursor() as cur:
                cur.execute("SELECT password_hash FROM hospitals WHERE hospital_id=%s AND admin_status='Active' FOR SHARE",(hid,))
                h=cur.fetchone()
                if not h or not check_password_hash(h[0],supplied):
                    return notice('Hospital password incorrect or account inactive.',403)
                cur.execute("""SELECT patient_name,mobile_number,age,gender,password_hash,voice_reset_requested
                    FROM patient_signup_requests WHERE request_id=%s AND hospital_id=%s
                    AND state='pending' AND expires_at>NOW() FOR UPDATE""",(rid,hid))
                row=cur.fetchone()
                if not row:
                    return notice('Request unavailable, expired or already processed.',409)
                name,mobile,age,gender,password_hash,voice_requested=row
                if action=='approve':
                    # Always create a new patient; never claim or modify an existing ID.
                    # The patients.mobile_number unique index also protects concurrent registrations.
                    cur.execute('SELECT 1 FROM patients WHERE mobile_number=%s',(mobile,))
                    if cur.fetchone():
                        return notice('This number already has a registered patient. Reject this duplicate request and use the existing account.',409)
                    valid_mobile = bool(re.fullmatch(r'[06-9][0-9]{9}',mobile or ''))
                    voice_allowed = voice_requested and password_reset_signup_allowed(mobile,hid)
                    if not password_hash or not valid_mobile:
                        return notice('Request data is invalid. Reject it and ask the participant to sign up again.',409)
                    if voice_requested and not voice_allowed and password_reset_config() is not None:
                        return notice('Optional recovery phone authorization has changed. Reject this request and ask the participant to sign up again without the optional recovery selection.',409)
                    if voice_allowed and request.form.get('recovery_phone_checked')!='yes':
                        return notice('Confirm in person that this participant submitted the signup themselves and controls the authorized recovery phone before approving.',400)
                    pid,short_id=registration_save(cur,hid,name,age,gender,mobile,False,'Not sent — demo mode')
                    # Attestation for recovery only, not an OTP-verified mobile and never SMS authorization.
                    if voice_allowed:
                        cur.execute('INSERT INTO patient_accounts(patient_id,password_hash,enrollment_hash,voice_reset_phone_tag) VALUES (%s,%s,NULL,%s)',
                                    (pid,password_hash,password_reset_phone_tag(mobile)))
                        ledger_append(cur,'Demo Voice Recovery Phone Confirmed','hospital',str(hid))
                    else:
                        cur.execute('INSERT INTO patient_accounts(patient_id,password_hash,enrollment_hash) VALUES (%s,%s,NULL)',(pid,password_hash))
                cur.execute("""UPDATE patient_signup_requests SET state=%s,patient_name=NULL,mobile_number=NULL,
                    age=NULL,gender=NULL,password_hash=NULL,voice_reset_requested=FALSE WHERE request_id=%s AND hospital_id=%s
                    AND state='pending' AND expires_at>clock_timestamp() RETURNING request_id""",
                    ('approved' if action=='approve' else 'rejected',rid,hid))
                if not cur.fetchone():
                    # Roll back creation if approval expired during this transaction.
                    raise SignupExpired()
                ledger_append(cur,'Patient Self Signup Approved' if action=='approve' else 'Patient Self Signup Rejected','hospital',str(hid))
            if action=='approve':
                return notice('Approved. New Patient ID: '+short_id+'. The participant can sign in using the password they chose.',200)
            return notice('Signup request rejected.',200)
        except SignupExpired:
            return notice('Signup expired before approval. Ask the participant to submit again.',409)
        except psycopg2.errors.UniqueViolation:
            return notice('A patient with this number already exists. No existing account was changed.',409)
    with closing(report_db()) as conn,conn,conn.cursor() as cur:
        patient_signup_expire(cur)
        cur.execute("""SELECT request_id,patient_name,mobile_number,age,gender,created_at,voice_reset_requested
            FROM patient_signup_requests WHERE hospital_id=%s AND state='pending' AND expires_at>NOW()
            ORDER BY created_at""",(hid,))
        rows=cur.fetchall()
    return render_template_string("""<h1>Patient Signup Requests</h1>
        <p>Hospital ID: <strong>{{hid}}</strong>. Share this ID with consenting demo participants.</p>
        <p>Only approve new fictional accounts after in-person confirmation. Existing patients must use their original Patient ID.</p>
        {% if not enabled %}<p>Self-signup approvals are disabled outside OTP-off demonstration mode.</p>{% endif %}
        {% for r in rows %}<section class="ws-card">
        <p><strong>{{r[1]}}</strong> · Demo mobile {{r[2]}} · Age {{r[3]}} · {{r[4]}}</p>
        {% if enabled %}<form method="post"><input type="hidden" name="csrf" value="{{token}}">
        <input type="hidden" name="request_id" value="{{r[0]}}">
        <label><input type="checkbox" name="identity_checked" value="yes"> I confirmed in person that the consenting participant personally submitted this signup and controls the mobile number if it is a real phone.</label>
        {% if r[6] and voice_on %}<label><input type="checkbox" name="recovery_phone_checked" value="yes"> I independently checked that the participant controls this authorized phone, consented to recovery calls, and personally submitted this signup request.</label>{% endif %}
        <label>Confirm hospital password<input type="password" name="hospital_password" maxlength="256" autocomplete="current-password" required></label>
        <button name="action" value="approve">Approve Signup</button>
        <button name="action" value="reject">Reject Signup</button></form>{% endif %}</section>
        {% else %}<p>No pending patient signup requests.</p>{% endfor %}
        <p><a href="/hospital-dashboard">Dashboard</a></p>""",token=token,hid=hid,rows=rows,enabled=patient_signup_enabled(),voice_on=password_reset_config() is not None)

class SignupExpired(Exception):
    pass


@app.route('/patient-enrollment', methods=['GET','POST'])
def patient_enrollment():
    """Hospital-assisted initial password setup for fictional research accounts."""
    if 'hospital_id' not in session:
        return redirect(url_for('hospital_login'))
    token = portal_csrf()
    hid = session['hospital_id']
    grant = session.get('patient_enrollment_grant')
    if (not isinstance(grant,dict) or grant.get('hospital_id') != hid
            or not isinstance(grant.get('patient_id'),str)
            or not isinstance(grant.get('expires_at'),(int,float))
            or grant['expires_at'] <= _reset_time.time()):
        session.pop('patient_enrollment_grant',None)
        grant = None

    def error(message,status=400):
        return render_template_string("""<h1>Set Patient Password</h1>
            <div class="portal-error" role="alert">{{message}}</div>
            <p><a href="/patient-enrollment">Return to patient enrollment</a></p>""",message=message),status

    if request.method=='POST':
        action = request.form.get('action','')
        if action=='cancel':
            session.pop('patient_enrollment_grant',None)
            return redirect(url_for('patient_enrollment'))
        if action=='prepare':
            session.pop('patient_enrollment_grant',None)
            pid = request.form.get('patient_id','').strip()
            hospital_password = request.form.get('hospital_password','')
            if not 1<=len(pid)<=50 or not 1<=len(hospital_password)<=256 or request.form.get('identity_checked')!='yes':
                return error('Select a patient, verify the participant in person, and confirm the hospital password.')
            with closing(report_db()) as conn, conn.cursor() as cur:
                cur.execute("SELECT password_hash FROM hospitals WHERE hospital_id=%s AND admin_status='Active'",(hid,))
                hospital=cur.fetchone()
                if not hospital or not check_password_hash(hospital[0],hospital_password):
                    return error('Hospital password incorrect or account inactive.',403)
                cur.execute("""SELECT p.patient_id FROM patients p LEFT JOIN patient_accounts a
                    ON a.patient_id=p.patient_id WHERE p.patient_id=%s AND p.hospital_id=%s
                    AND a.password_hash IS NULL""",(pid,hid))
                if not cur.fetchone():
                    return error('Patient is unavailable or already has an active account.',409)
            # Patient selection is bound to this authenticated hospital session for five minutes.
            # No password or enrollment secret is stored in the browser session.
            session['patient_enrollment_grant']={'hospital_id':hid,'patient_id':pid,'expires_at':_reset_time.time()+300}
            return redirect(url_for('patient_enrollment'))
        if action!='activate':
            return error('Invalid enrollment request.')
        if grant is None:
            return error('Password setup expired. Start again at the registering hospital.',403)
        password=request.form.get('password','')
        confirm=request.form.get('confirm_password','')
        if not 12<=len(password)<=128 or password!=confirm:
            return error('Choose a password of 12–128 characters and enter it identically twice.')
        pid=grant['patient_id']
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM hospitals WHERE hospital_id=%s AND admin_status='Active' FOR SHARE",(hid,))
            if not cur.fetchone():
                session.pop('patient_enrollment_grant',None)
                return error('Hospital account is inactive.',403)
            # Atomic initial setup, including old pending enrollments. Never overwrite an active password.
            cur.execute("""INSERT INTO patient_accounts(patient_id,password_hash,enrollment_hash)
                SELECT patient_id,%s,NULL FROM patients WHERE patient_id=%s AND hospital_id=%s
                ON CONFLICT(patient_id) DO UPDATE SET password_hash=EXCLUDED.password_hash,
                enrollment_hash=NULL WHERE patient_accounts.password_hash IS NULL RETURNING patient_id""",
                (generate_password_hash(password),pid,hid))
            if not cur.fetchone():
                session.pop('patient_enrollment_grant',None)
                return error('Patient is unavailable or already active. Use password recovery for active accounts.',409)
            cur.execute('SELECT short_id FROM patients WHERE patient_id=%s AND hospital_id=%s',(pid,hid))
            patient=cur.fetchone()
            if not patient:
                raise RuntimeError('Patient enrollment record unavailable')
            short_id=patient[0]
            ledger_append(cur,'Patient Initial Password Set','hospital',str(hid))
        session.pop('patient_enrollment_grant',None)
        return render_template_string("""<h1>Patient Account Activated</h1>
            <p>Patient ID: <strong>{{pid}}</strong></p>
            <p>The patient can now sign in with their own password. No activation code is needed.</p>
            <p>Open Patient Login in a separate browser profile to keep the hospital session separate.</p>
            <p><a href="/patient-login">Patient Login</a> | <a href="/patient-enrollment">Enroll another patient</a> |
            <a href="/hospital-dashboard">Hospital Dashboard</a></p>""",pid=short_id)

    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT p.patient_id,p.patient_name,p.short_id,
            CASE WHEN a.patient_id IS NULL THEN 'Not enrolled'
                 WHEN a.password_hash IS NULL THEN 'Password setup pending'
                 ELSE 'Active' END
            FROM patients p LEFT JOIN patient_accounts a ON a.patient_id=p.patient_id
            WHERE p.hospital_id=%s ORDER BY p.created_at DESC,p.patient_id""",(hid,))
        patients=cur.fetchall()
    rows=[r for r in patients if r[3]!='Active']
    active=[r for r in patients if r[3]=='Active']
    selected=next((r for r in rows if grant and r[0]==grant['patient_id']),None)
    if grant and selected is None:
        session.pop('patient_enrollment_grant',None)
    return render_template_string("""
        <h1>Enroll Patient Login</h1><p>Research prototype — fictional patient details only.</p>
        {% if selected %}
        <h2>Set your password</h2><p>Patient ID: <strong>{{selected[2]}}</strong></p>
        <p>The participant must enter their own password privately. Complete setup within five minutes of hospital confirmation.</p>
        <form method="post" autocomplete="off"><input type="hidden" name="csrf" value="{{token}}">
        <input type="hidden" name="action" value="activate">
        <label>New patient password<input type="password" name="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <label>Confirm password<input type="password" name="confirm_password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <button>Activate Patient Account</button></form>
        <form method="post"><input type="hidden" name="csrf" value="{{token}}"><button name="action" value="cancel">Cancel</button></form>
        {% elif rows %}
        <p>Confirm the participant's identity in person at the registering hospital, then let the participant choose their own password. No activation code is issued.</p>
        <form method="post" autocomplete="off"><input type="hidden" name="csrf" value="{{token}}">
        <input type="hidden" name="action" value="prepare">
        <label>Select patient<select name="patient_id" required><option value="" disabled selected>Select Patient ID</option>
        {% for r in rows %}<option value="{{r[0]}}">{{r[2]}} — {{r[1]}} ({{r[3]}})</option>{% endfor %}</select></label>
        <label><input type="checkbox" name="identity_checked" value="yes" required> I have verified this consenting demonstration participant in person.</label>
        <label>Confirm hospital password<input type="password" name="hospital_password" maxlength="256" autocomplete="current-password" required></label>
        <button>Continue to Set Patient Password</button></form>
        {% else %}<p>No patients are waiting for initial password setup at this hospital.</p>{% endif %}
        {% if active %}<h2>Active patient accounts</h2>
        <table><thead><tr><th>Patient ID</th><th>Patient name</th><th>Status</th></tr></thead>
        <tbody>{% for r in active %}<tr><td>{{r[2]}}</td><td>{{r[1]}}</td><td>Active</td></tr>{% endfor %}</tbody></table>
        <p>Existing active accounts cannot be changed here. Use <a href="/hospital-patient-recovery">Patient Password Recovery</a> if needed.</p>{% endif %}
        <p><a href="/view-patients">View Registered Patients</a> | <a href="/hospital-dashboard">Dashboard</a></p>
        """,token=token,rows=rows,active=active,selected=selected)


@app.route('/patient-activate',methods=['GET','POST'])
def patient_activate():
    # Kept as an informational link for old bookmarks, not a public password-setting endpoint.
    # Previously issued activation codes are no longer accepted.
    if request.method=='POST':
        abort(405)
    return render_template_string("""<h1>Activate Patient Account</h1>
        <p>Visit your original registering hospital. Staff will confirm your identity and start initial password setup; you then choose your password privately. No activation code or OTP is required for this research demonstration.</p>
        <p><a href="/patient-login">Already activated? Patient Login</a></p>""")


# Patient password recovery: separate, short-lived challenge, no production SMS.
import time as _reset_time

with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("ALTER TABLE patient_accounts ADD COLUMN IF NOT EXISTS auth_version BIGINT NOT NULL DEFAULT 0")
    cur.execute("ALTER TABLE patient_accounts ADD COLUMN IF NOT EXISTS voice_reset_phone_tag TEXT")
    cur.execute("""CREATE TABLE IF NOT EXISTS patient_password_reset (
        challenge_id TEXT PRIMARY KEY,
        phone_tag TEXT NOT NULL,
        patient_id VARCHAR(50) REFERENCES patient_accounts(patient_id) ON DELETE CASCADE,
        account_version BIGINT,
        provider_session TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        state TEXT NOT NULL DEFAULT 'sending')""")
    cur.execute("CREATE INDEX IF NOT EXISTS patient_password_reset_phone_idx ON patient_password_reset(phone_tag,created_at)")


def password_reset_phone_tag(mobile):
    return hmac.new(app.secret_key.encode(),('password-reset-phone:'+mobile).encode(),hashlib.sha256).hexdigest()


def password_reset_error(message='The OTP or reset request is invalid or expired. Please try again.', status=400):
    return render_template_string("""<h1>Password Recovery</h1>
        <div class="portal-error" role="alert"><p>{{message}}</p></div>
        <p><a href="/patient-forgot-password">Request a new OTP</a> | <a href="/patient-hospital-recovery">Recover via Hospital</a> | <a href="/patient-login">Patient Login</a></p>
        {% if has_challenge and status==429 %}<p><a href="/patient-verify-reset-otp">Enter previously received OTP</a></p>{% endif %}""",
        message=message,has_challenge=bool(session.get('password_reset_challenge')),status=status),status


def password_reset_hospital_ids():
    ids={x.strip() for x in os.environ.get('VOICE_OTP_DEMO_HOSPITAL_IDS','').split(',') if x.strip()}
    if not ids or any(not re.fullmatch(r'[1-9][0-9]{0,8}',x) for x in ids):
        return []
    return sorted(int(x) for x in ids)


def password_reset_config():
    # Separate feature switch: registration OTP stays off. Public recovery only
    # calls previously verified/confirmed, allowlisted participants of approved hospitals.
    key=os.environ.get('TWOFACTOR_API_KEY','').strip()
    numbers=test_mobile_numbers()
    try: expiry=int(os.environ.get('OTP_EXPIRY_SECONDS','300'))
    except ValueError: return None
    if (otp_enabled() or messaging_mode()!='test' or not flag_enabled('PASSWORD_RESET_VOICE_ENABLED')
        or not flag_enabled('VOICE_OTP_DEMO_APPROVED') or not password_reset_hospital_ids()
        or not key or os.environ.get('SMS_PROVIDER','2factor').strip().lower()!='2factor'
        or not 60<=expiry<=300 or not numbers
        or any(not re.fullmatch(r'[6-9][0-9]{9}',n) for n in numbers)):
        return None
    return key,numbers,expiry,'VOICE'


def password_reset_signup_allowed(mobile,hid):
    config=password_reset_config()
    return bool(config and otp_recipient_allowed(mobile,config)
                and str(hid) in {str(n) for n in password_reset_hospital_ids()})


@app.route('/patient-forgot-password',methods=['GET','POST'])
def patient_forgot_password():
    token=portal_csrf()
    config=password_reset_config()
    if request.method=='GET':
        return render_template_string("""<h1>Forgot Password?</h1>
            <nav class="patient-auth-tabs" aria-label="Patient account"><a href="/patient-login">Sign In</a><a href="/patient-signup">Sign Up</a><a href="/patient-forgot-password" aria-current="page">Forgot Password</a></nav>
            {% if enabled %}
            <p>Reset your password using the authorized demo phone previously verified or confirmed by your hospital.</p>
            <form method="post"><input type="hidden" name="csrf" value="{{token}}">
            <label>Registered mobile number<input name="mobile" type="tel" inputmode="numeric" autocomplete="tel-national" pattern="[6-9][0-9]{9}" maxlength="10" required></label>
            <label><input type="checkbox" name="otp_consent" value="yes" required> I own or am authorized to use this test number and agree to receive a voice OTP.</label>
            <button>Send Voice OTP</button></form>
            <p>Only approved demo accounts with a verified or hospital-confirmed recovery phone can use this service. Fictional numbers and unconfirmed phones must use hospital-assisted recovery.</p>
            {% else %}<p>Reset your password through your original registering hospital.</p>{% endif %}
            <h2>Recover via Hospital</h2>
            <p>Visit your registering hospital to verify your identity and request an administrator-approved recovery code.</p>
            <p><a href="/patient-hospital-recovery">Recover Password via Hospital</a></p>
            <p><a href="/patient-login">Back to Patient Login</a></p>""",token=token,enabled=config is not None)
    if config is None:
        return password_reset_error('Voice OTP recovery is currently unavailable. Contact your hospital.',503)
    mobile=request.form.get('mobile','').strip()
    if not re.fullmatch(r'[6-9][0-9]{9}',mobile) or request.form.get('otp_consent')!='yes':
        return password_reset_error('Enter a valid 10-digit mobile number and confirm consent.')
    started=_reset_time.monotonic()
    cid=secrets.token_urlsafe(32)
    tag=password_reset_phone_tag(mobile)
    # Use generic response for all well-formed requests; only send to eligible accounts.
    # Unauthorized numbers never reach the provider.
    if mobile in config[1]:
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(752619146)")
            cur.execute("DELETE FROM patient_password_reset WHERE created_at<NOW()-INTERVAL '1 day'")
            cur.execute("""UPDATE patient_password_reset SET state='expired',provider_session=NULL,
                patient_id=NULL,account_version=NULL WHERE expires_at<=NOW()
                AND state IN ('sending','sent','verified')""")
            cur.execute("SELECT count(*) FROM patient_password_reset WHERE phone_tag=%s AND created_at>NOW()-INTERVAL '15 minutes'",(tag,))
            recent=cur.fetchone()[0]
            cur.execute("SELECT 1 FROM patient_password_reset WHERE phone_tag=%s AND created_at>NOW()-INTERVAL '60 seconds'",(tag,))
            cooldown=cur.fetchone() is not None
            cur.execute("SELECT count(*) FROM patient_password_reset WHERE created_at>NOW()-INTERVAL '1 day'")
            daily=cur.fetchone()[0]
            if recent>=3 or cooldown or daily>=30:
                # Existing challenge remains usable; throttling does not lock the patient account.
                return password_reset_error('Too many reset requests. If you already received an OTP, use it; otherwise wait and try again.',429)
            cur.execute("""SELECT a.patient_id,a.auth_version FROM patient_accounts a JOIN patients p
                ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=p.hospital_id
                WHERE p.mobile_number=%s AND (p.mobile_verified_at IS NOT NULL OR a.voice_reset_phone_tag=%s)
                AND a.password_hash IS NOT NULL AND h.admin_status='Active' AND p.hospital_id=ANY(%s)""",
                (mobile,tag,password_reset_hospital_ids()))
            account=cur.fetchone()
            cur.execute("""UPDATE patient_password_reset SET state='superseded',provider_session=NULL,
                patient_id=NULL,account_version=NULL WHERE phone_tag=%s AND state IN ('sending','sent','verified')""",(tag,))
            cur.execute("""INSERT INTO patient_password_reset(challenge_id,phone_tag,patient_id,account_version,expires_at)
                VALUES (%s,%s,%s,%s,NOW()+%s*INTERVAL '1 second')""",
                (cid,tag,account[0] if account else None,account[1] if account else None,config[2]))
        provider_session=twofactor_send_otp(mobile,config,password_reset=True) if account else None
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            if provider_session:
                cur.execute("""UPDATE patient_password_reset SET provider_session=%s,state='sent'
                    WHERE challenge_id=%s AND state='sending' AND expires_at>NOW()""",(provider_session,cid))
            else:
                cur.execute("""UPDATE patient_password_reset SET state='failed',provider_session=NULL,
                    patient_id=NULL,account_version=NULL WHERE challenge_id=%s AND state='sending'""",(cid,))
    session['password_reset_challenge']=cid
    # Reduce account-eligibility timing differences among approved test numbers.
    # Unknown numbers incur no intentional worker delay. This is a bounded minimum,
    # not a guarantee of constant network timing or a production anti-abuse service.
    if mobile in config[1]:
        _reset_time.sleep(max(0,8.5-(_reset_time.monotonic()-started)))
    return redirect(url_for('patient_verify_reset_otp'))


@app.route('/patient-verify-reset-otp',methods=['GET','POST'])
def patient_verify_reset_otp():
    token=portal_csrf()
    cid=session.get('password_reset_challenge')
    if not cid:
        return redirect(url_for('patient_forgot_password'))
    if request.method=='GET':
        return render_template_string("""<h1>Verify Reset OTP</h1>
            <p>If the number is eligible and the provider accepts the request, you should receive a voice call. Enter the OTP within {{expiry}} seconds.</p>
            <form method="post"><input type="hidden" name="csrf" value="{{token}}">
            <label>One-time password<input name="otp" class="otp-input" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{4,6}" maxlength="6" required></label>
            <button>Verify OTP</button></form>
            <p><a href="/patient-forgot-password">Request another OTP</a> | <a href="/patient-login">Patient Login</a></p>""",
            token=token,expiry=(password_reset_config() or (None,None,300))[2])
    config=password_reset_config()
    if config is None:
        return password_reset_error('Voice OTP recovery is currently unavailable.',503)
    code=request.form.get('otp','').strip()
    if not re.fullmatch(r'[0-9]{4,6}',code):
        return password_reset_error('Enter the numeric OTP received on your test phone.')
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        cur.execute("""SELECT c.phone_tag,c.provider_session,c.attempts,p.mobile_number
            FROM patient_password_reset c JOIN patient_accounts a ON a.patient_id=c.patient_id
            JOIN patients p ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=p.hospital_id
            WHERE c.challenge_id=%s AND c.state='sent' AND c.expires_at>NOW() AND c.attempts<3
              AND a.auth_version=c.account_version AND a.password_hash IS NOT NULL
              AND (p.mobile_verified_at IS NOT NULL OR a.voice_reset_phone_tag=c.phone_tag)
              AND h.admin_status='Active' AND p.hospital_id=ANY(%s) FOR UPDATE OF c""",(cid,password_reset_hospital_ids()))
        row=cur.fetchone()
        if not row or not row[1] or row[3] not in config[1] or not hmac.compare_digest(row[0],password_reset_phone_tag(row[3])):
            return password_reset_error()
        cur.execute("UPDATE patient_password_reset SET attempts=attempts+1 WHERE challenge_id=%s",(cid,))
        if not twofactor_verify_otp(row[1],code,config,password_reset=True):
            if row[2]+1>=3:
                cur.execute("""UPDATE patient_password_reset SET state='failed',provider_session=NULL,
                    patient_id=NULL,account_version=NULL WHERE challenge_id=%s""",(cid,))
                return password_reset_error('OTP not verified. Attempt limit reached. Request a new code.',403)
            return render_template_string("""<h1>OTP not verified</h1><p>Check the code or request a new one.</p>
                <a href="/patient-verify-reset-otp">Try again</a> | <a href="/patient-forgot-password">New OTP</a>"""),400
        # A successful provider reply grants only password-reset scope, never a patient login.
        cur.execute("""UPDATE patient_password_reset SET state='verified',provider_session=NULL,
            expires_at=clock_timestamp()+INTERVAL '5 minutes'
            WHERE challenge_id=%s AND state='sent' AND expires_at>clock_timestamp()""",(cid,))
        if not cur.rowcount: return password_reset_error()
    return redirect(url_for('patient_reset_password'))


@app.route('/patient-reset-password',methods=['GET','POST'])
def patient_reset_password():
    token=portal_csrf()
    cid=session.get('password_reset_challenge')
    if not cid:
        return redirect(url_for('patient_forgot_password'))
    config=password_reset_config()
    if config is None:
        return password_reset_error('Voice OTP recovery is currently unavailable.',503)
    password=request.form.get('password','')
    confirm=request.form.get('confirm_password','')
    error=None
    if request.method=='POST':
        if not 12<=len(password)<=128:
            error='Use 12–128 characters for the new password.'
        elif password!=confirm:
            error='The passwords do not match.'
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        cur.execute("""SELECT c.patient_id,c.account_version,c.phone_tag,p.mobile_number
            FROM patient_password_reset c JOIN patient_accounts a ON a.patient_id=c.patient_id
            JOIN patients p ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=p.hospital_id
            WHERE c.challenge_id=%s AND c.state='verified' AND c.expires_at>clock_timestamp()
              AND a.auth_version=c.account_version AND a.password_hash IS NOT NULL
              AND (p.mobile_verified_at IS NOT NULL OR a.voice_reset_phone_tag=c.phone_tag)
              AND h.admin_status='Active' AND p.hospital_id=ANY(%s) FOR UPDATE OF c,a,p,h""",(cid,password_reset_hospital_ids()))
        row=cur.fetchone()
        if not row or row[3] not in config[1] or not hmac.compare_digest(row[2],password_reset_phone_tag(row[3])):
            return password_reset_error()
        if request.method=='POST' and not error:
            pid,version,_,mobile=row
            # Only compute a password hash after validating the scoped recovery grant.
            hashed=generate_password_hash(password)
            # Single-use grant is consumed and password updated in the same transaction.
            cur.execute("""UPDATE patient_password_reset SET state='used',provider_session=NULL,
                patient_id=NULL,account_version=NULL WHERE challenge_id=%s AND state='verified'
                AND expires_at>clock_timestamp()""",(cid,))
            if not cur.rowcount: return password_reset_error()
            cur.execute("""UPDATE patient_accounts SET password_hash=%s,enrollment_hash=NULL,
                auth_version=auth_version+1 WHERE patient_id=%s AND auth_version=%s""",(hashed,pid,version))
            if cur.rowcount!=1: raise RuntimeError('Password reset account changed')
            ledger_append(cur,'Patient Password Reset','patient',pid)
    if request.method=='POST' and not error:
        session.clear()
        return render_template_string("""<h1>Password Reset Successful</h1><p>Your password has been updated. Sign in again using your existing Patient ID or mobile number and your new password.</p>
            <p><a href="/patient-login">Patient Login</a></p>""")
    return render_template_string("""<h1>Reset Password</h1><p>OTP verified. Choose a new password within five minutes.</p>
        {% if error %}<div class="portal-error" role="alert"><p>{{error}}</p></div>{% endif %}
        <form method="post"><input type="hidden" name="csrf" value="{{token}}">
        <label>New password<input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required><small>Use 12–128 characters.</small></label>
        <label>Confirm password<input name="confirm_password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <button>Reset Password</button></form><p><a href="/patient-login">Cancel</a></p>""",
        token=token,error=error),(400 if error else 200)


# Hospital-assisted recovery is independent of SMS/Voice OTP. Explicitly scoped
# to controlled fictional research hospitals; never enabled by default.
with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("""CREATE TABLE IF NOT EXISTS hospital_patient_recovery (
        request_id TEXT PRIMARY KEY,
        patient_id VARCHAR(50) NOT NULL REFERENCES patient_accounts(patient_id),
        hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
        account_version BIGINT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('pending','approved','issued','used','rejected','cancelled')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL,
        code_digest TEXT UNIQUE,
        approved_at TIMESTAMPTZ,
        used_at TIMESTAMPTZ)""")
    cur.execute("CREATE INDEX IF NOT EXISTS hospital_recovery_patient_idx ON hospital_patient_recovery(patient_id,created_at)")


def hospital_recovery_ids():
    raw = {x.strip() for x in os.environ.get('HOSPITAL_RECOVERY_DEMO_HOSPITAL_IDS','').split(',') if x.strip()}
    if not raw or not all(re.fullmatch(r'[1-9][0-9]{0,8}', x) for x in raw):
        return []
    return sorted(int(x) for x in raw)


def hospital_recovery_digest(code):
    return hmac.new(app.secret_key.encode(), ('hospital-recovery:'+code).encode(), hashlib.sha256).hexdigest()


def recovery_page_error(message, back, status=400):
    return render_template_string("""<h1>Password Recovery</h1><div class="portal-error" role="alert">{{message}}</div>
        <p><a href="{{back}}">Back to password recovery</a></p>""", message=message, back=back), status


@app.route('/hospital-patient-recovery', methods=['GET','POST'])
def hospital_patient_recovery():
    if 'hospital_id' not in session: return redirect(url_for('hospital_login'))
    hid = session['hospital_id']
    if hid not in hospital_recovery_ids():
        return recovery_page_error('Hospital-assisted recovery is not enabled for this research hospital.', '/hospital-dashboard', 403)
    token = portal_csrf()
    if request.method == 'POST':
        action = request.form.get('action','')
        supplied = request.form.get('hospital_password','')
        if action not in ('request','issue','cancel') or not 1 <= len(supplied) <= 256:
            abort(400)
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("SELECT password_hash FROM hospitals WHERE hospital_id=%s AND admin_status='Active'", (hid,))
            hospital = cur.fetchone()
            if not hospital or not check_password_hash(hospital[0], supplied):
                return recovery_page_error('Hospital password incorrect or account inactive.', '/hospital-patient-recovery', 403)
            if action == 'request':
                identity = request.form.get('patient_id','').strip().upper()[:50]
                if request.form.get('identity_checked') != 'yes':
                    return recovery_page_error('Verify the participant in person before requesting recovery.', '/hospital-patient-recovery')
                cur.execute("""SELECT a.patient_id,a.auth_version
                    FROM patient_accounts a JOIN patients p ON p.patient_id=a.patient_id
                    WHERE (p.short_id=%s OR p.patient_id=%s) AND p.hospital_id=%s
                    AND a.password_hash IS NOT NULL FOR UPDATE OF a""", (identity,identity,hid))
                account = cur.fetchone()
                if not account:
                    return recovery_page_error('No activated patient account at this hospital matches the ID.', '/hospital-patient-recovery', 404)
                pid, version = account
                cur.execute("""SELECT count(*) FROM hospital_patient_recovery
                    WHERE patient_id=%s AND created_at>NOW()-INTERVAL '1 day'""", (pid,))
                if cur.fetchone()[0] >= 3:
                    return recovery_page_error('Recovery request limit reached. Contact the administrator.', '/hospital-patient-recovery', 429)
                # Serialize issuance with all password changes using the account row.
                cur.execute("""UPDATE hospital_patient_recovery SET state='cancelled',code_digest=NULL
                    WHERE patient_id=%s AND state IN ('pending','approved','issued')
                    AND (expires_at<=NOW() OR account_version<>%s)""", (pid,version))
                cur.execute("""SELECT 1 FROM hospital_patient_recovery WHERE patient_id=%s
                    AND state IN ('pending','approved','issued') AND expires_at>NOW()""", (pid,))
                if cur.fetchone():
                    return recovery_page_error('An active request already exists. Review it or cancel it first.', '/hospital-patient-recovery', 409)
                cur.execute("""INSERT INTO hospital_patient_recovery(request_id,patient_id,hospital_id,account_version,state,expires_at)
                    VALUES (%s,%s,%s,%s,'pending',NOW()+INTERVAL '24 hours')""",
                    (secrets.token_urlsafe(24),pid,hid,version))
                ledger_append(cur,'Hospital Patient Recovery Requested','hospital',str(hid))
            else:
                rid = request.form.get('request_id','')
                if not re.fullmatch(r'[A-Za-z0-9_-]{32}', rid): abort(400)
                # Account lock precedes request lock consistently across recovery flows.
                cur.execute("""SELECT a.patient_id,a.auth_version,p.short_id
                    FROM hospital_patient_recovery r JOIN patient_accounts a ON a.patient_id=r.patient_id
                    JOIN patients p ON p.patient_id=a.patient_id
                    WHERE r.request_id=%s AND r.hospital_id=%s AND p.hospital_id=%s
                    AND a.password_hash IS NOT NULL FOR UPDATE OF a""", (rid,hid,hid))
                account = cur.fetchone()
                if not account:
                    return recovery_page_error('Request unavailable.', '/hospital-patient-recovery', 404)
                pid,version,short_id=account
                if action == 'cancel':
                    cur.execute("""UPDATE hospital_patient_recovery SET state='cancelled',code_digest=NULL
                        WHERE request_id=%s AND hospital_id=%s AND state IN ('pending','approved','issued')""", (rid,hid))
                    if cur.rowcount != 1:
                        return recovery_page_error('Request is no longer active.', '/hospital-patient-recovery', 409)
                    ledger_append(cur,'Hospital Patient Recovery Cancelled','hospital',str(hid))
                else:
                    if request.form.get('identity_checked') != 'yes':
                        return recovery_page_error('Confirm the same verified participant is present for private delivery.', '/hospital-patient-recovery')
                    code = secrets.token_urlsafe(32)
                    cur.execute("""UPDATE hospital_patient_recovery SET state='issued',code_digest=%s,
                        expires_at=clock_timestamp()+INTERVAL '15 minutes'
                        WHERE request_id=%s AND hospital_id=%s AND patient_id=%s AND account_version=%s
                        AND state='approved' AND approved_at IS NOT NULL AND expires_at>clock_timestamp()""",
                        (hospital_recovery_digest(code),rid,hid,pid,version))
                    if cur.rowcount != 1:
                        return recovery_page_error('Approval missing, expired or already used. Request a fresh approval.', '/hospital-patient-recovery',409)
                    ledger_append(cur,'Hospital Patient Recovery Code Issued','hospital',str(hid))
                    return render_template_string("""<h1>One-time Recovery Code</h1>
                        <p>Patient ID: <strong>{{pid}}</strong></p><p>Valid for 15 minutes and one successful reset.</p>
                        <label>Recovery code<input readonly value="{{code}}" autocomplete="off" style="font-family:monospace"></label>
                        <p>Show this privately to the verified participant only. The code cannot be retrieved again.
                        The participant must use their own browser to choose their new password.</p>
                        <p><a href="/hospital-patient-recovery">Back to Recovery Requests</a></p>""",pid=short_id,code=code)
        return redirect(url_for('hospital_patient_recovery'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.request_id,p.short_id,
            CASE WHEN r.state IN ('pending','approved','issued') AND
            (r.expires_at<=NOW() OR a.auth_version<>r.account_version) THEN 'Expired' ELSE r.state END
            FROM hospital_patient_recovery r JOIN patients p ON p.patient_id=r.patient_id
            JOIN patient_accounts a ON a.patient_id=r.patient_id
            WHERE r.hospital_id=%s AND p.hospital_id=%s ORDER BY r.created_at DESC LIMIT 50""",(hid,hid))
        rows=cur.fetchall()
    return render_template_string("""<h1>Patient Password Recovery</h1>
        <p>For fictional research accounts only. Meet the participant in person and independently match them
        against the controlled demo enrollment record. A Patient ID or phone number alone is not identity proof.</p>
        <section class="ws-card"><h2>Request administrator approval</h2>
        <form method="post"><input type="hidden" name="csrf" value="{{token}}"><input type="hidden" name="action" value="request">
        <label>Patient ID<input name="patient_id" maxlength="50" required></label>
        <label><input type="checkbox" name="identity_checked" value="yes" required> I verified the demo participant in person and they requested a reset.</label>
        <label>Confirm hospital password<input type="password" name="hospital_password" maxlength="256" autocomplete="current-password" required></label>
        <button>Request Admin Approval</button></form></section>
        <section class="ws-card"><h2>Recent requests</h2>
        {% for rid,pid,state in rows %}<div class="ws-card"><p><strong>{{pid}}</strong> — {{state|title}}</p>
        {% if state in ('pending','approved','issued') %}
        <form method="post"><input type="hidden" name="csrf" value="{{token}}"><input type="hidden" name="request_id" value="{{rid}}">
        {% if state=='approved' %}<label><input type="checkbox" name="identity_checked" value="yes"> Verified participant is present for private code delivery.</label>{% endif %}
        <label>Confirm hospital password<input type="password" name="hospital_password" maxlength="256" autocomplete="current-password" required></label>
        {% if state=='approved' %}<button name="action" value="issue">Generate Recovery Code</button>{% endif %}
        <button name="action" value="cancel">Cancel Request</button></form>
        {% endif %}</div>{% else %}<p>No recovery requests yet.</p>{% endfor %}</section>
        <p><a href="/hospital-dashboard">Dashboard</a></p>""",token=token,rows=rows)


@app.route('/admin-patient-recovery', methods=['GET','POST'])
def admin_patient_recovery():
    if session.get('admin') is not True: return redirect(url_for('admin_login'))
    configured=os.environ.get('ADMIN_PASSWORD','')
    if len(configured)<16: abort(503)
    expected=hmac.new(app.secret_key.encode(),configured.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(session.get('admin_tag',''),expected):
        session.clear()
        return redirect(url_for('admin_login'))
    token=portal_csrf()
    allowed=hospital_recovery_ids()
    if request.method == 'POST':
        rid=request.form.get('request_id','')
        action=request.form.get('action','')
        supplied=request.form.get('admin_password','')
        if not re.fullmatch(r'[A-Za-z0-9_-]{32}',rid) or action not in ('approve','reject'): abort(400)
        if len(supplied)>256 or not hmac.compare_digest(supplied.encode(),configured.encode()):
            return recovery_page_error('Administrator password incorrect.', '/admin-patient-recovery',403)
        if action=='approve' and request.form.get('independent_check')!='yes':
            return recovery_page_error('Independently confirm the participant and hospital request before approving.', '/admin-patient-recovery')
        with closing(report_db()) as conn, conn, conn.cursor() as cur:
            cur.execute("""SELECT a.patient_id,a.auth_version,r.hospital_id
                FROM hospital_patient_recovery r JOIN patient_accounts a ON a.patient_id=r.patient_id
                JOIN patients p ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=r.hospital_id
                WHERE r.request_id=%s AND r.hospital_id=ANY(%s::integer[]) AND p.hospital_id=r.hospital_id
                AND h.admin_status='Active' AND a.password_hash IS NOT NULL FOR UPDATE OF a""", (rid,allowed))
            account=cur.fetchone()
            if not account:
                return recovery_page_error('Request unavailable.', '/admin-patient-recovery',404)
            pid,version,hid=account
            if action=='approve':
                cur.execute("""UPDATE hospital_patient_recovery SET state='approved',approved_at=clock_timestamp(),
                    expires_at=clock_timestamp()+INTERVAL '1 hour' WHERE request_id=%s AND account_version=%s
                    AND state='pending' AND expires_at>clock_timestamp()""",(rid,version))
            else:
                cur.execute("""UPDATE hospital_patient_recovery SET state='rejected',code_digest=NULL
                    WHERE request_id=%s AND state IN ('pending','approved','issued')""",(rid,))
            if cur.rowcount!=1:
                return recovery_page_error('Request expired, changed or already processed.', '/admin-patient-recovery',409)
            ledger_append(cur,'Hospital Patient Recovery '+('Approved' if action=='approve' else 'Rejected'),'admin',str(hid))
        return redirect(url_for('admin_patient_recovery'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.request_id,p.short_id,h.hospital_id,h.hospital_name,
            CASE WHEN r.state IN ('pending','approved','issued') AND
            (r.expires_at<=NOW() OR r.account_version<>a.auth_version) THEN 'Expired' ELSE r.state END
            FROM hospital_patient_recovery r JOIN patients p ON p.patient_id=r.patient_id
            JOIN patient_accounts a ON a.patient_id=r.patient_id JOIN hospitals h ON h.hospital_id=r.hospital_id
            WHERE h.hospital_id=ANY(%s::integer[]) AND p.hospital_id=h.hospital_id AND h.admin_status='Active'
            ORDER BY r.created_at DESC LIMIT 100""",(allowed,))
        rows=cur.fetchall()
    return render_template_string("""<h1>Patient Recovery Approvals</h1>
        <p>Independently verify the demo participant and the registering hospital's request before approval.
        Never approve based solely on the ID, phone number or hospital checkbox.</p>
        {% for rid,pid,hid,hospital,state in rows %}
        <div class="ws-card"><h2>{{pid}} — {{state|title}}</h2><p>{{hospital}} (Hospital {{hid}})</p>
        {% if state in ('pending','approved','issued') %}<form method="post">
        <input type="hidden" name="csrf" value="{{token}}"><input type="hidden" name="request_id" value="{{rid}}">
        {% if state=='pending' %}<label><input type="checkbox" name="independent_check" value="yes"> Independent verification completed.</label>{% endif %}
        <label>Confirm admin password<input type="password" name="admin_password" maxlength="256" autocomplete="current-password" required></label>
        {% if state=='pending' %}<button name="action" value="approve">Approve Recovery</button>{% endif %}
        <button name="action" value="reject">Reject / Revoke</button></form>{% endif %}
        </div>{% else %}<p>No recovery requests from enabled research hospitals.</p>{% endfor %}
        <p><a href="/admin-dashboard">Admin Dashboard</a></p>""",rows=rows,token=token)


@app.route('/patient-hospital-recovery', methods=['GET','POST'])
def patient_hospital_recovery():
    token=portal_csrf()
    allowed=hospital_recovery_ids()
    if not allowed:
        return recovery_page_error('Hospital-assisted recovery is currently unavailable.', '/patient-forgot-password',503)
    error=None
    if request.method=='POST':
        identity=request.form.get('patient_id','').strip().upper()[:50]
        code=request.form.get('code','').strip()
        password=request.form.get('password','')
        confirm=request.form.get('confirm_password','')
        if not 12<=len(password)<=128 or password!=confirm:
            error='Choose a matching new password of 12–128 characters.'
        elif not re.fullmatch(r'[A-Za-z0-9_-]{43}',code):
            error='Invalid or expired recovery details. Contact the registering hospital.'
        else:
            digest=hospital_recovery_digest(code)
            with closing(report_db()) as conn, conn, conn.cursor() as cur:
                # Validate the high-entropy digest, owning hospital, active status, expiry
                # and current account version. Lock account before atomic consumption.
                cur.execute("""SELECT a.patient_id,a.auth_version,r.request_id,r.hospital_id
                    FROM hospital_patient_recovery r JOIN patient_accounts a ON a.patient_id=r.patient_id
                    JOIN patients p ON p.patient_id=a.patient_id JOIN hospitals h ON h.hospital_id=r.hospital_id
                    WHERE r.code_digest=%s AND (p.short_id=%s OR p.patient_id=%s)
                    AND r.hospital_id=ANY(%s::integer[]) AND p.hospital_id=r.hospital_id AND h.admin_status='Active'
                    AND r.state='issued' AND r.approved_at IS NOT NULL AND r.expires_at>clock_timestamp()
                    AND a.auth_version=r.account_version AND a.password_hash IS NOT NULL FOR UPDATE OF a""",
                    (digest,identity,identity,allowed))
                row=cur.fetchone()
                if row:
                    pid,version,rid,hid=row
                    hashed=generate_password_hash(password)
                    cur.execute("""UPDATE hospital_patient_recovery SET state='used',code_digest=NULL,used_at=clock_timestamp()
                        WHERE request_id=%s AND state='issued' AND code_digest=%s
                        AND account_version=%s AND expires_at>clock_timestamp()""",(rid,digest,version))
                    if cur.rowcount==1:
                        cur.execute("""UPDATE patient_accounts SET password_hash=%s,enrollment_hash=NULL,auth_version=auth_version+1
                            WHERE patient_id=%s AND auth_version=%s""",(hashed,pid,version))
                        if cur.rowcount!=1: raise RuntimeError('Recovery account changed')
                        ledger_append(cur,'Hospital Assisted Patient Password Reset','patient',pid)
                        ledger_append(cur,'Hospital Patient Recovery Completed','hospital',str(hid))
                        session.clear()
                        return render_template_string("""<h1>Password Reset Successful</h1>
                            <p>Sign in with your existing Patient ID and new password. Previous sessions have been invalidated.</p>
                            <a href="/patient-login">Patient Login</a>""")
                error='Invalid or expired recovery details. Contact the registering hospital.'
    return render_template_string("""<h1>Recover Password via Hospital</h1>
        <p>Visit your registering hospital for identity verification and administrator-approved recovery.
        Enter the one-time code provided privately by the hospital. No phone OTP is needed for this method.</p>
        {% if error %}<div class="portal-error" role="alert">{{error}}</div>{% endif %}
        <form method="post"><input type="hidden" name="csrf" value="{{token}}">
        <label>Patient ID<input name="patient_id" maxlength="50" required autocomplete="username"></label>
        <label>Recovery code<input name="code" maxlength="43" minlength="43" autocomplete="off" spellcheck="false" required></label>
        <label>New password<input type="password" name="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <label>Confirm password<input type="password" name="confirm_password" minlength="12" maxlength="128" autocomplete="new-password" required></label>
        <button>Reset Password</button></form>
        <p><a href="/patient-forgot-password">Other recovery options</a> | <a href="/patient-login">Patient Login</a></p>""",
        token=token,error=error),(400 if error else 200)


@app.before_request
def enforce_patient_session_version():
    # Existing pre-update cookies must sign in once. Reset invalidates all earlier patient sessions.
    if 'patient_id' not in session or request.endpoint in ('portal_visual','static'):
        return
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute("SELECT auth_version FROM patient_accounts WHERE patient_id=%s AND password_hash IS NOT NULL",(session['patient_id'],))
        row=cur.fetchone()
    if not row or session.get('patient_auth_version')!=row[0]:
        session.clear()
        if request.endpoint in ('patient_dashboard','patient_mobile','patient_report','patient_logout'):
            return redirect(url_for('patient_login'))


@app.route('/patient-login',methods=['GET','POST'])
def patient_login():
    token=portal_csrf()
    error=None
    if request.method=='POST':
        identity=request.form.get('identity','').strip().upper()
        password=request.form.get('password','')
        # Accept the usual +91 prefix for Indian mobile numbers as well as the stored 10 digits.
        if re.fullmatch(r'\+91[6-9][0-9]{9}',identity):
            identity=identity[3:]
        with closing(report_db()) as conn, conn.cursor() as cur:
            cur.execute('SELECT a.password_hash,a.patient_id,a.auth_version FROM patient_accounts a JOIN patients p ON p.patient_id=a.patient_id WHERE p.mobile_number=%s OR p.patient_id=%s OR p.short_id=%s',(identity,identity,identity))
            row=cur.fetchone()
        if not row or not row[0] or len(password)>128 or not check_password_hash(row[0],password):
            error='Invalid login or password. Check your details or reset your password.'
        else:
            session.clear(); session['patient_id']=row[1]; session['patient_auth_version']=row[2]
            return redirect(url_for('patient_dashboard'))
    return render_template_string("""<h1>Patient Login</h1><p class="intro">Access your records and manage hospital access requests.</p>
    {% if error %}<div class="portal-error" role="alert"><p>{{error}}</p></div>{% endif %}
    <nav class="patient-auth-tabs" aria-label="Patient account"><a href="/patient-login" aria-current="page">Sign In</a><a href="/patient-signup">Sign Up</a><a href="/patient-forgot-password">Forgot Password</a></nav>
    <form method=post><input type=hidden name=csrf value='{{token}}'><label>Registered mobile number or Patient ID<input name=identity autocomplete=username required></label><label>Password<input type=password name=password autocomplete=current-password required></label><button>Sign In</button></form>
    <p class="form-footer">Already registered by a hospital but no password? <a href='/patient-activate'>Set up your account at that hospital</a>.</p><p>New signup? Sign in once your hospital approves it.</p>""",token=token,error=error),(401 if error else 200)


@app.route('/patient-dashboard',methods=['GET','POST'])
def patient_dashboard():
    if 'patient_id' not in session: return redirect(url_for('patient_login'))
    pid=session['patient_id']; token=portal_csrf()
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        if request.method=='POST':
            action=request.form.get('action')
            if action not in ('Approved','Rejected','Revoked'): abort(400)
            prior='Approved' if action=='Revoked' else 'Pending'
            cur.execute('UPDATE sharing_requests SET status=%s,patient_approved=%s WHERE patient_id=%s AND id::text=%s AND status=%s RETURNING id',(action,action=='Approved',pid,request.form.get('id',''),prior))
            row=cur.fetchone()
            if not row: abort(403)
            cur.execute('INSERT INTO sharing_audit(request_id,patient_actor,action) VALUES(%s,%s,%s)',(row[0],pid,action))
            ledger_append(cur, 'Access '+action, 'patient', pid)
            return redirect(url_for('patient_dashboard'))
        cur.execute('SELECT short_id,mobile_number FROM patients WHERE patient_id=%s',(pid,)); profile=cur.fetchone()
        cur.execute('SELECT a.id,h.hospital_name,a.status FROM sharing_requests a JOIN hospitals h ON h.hospital_id=a.requester WHERE a.patient_id=%s',(pid,)); rows=cur.fetchall()
        cur.execute('SELECT report_id,filename,sha256 FROM medical_reports WHERE patient_id=%s',(pid,)); reports=cur.fetchall()
        cur.execute('SELECT l.action,l.created_at FROM sharing_audit l JOIN sharing_requests a ON a.id=l.request_id WHERE a.patient_id=%s ORDER BY l.id DESC',(pid,)); audit=cur.fetchall()
    return render_template_string("""<h1>Patient Dashboard</h1><p>Fictional data only. Patient ID: {{profile[0]}}</p><a href="/patient-mobile">Add mobile number (existing account)</a><h2>Medical reports</h2>{% for r in reports %}<p>{{r[1]}} — {{r[2]}} <a href='{{url_for('patient_report',rid=r[0])}}'>Download verified report</a></p>{% endfor %}<h2>Access requests</h2>{% for r in rows %}<p>{{r[1]}} — {{r[2]}}</p><form method=post><input type=hidden name=csrf value='{{token}}'><input type=hidden name=id value='{{r[0]}}'>{% if r[2]=='Pending' %}<button name=action value=Approved>Approve</button><button name=action value=Rejected>Reject</button>{% elif r[2]=='Approved' %}<button name=action value=Revoked>Revoke</button>{% endif %}</form>{% endfor %}<h2>Permission history</h2>{% for a in audit %}<p>{{a[0]}} — {{a[1]}}</p>{% endfor %}<form method=post action='/patient-logout'><input type=hidden name=csrf value='{{token}}'><button>Logout</button></form>""",pid=pid,profile=profile,token=token,rows=rows,reports=reports,audit=audit)

@app.route('/patient-mobile',methods=['GET','POST'])
def patient_mobile():
    if 'patient_id' not in session: return redirect(url_for('patient_login'))
    token=portal_csrf(); pid=session['patient_id']
    if request.method=='POST':
        mobile=request.form.get('mobile','').strip()
        if len(mobile)!=10 or not mobile.isascii() or not mobile.isdigit(): abort(400,'Enter 10 digits')
        try:
            with closing(report_db()) as conn, conn, conn.cursor() as cur:
                cur.execute('SELECT password_hash FROM patient_accounts WHERE patient_id=%s',(pid,)); row=cur.fetchone()
                if not row or not row[0] or not check_password_hash(row[0],request.form.get('password','')): abort(403)
                cur.execute('UPDATE patients SET mobile_number=%s WHERE patient_id=%s AND mobile_number IS NULL',(mobile,pid))
                if not cur.rowcount: abort(409,'Mobile already set; contact hospital')
        except psycopg2.errors.UniqueViolation: abort(409,'Mobile already registered')
        return redirect(url_for('patient_dashboard'))
    return render_template_string("""<h1>Add demo mobile number</h1><p>Existing accounts only. No SMS verification. Use fictional data.</p><form method=post><input type=hidden name=csrf value="{{token}}"><label>Mobile number<input name=mobile type=tel pattern="[0-9]{10}" required></label><label>Current password<input type=password name=password autocomplete=current-password required></label><button>Save</button></form>""",token=token)

@app.route('/patient-report/<rid>')
def patient_report(rid):
    if 'patient_id' not in session: return redirect(url_for('patient_login'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute('SELECT patient_id,filename,nonce,ciphertext,sha256,hospital_id FROM medical_reports WHERE report_id=%s AND patient_id=%s',(rid,session['patient_id'])); row=cur.fetchone()
    if not row: abort(404)
    pid,filename,nonce,ciphertext,digest,owner=row
    try: data=report_cipher().decrypt(bytes(nonce),bytes(ciphertext),report_aad(rid,pid,owner,filename))
    except InvalidTag: abort(409,'Integrity verification failed')
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(),digest): abort(409,'SHA-256 mismatch')
    ledger_access("patient", pid)
    return send_file(BytesIO(data),mimetype='application/octet-stream',as_attachment=True,download_name=filename,max_age=0)

@app.route('/patient-logout',methods=['POST'])
def patient_logout():
    portal_csrf(); session.clear(); return redirect(url_for('patient_login'))

# Centralized hash-linked research audit ledger. No clinical content in blocks.
import json
from datetime import datetime, timezone

def ledger_hash(number, stamp, event, role, actor, previous):
    return hashlib.sha256(json.dumps([number,stamp,event,role,actor,previous],separators=(',',':')).encode()).hexdigest()

with closing(report_db()) as conn, conn, conn.cursor() as cur:
    cur.execute("""CREATE TABLE IF NOT EXISTS cloud_audit_blocks (
        number BIGINT PRIMARY KEY, stamp TEXT NOT NULL, event TEXT NOT NULL,
        role TEXT NOT NULL, actor TEXT NOT NULL, previous TEXT NOT NULL, digest TEXT NOT NULL)""")

def ledger_append(cur,event,role,actor):
    cur.execute('LOCK TABLE cloud_audit_blocks IN EXCLUSIVE MODE')
    cur.execute('SELECT number,digest FROM cloud_audit_blocks ORDER BY number DESC LIMIT 1')
    last=cur.fetchone()
    number,previous=(last[0]+1,last[1]) if last else (1,'0'*64)
    stamp=datetime.now(timezone.utc).isoformat()
    # Pseudonymous actor tag, not a patient ID or name.
    tag=hmac.new(app.secret_key.encode(),(role+':'+actor).encode(),hashlib.sha256).hexdigest()
    digest=ledger_hash(number,stamp,event,role,tag,previous)
    cur.execute('INSERT INTO cloud_audit_blocks VALUES (%s,%s,%s,%s,%s,%s,%s)',(number,stamp,event,role,tag,previous,digest))

def ledger_access(role,actor):
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        ledger_append(cur,'Report Accessed',role,actor)

def ledger_verify(rows):
    previous='0'*64
    for expected,row in enumerate(rows,1):
        number,stamp,event,role,actor,link,digest=row
        if number!=expected or link!=previous or not hmac.compare_digest(digest,ledger_hash(number,stamp,event,role,actor,link)):
            return False
        previous=digest
    return True

@app.route('/audit-ledger')
def audit_ledger():
    if 'hospital_id' not in session: return redirect(url_for('hospital_login'))
    with closing(report_db()) as conn, conn.cursor() as cur:
        cur.execute('SELECT * FROM cloud_audit_blocks ORDER BY number')
        rows=cur.fetchall()
    valid=ledger_verify(rows)
    altered=list(rows)
    if altered:
        row=list(altered[0]); row[2]='SIMULATED CHANGE'; altered[0]=tuple(row)
    # Only show own hospital events; global verification exposes aggregate status only.
    tag=hmac.new(app.secret_key.encode(),('hospital:'+str(session['hospital_id'])).encode(),hashlib.sha256).hexdigest()
    own=[r for r in rows if r[3]=='hospital' and r[4]==tag]
    return render_template_string("""<h1>Cloud Blockchain Audit Ledger</h1>
    <p>Centralized research prototype. Fictional data only.</p>
    <p>Total blocks: {{count}}</p><p>Chain integrity: {{status}}</p>
    <p>In-memory tampering test: {{test}}</p><h2>Your hospital events</h2>
    <table border=1><tr><th>Block</th><th>UTC</th><th>Event</th><th>Previous hash</th><th>Block hash</th></tr>
    {% for r in own %}<tr><td>{{r[0]}}</td><td>{{r[1]}}</td><td>{{r[2]}}</td><td>{{r[5]}}</td><td>{{r[6]}}</td></tr>{% endfor %}</table>
    <a href='/hospital-dashboard'>Dashboard</a>""",count=len(rows),status=('Verified' if valid else 'FAILED') if rows else 'Empty',test=('Detected' if not ledger_verify(altered) else 'FAILED') if rows else 'No blocks yet',own=own)


# Separate public-testnet demonstration; does not change database permissions.
SEPOLIA_ADDRESS = '0x8c0AfEA226EAA023469B7cE17b62b6f8a9d0d65E'
SEPOLIA_ABI = [{'inputs': [], 'stateMutability': 'nonpayable', 'type': 'constructor'}, {'anonymous': False, 'inputs': [{'indexed': False, 'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'indexed': False, 'internalType': 'address', 'name': 'hospital', 'type': 'address'}, {'indexed': False, 'internalType': 'enum HealthcareAccess.Status', 'name': 'status', 'type': 'uint8'}], 'name': 'AccessChanged', 'type': 'event'}, {'anonymous': False, 'inputs': [{'indexed': False, 'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'indexed': False, 'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'AccessRequested', 'type': 'event'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'approveAccess', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'anonymous': False, 'inputs': [{'indexed': False, 'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'HospitalRegistered', 'type': 'event'}, {'anonymous': False, 'inputs': [{'indexed': False, 'internalType': 'address', 'name': 'patient', 'type': 'address'}], 'name': 'PatientRegistered', 'type': 'event'}, {'inputs': [{'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'registerHospital', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'inputs': [{'internalType': 'address', 'name': 'patient', 'type': 'address'}], 'name': 'registerPatient', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'internalType': 'address', 'name': 'patient', 'type': 'address'}, {'internalType': 'bytes32', 'name': 'reportHash', 'type': 'bytes32'}], 'name': 'registerReport', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'rejectAccess', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'anonymous': False, 'inputs': [{'indexed': False, 'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'indexed': False, 'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'ReportRegistered', 'type': 'event'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}], 'name': 'requestAccess', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'revokeAccess', 'outputs': [], 'stateMutability': 'nonpayable', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': '', 'type': 'string'}, {'internalType': 'address', 'name': '', 'type': 'address'}], 'name': 'accessStatus', 'outputs': [{'internalType': 'enum HealthcareAccess.Status', 'name': '', 'type': 'uint8'}], 'stateMutability': 'view', 'type': 'function'}, {'inputs': [], 'name': 'admin', 'outputs': [{'internalType': 'address', 'name': '', 'type': 'address'}], 'stateMutability': 'view', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': 'reportId', 'type': 'string'}, {'internalType': 'address', 'name': 'hospital', 'type': 'address'}], 'name': 'checkAccess', 'outputs': [{'internalType': 'bool', 'name': '', 'type': 'bool'}], 'stateMutability': 'view', 'type': 'function'}, {'inputs': [{'internalType': 'address', 'name': '', 'type': 'address'}], 'name': 'hospitals', 'outputs': [{'internalType': 'bool', 'name': '', 'type': 'bool'}], 'stateMutability': 'view', 'type': 'function'}, {'inputs': [{'internalType': 'address', 'name': '', 'type': 'address'}], 'name': 'patients', 'outputs': [{'internalType': 'bool', 'name': '', 'type': 'bool'}], 'stateMutability': 'view', 'type': 'function'}, {'inputs': [{'internalType': 'string', 'name': '', 'type': 'string'}], 'name': 'reports', 'outputs': [{'internalType': 'address', 'name': 'patient', 'type': 'address'}, {'internalType': 'address', 'name': 'hospital', 'type': 'address'}, {'internalType': 'bytes32', 'name': 'reportHash', 'type': 'bytes32'}, {'internalType': 'bool', 'name': 'exists', 'type': 'bool'}], 'stateMutability': 'view', 'type': 'function'}]

from web3 import Web3

@app.route('/sepolia', methods=['GET','POST'])
def sepolia_demo():
    token=portal_csrf()
    result=None; payload=None; name="admin"; submitted=[]
    specs={a['name']:a for a in SEPOLIA_ABI if a['type']=='function'}
    if request.method=='POST':
        name=request.form.get('function','')
        if name not in specs: abort(400)
        spec=specs[name]
        submitted=[request.form.get('arg'+str(i),'') for i in range(len(spec['inputs']))]
        try:
            args=[]
            for i,field in enumerate(spec['inputs']):
                value=request.form.get('arg'+str(i),'').strip()
                if field['type']=='address': value=Web3.to_checksum_address(value)
                elif field['type']=='bytes32':
                    value=bytes.fromhex(value.removeprefix('0x'))
                    if len(value)!=32: raise ValueError()
                elif field['type']=='string':
                    import re
                    if not re.fullmatch(r'DEMO-[A-Za-z0-9-]{1,80}',value): raise ValueError()
                args.append(value)
            w3=Web3()
            contract=w3.eth.contract(address=Web3.to_checksum_address(SEPOLIA_ADDRESS),abi=SEPOLIA_ABI)
            if spec['stateMutability']=='view':
                rpc=Web3(Web3.HTTPProvider(os.environ['SEPOLIA_RPC_URL'],request_kwargs={'timeout':12}))
                if rpc.eth.chain_id!=11155111 or not rpc.eth.get_code(Web3.to_checksum_address(SEPOLIA_ADDRESS)): raise ValueError()
                c=rpc.eth.contract(address=Web3.to_checksum_address(SEPOLIA_ADDRESS),abi=SEPOLIA_ABI)
                result=str(getattr(c.functions,name)(*args).call())
            else:
                result="Wallet transactions paused pending security review."
        except Exception as exc:
            app.logger.warning('Sepolia demo: %s',type(exc).__name__)
            result='Invalid input or RPC unavailable. Check the inputs and Sepolia RPC configuration.'
    return render_template_string("""<h1>Ethereum Sepolia — isolated research demo</h1>
    <p>Use fictional DEMO identifiers and dedicated test wallets only. Public blockchain data is permanent. This console does not grant access to stored medical files or authenticate portal users.</p>
    <p><a href='https://sepolia.etherscan.io/address/{{address}}'>Contract on Etherscan</a></p>
    <form method=post><input type=hidden name=csrf value='{{token}}'>
    <label>Contract function<select name=function id=fn>{% for item in specs %}<option value="{{item}}" {% if item == selected %}selected{% endif %}>{{item}}</option>{% endfor %}</select></label>
    <div id=args></div><button>Prepare transaction / Read state</button></form>
    {% if result is not none %}<pre>{{result}}</pre>{% endif %}
    {% if payload %}<p>Review transaction in MetaMask. Only approve if the selected test account is correct.</p><button id=send>Send with MetaMask</button>{% endif %}
    <p id=status></p><a id=tx hidden>View transaction on Etherscan</a><p><a href='/'>Home</a></p>
    <script>
    const specs={{specs|tojson}}, fn=document.getElementById('fn'), args=document.getElementById('args');
    const submitted={{submitted|tojson}}, selected={{selected|tojson}};
    function fields(restore=false){args.replaceChildren(); specs[fn.value].inputs.forEach((f,i)=>{const label=document.createElement('label');label.textContent=(f.name||'Argument '+(i+1))+' ('+f.type+') ';const input=document.createElement('input');input.name='arg'+i;input.required=true;if(restore && fn.value===selected)input.value=submitted[i]||'';label.append(input);args.append(label,document.createElement('br'));});}
    fn.onchange=()=>fields(false);fields(true);
    const data={{payload|tojson}}, address={{address|tojson}};
    if(data) document.getElementById('send').onclick=async()=>{const status=document.getElementById('status');try{if(!window.ethereum)throw Error('MetaMask required');const accounts=await ethereum.request({method:'eth_requestAccounts'});if(await ethereum.request({method:'eth_chainId'})!=='0xaa36a7')throw Error('Switch MetaMask to Sepolia first');const hash=await ethereum.request({method:'eth_sendTransaction',params:[{from:accounts[0],to:address,data,value:'0x0'}]});status.textContent='Submitted, not yet confirmed: '+hash;const link=document.getElementById('tx');link.href='https://sepolia.etherscan.io/tx/'+hash;link.hidden=false;}catch(e){status.textContent=e.message;}};
    </script>""",token=token,specs=specs,result=result,payload=payload,address=SEPOLIA_ADDRESS,selected=name,submitted=submitted)


# Administrator portal (cloud account management, not Ethereum governance).
from datetime import timedelta
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)

@app.before_request
def enforce_hospital_status():
    if 'hospital_id' in session:
        with closing(report_db()) as conn, conn.cursor() as cur:
            cur.execute('SELECT admin_status FROM hospitals WHERE hospital_id=%s',(session['hospital_id'],))
            row=cur.fetchone()
        if not row or row[0]!='Active':
            session.clear()
            abort(403,'Hospital account is not active. Contact administrator.')

@app.route('/admin-login', methods=['GET','POST'])
def admin_login():
    token=portal_csrf()
    if request.method=='POST':
        configured=os.environ.get('ADMIN_PASSWORD','')
        if len(configured)<16: abort(503,'Administrator login not configured')
        supplied=request.form.get('password','')
        if len(supplied)>256 or not hmac.compare_digest(supplied.encode(),configured.encode()):
            abort(401,'Invalid administrator credentials')
        session.clear(); session.permanent=True; session['admin']=True; session['admin_tag']=hmac.new(app.secret_key.encode(),configured.encode(),hashlib.sha256).hexdigest()
        return redirect(url_for('admin_dashboard'))
    return render_template_string("""<h1>Administrator Login</h1><form method=post><input type=hidden name=csrf value="{{token}}"><label>Admin password <input type=password name=password required maxlength=256 autocomplete=current-password></label><button>Login</button></form><a href='/'>Home</a>""",token=token)

@app.route('/admin-dashboard',methods=['GET','POST'])
def admin_dashboard():
    if session.get('admin') is not True: return redirect(url_for('admin_login'))
    if len(os.environ.get('ADMIN_PASSWORD',''))<16: abort(503)
    if not hmac.compare_digest(session.get('admin_tag',''),hmac.new(app.secret_key.encode(),os.environ['ADMIN_PASSWORD'].encode(),hashlib.sha256).hexdigest()):
        session.clear(); return redirect(url_for('admin_login'))
    token=portal_csrf()
    q=request.args.get('q','').strip()[:200]
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        if request.method=='POST':
            action=request.form.get('action','')
            if action not in ('Active','Inactive'): abort(400)
            cur.execute('UPDATE hospitals SET admin_status=%s WHERE hospital_id::text=%s RETURNING hospital_id',(action,request.form.get('hid','')))
            row=cur.fetchone()
            if not row: abort(404)
            ledger_append(cur,'Hospital '+action,'admin',str(row[0]))
            return redirect(url_for('admin_dashboard'))
        cur.execute("SELECT count(*),count(*) FILTER (WHERE admin_status='Active'),count(*) FILTER (WHERE admin_status='Pending'),count(*) FILTER (WHERE admin_status='Inactive') FROM hospitals")
        counts=cur.fetchone()
        cur.execute("SELECT hospital_id,hospital_name,email,city,created_at,admin_status FROM hospitals WHERE hospital_name ILIKE %s OR city ILIKE %s OR hospital_id::text=%s ORDER BY hospital_id",('%'+q+'%','%'+q+'%',q))
        rows=cur.fetchall()
    return render_template_string("""<!doctype html><meta name=viewport content='width=device-width, initial-scale=1'><title>Hospital Management</title><style>body{font:16px system-ui;background:#f1f5f9;color:#142c46;margin:24px}main{max-width:1200px;margin:auto}table{border-collapse:collapse;background:white;width:100%}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:left}button{padding:8px;background:#176b70;color:white;border:0;border-radius:5px}input{padding:8px}.stats{display:flex;gap:16px;flex-wrap:wrap}.stats p{background:white;padding:18px;border-radius:8px}</style><main><h1>Admin Dashboard — Registered Hospitals</h1><p><a href="{{ url_for('admin_global_audit') }}">Global Blockchain Audit Ledger &amp; Research Statistics</a> | <a href="/admin-patient-recovery">Patient Recovery Approvals</a></p><div class=stats><p>Total: {{counts[0]}}</p><p>Active: {{counts[1]}}</p><p>Pending: {{counts[2]}}</p><p>Inactive: {{counts[3]}}</p></div><form method=get><input name=q value="{{q}}" placeholder='Hospital name, city or ID'><button>Search</button> <a href='/admin-dashboard'>Show all</a></form><p>Research prototype. Approval is administrative, not clinical accreditation.</p><div style='overflow:auto'><table><tr><th>ID</th><th>Hospital</th><th>Email</th><th>City</th><th>Registered</th><th>Status</th><th>Action</th></tr>{% for r in rows %}<tr>{% for v in r %}<td>{{v}}</td>{% endfor %}<td><form method=post><input type=hidden name=csrf value="{{token}}"><input type=hidden name=hid value="{{r[0]}}">{% if r[5]=='Active' %}<button name=action value=Inactive>Deactivate</button>{% else %}<button name=action value=Active>Approve / Activate</button>{% endif %}</form></td></tr>{% else %}<tr><td colspan=7>No hospitals found</td></tr>{% endfor %}</table></div><p><a href='/'>Home</a></p><form method=post action='/admin-logout'><input type=hidden name=csrf value="{{token}}"><button>Logout</button></form></main>""",counts=counts,rows=rows,q=q,token=token)

@app.route('/admin-logout',methods=['POST'])
def admin_logout():
    portal_csrf(); session.clear(); return redirect(url_for('admin_login'))


@app.route('/admin-global-audit')
def admin_global_audit():
    if session.get('admin') is not True:
        return redirect(url_for('admin_login'))
    configured = os.environ.get('ADMIN_PASSWORD', '')
    if len(configured) < 16:
        abort(503)
    expected = hmac.new(app.secret_key.encode(), configured.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(session.get('admin_tag', ''), expected):
        session.clear()
        return redirect(url_for('admin_login'))
    with closing(report_db()) as conn, conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cur.execute('SELECT (SELECT count(*) FROM hospitals), (SELECT count(*) FROM patients), (SELECT count(*) FROM medical_reports)')
        totals = cur.fetchone()
        cur.execute('SELECT status, count(*) FROM sharing_requests GROUP BY status')
        statuses = dict(cur.fetchall())
        cur.execute('SELECT number,stamp,event,role,actor,previous,digest FROM cloud_audit_blocks ORDER BY number')
        rows = cur.fetchall()
    valid = ledger_verify(rows)
    altered = list(rows)
    if altered:
        r = list(altered[0]); r[2] += ' [SIMULATED CHANGE]'; altered[0] = tuple(r)
    return render_template_string("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Global Audit Ledger</title><style>
    body{font:16px system-ui;background:#f1f5f9;color:#142c46;margin:24px}main{max-width:1400px;margin:auto}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.card{background:white;padding:18px;border-radius:8px;border:1px solid #dbe4ee}.card strong{display:block;font-size:26px}table{border-collapse:collapse;background:white;width:100%}td,th{padding:10px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}.hash{font:12px monospace;overflow-wrap:anywhere;min-width:160px}a{color:#176b70}h2{margin-top:28px}</style></head><body><main>
    <p><a href="{{url_for('admin_dashboard')}}">Back to Admin Dashboard</a></p><h1>Global Blockchain Audit Ledger</h1><p>Centralized hash-linked research ledger. Fictional data only. Not an Ethereum transaction ledger.</p>
    <div class="stats">{% for label,value in metrics %}<div class="card">{{label}}<strong>{{value}}</strong></div>{% endfor %}</div>
    <h2>Integrity verification</h2><p>Chain integrity: <strong>{{integrity}}</strong></p><p>In-memory tampering test: <strong>{{tamper}}</strong></p><p>The simulation does not modify stored blocks. Verification does not establish resistance to a privileged database rewrite.</p>
    <h2>All system audit events</h2><p>Actor tags are pseudonymous. No patient names, passwords or medical report contents are displayed.</p><div style="overflow:auto"><table><thead><tr><th>Block</th><th>UTC</th><th>Event</th><th>Role</th><th>Actor tag</th><th>Previous hash</th><th>Block hash</th></tr></thead><tbody>{% for r in rows %}<tr><td>{{r[0]}}</td><td>{{r[1]}}</td><td>{{r[2]}}</td><td>{{r[3]}}</td>{% for v in r[4:] %}<td class="hash">{{v}}</td>{% endfor %}</tr>{% else %}<tr><td colspan="7">No audit events recorded.</td></tr>{% endfor %}</tbody></table></div></main></body></html>""", metrics=[('Registered hospitals',totals[0]),('Registered patients',totals[1]),('Encrypted reports',totals[2]),('Audit blocks',len(rows)),('Total access requests',sum(statuses.values()))]+[(status+' requests',statuses.get(status,0)) for status in ('Pending','Approved','Rejected','Revoked')], rows=rows, integrity=('Verified' if valid else 'FAILED') if rows else 'Empty', tamper=('Detected' if not ledger_verify(altered) else 'FAILED') if rows else 'No blocks yet')

# Role-specific visual presentation for the existing Flask portal.
# No changes to authentication, OTP, consent, encryption or blockchain logic.
from html import escape as _portal_escape
from flask import Response as _PortalResponse
import base64 as _portal_base64

_PORTAL_BACKDROP = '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'
_PORTAL_IMAGE_TYPE = 'image/webp'

@app.route('/portal-visual')
def portal_visual():
    return _PortalResponse(_portal_base64.b64decode(_PORTAL_BACKDROP), mimetype=_PORTAL_IMAGE_TYPE)

# Endpoint -> (page title, backdrop, role, feature description, back route, wide layout)
_PORTAL_THEMES = {
    'hospital_login': ('Hospital Login','hospital','Hospital portal','Manage patient registration, encrypted reports and authorized sharing.','/',False),
    'register_hospital': ('Hospital Registration','hospital','Hospital portal','Register your institution in the connected healthcare research system.','/',False),
    'patient_login': ('Patient Login','patient','Patient portal','Your medical records and hospital access decisions in one place.','/',False),
    'patient_signup': ('Patient Sign Up','patient','Patient portal','Create a fictional patient account for hospital approval.','/patient-login',False),
    'hospital_patient_signups': ('Patient Signup Requests','hospital','Hospital portal','Review pending fictional patient signup requests.','/hospital-dashboard',True),
    'admin_login': ('Administrator Login','admin','Administration','Review registered hospitals and monitor research audit activity.','/',False),
    'register_patient': ('Patient Registration','patient','Patient registration','Create a fictional research patient record and obtain a Patient ID.','/hospital-dashboard',False),
    'verify_registration_otp': ('Verify Mobile Number','patient','Mobile verification','Confirm the authorized test phone before creating the patient record.','/register-patient',False),
    'patient_forgot_password': ('Forgot Password','patient','Patient portal','Choose a password recovery method.','/patient-login',False),
    'hospital_patient_recovery': ('Patient Password Recovery','hospital','Hospital portal','Request approval for a patient account reset.','/hospital-dashboard',True),
    'admin_patient_recovery': ('Patient Recovery Approvals','admin','Administration','Review hospital-assisted recovery requests.','/admin-dashboard',True),
    'patient_hospital_recovery': ('Recover Password via Hospital','patient','Patient portal','Reset your password with an approved one-time recovery code.','/patient-login',False),
    'patient_verify_reset_otp': ('Verify Reset OTP','patient','Mobile verification','Verify the one-time recovery code.','/patient-forgot-password',False),
    'patient_reset_password': ('Reset Password','patient','Patient portal','Choose a new password after completing mobile verification.','/patient-login',False),
    'patient_activate': ('Activate Patient Account','patient','Patient portal','Set up your password at the original registering hospital.','/',False),
    'patient_enrollment': ('Enroll Patient Login','patient','Patient enrollment','Help a registered patient set their own initial password.','/hospital-dashboard',False),
    'patient_mobile': ('Add Mobile Number','patient','Patient portal','Add a mobile number to an existing demonstration account.','/patient-dashboard',False),
    'upload_report': ('Medical Report Upload','security','Medical records','Encrypt and store fictional medical reports.','/hospital-dashboard',False),
    'sharing': ('Inter-Hospital Sharing','hospital','Hospital connectivity','Request access and review patient-controlled sharing decisions.','/hospital-dashboard',True),
    'sepolia_demo': ('Ethereum Sepolia','security','Blockchain research','Explore the isolated test-network demonstration.','/',True),
    'hospital_dashboard': ('Hospital Dashboard','hospital','Hospital portal','Register patients and manage medical reports.','/',True),
    'patient_dashboard': ('Patient Dashboard','patient','Patient portal','Review records and manage access requests.','/',True),
    'view_patients': ('Registered Patients','hospital','Patient records','Review registered research patients.','/hospital-dashboard',True),
    'patient_id_message_review': ('Send Patient ID','patient','Patient messaging','Review and share a fictional Patient ID with the verified test recipient.','/view-patients',False),
    'view_reports': ('Medical Reports','security','Medical records','Review encrypted medical reports.','/hospital-dashboard',True),
    'verify_report': ('Report Integrity','security','Medical records','Verify report integrity.','/view-reports',False),
    'shared_reports': ('Shared Reports','security','Report sharing','Review reports authorized by patient consent.','/hospital-dashboard',True),
    'audit_ledger': ('Blockchain Audit Ledger','security','Research audit','Review the hash-linked audit history.','/hospital-dashboard',True),
}

_PORTAL_CSS = r'''
.patient-auth-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}.patient-auth-tabs a{display:inline-flex;align-items:center;justify-content:center;flex:1 1 auto;min-height:42px;padding:9px 12px;border:1px solid #c5d9df;border-radius:8px;text-decoration:none;background:#f5fafb;color:#075c60;font-weight:650}.patient-auth-tabs a[aria-current=page]{background:#086f72;color:white;border-color:#086f72}.patient-auth-tabs a:hover{outline:2px solid #86b8bb}
:root{color-scheme:light;--ink:#173047;--muted:#566b7d;--line:#d6e2ea;--surface:#fff;--accent:#086f72;--accent-dark:#075c60;--ring:#0b8e97}
*{box-sizing:border-box}body{margin:0;background:#edf3f6;color:var(--ink);font:15.5px/1.55 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}a{color:var(--accent-dark);font-weight:650;text-underline-offset:3px}a:hover{color:#093a42}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--ring);outline-offset:3px}.portal-top{min-height:72px;display:flex;align-items:center;justify-content:space-between;gap:20px;padding:14px clamp(18px,5vw,76px);background:#fff;border-bottom:1px solid var(--line)}.portal-brand{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink);font-weight:750;line-height:1.2;font-size:16px}.brand-mark{height:38px;width:38px;display:grid;place-items:center;border-radius:10px;background:#08777c;color:white;font-size:27px;font-weight:400;flex:none}.portal-nav{white-space:nowrap;font-size:14px}.portal-layout{max-width:1380px;margin:32px auto;min-height:calc(100vh - 156px);display:grid;grid-template-columns:minmax(290px,43%) minmax(0,1fr);gap:0;box-shadow:0 15px 54px #18394c16;background:white;border-radius:22px;overflow:hidden;width:calc(100% - 64px)}.portal-visual{min-height:550px;position:relative;isolation:isolate;display:flex;align-items:flex-end;padding:clamp(24px,4vw,52px);overflow:hidden;color:white;background:#153e54}.portal-visual::before{content:"";position:absolute;inset:0;z-index:-2;background-image:url('/portal-visual');background-size:200% 200%;background-repeat:no-repeat;background-position:0 0}.portal-visual::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(7,27,46,.10) 0%,rgba(6,39,57,.28) 38%,rgba(6,27,43,.96) 100%)}.patient .portal-visual::before{background-position:100% 0}.admin .portal-visual::before{background-position:0 100%}.security .portal-visual::before{background-position:100% 100%}.patient{--accent:#167a72;--accent-dark:#12675f;--ring:#168d83}.admin{--accent:#244e82;--accent-dark:#183b67;--ring:#2c6da0}.security{--accent:#235b82;--accent-dark:#164568;--ring:#2979aa}.visual-text{max-width:400px}.visual-text h2{font-size:clamp(27px,3.4vw,44px);line-height:1.07;letter-spacing:-.8px;margin:0 0 14px;font-weight:750}.visual-text p{margin:0;font-size:17px;color:#e0f0f4;max-width:32ch}.portal-main{display:flex;align-items:center;justify-content:center;padding:clamp(26px,5vw,68px);min-width:0}.form-panel{width:100%;max-width:460px;overflow-wrap:anywhere}.form-panel h1{font-size:clamp(27px,3vw,36px);line-height:1.13;letter-spacing:-.7px;margin:0 0 12px;font-weight:760}.form-panel h2{font-size:21px;line-height:1.3;letter-spacing:-.2px;margin:26px 0 12px}.form-panel p{margin:12px 0}.intro,.form-panel h1+p{color:var(--muted);margin-bottom:24px}.form-panel form{display:grid;gap:16px;margin:22px 0;min-width:0}.form-panel label{display:block;font-size:14px;font-weight:650;color:var(--ink);min-width:0}.form-panel label small{display:block;font-size:12.5px;color:var(--muted);font-weight:400;margin-top:5px}.form-panel input:not([type=hidden]):not([type=checkbox]):not([type=radio]),.form-panel select,.form-panel textarea{width:100%;max-width:100%;min-width:0;display:block;border:1px solid #b9cbd6;border-radius:9px;background:#fff;color:var(--ink);font:inherit;padding:12px 13px;min-height:47px;margin-top:7px}.form-panel input:focus,.form-panel select:focus{border-color:var(--ring)}.form-panel input[type=checkbox],.form-panel input[type=radio]{accent-color:var(--accent);width:17px;height:17px;vertical-align:middle;margin:0 7px 0 0}.form-panel input[type=file]{background:#f3f7fa!important;padding:14px 12px!important;border:1px dashed #9eb9c8!important}.form-panel input[type=file]::file-selector-button{background:#e3eff2;border:0;color:var(--ink);border-radius:6px;padding:8px 10px;margin-right:10px;font-weight:650;cursor:pointer}.form-panel button{border:0;background:var(--accent);border-radius:9px;padding:13px 18px;color:white;font:inherit;font-weight:700;cursor:pointer;min-height:46px;transition:background .15s}.form-panel button:hover{background:var(--accent-dark)}.form-panel button[value=Rejected],.form-panel button[value=Revoked],.form-panel button[value=Inactive]{background:#8c3437}.form-panel form>button:only-of-type{width:100%}.form-panel form>p{margin:0}.form-panel .field-grid{display:grid;gap:16px}.field-pair{display:grid;grid-template-columns:1fr 1fr;gap:14px}.form-panel .otp-input{letter-spacing:6px;font-size:22px!important;font-weight:700;text-align:center}.form-panel .form-footer{border-top:1px solid var(--line);padding-top:18px;margin-top:24px;font-size:14px}.form-panel pre{white-space:pre-wrap;background:#f1f5f9;border-radius:10px;padding:16px;overflow-wrap:anywhere}.form-panel table{width:100%;border-collapse:collapse;border:1px solid var(--line);font-size:14px;display:block;overflow-x:auto}.form-panel th,.form-panel td{border:0;border-bottom:1px solid var(--line);padding:11px 13px;text-align:left;vertical-align:top}.form-panel th{background:#e8f0f5;white-space:nowrap}.form-panel .research-note{margin:28px 0 0;padding:12px 14px;background:#f1f6f7;border-left:3px solid var(--accent);font-size:12.5px;color:var(--muted)}.portal-layout.wide{grid-template-columns:minmax(230px,30%) minmax(0,1fr)}.wide .portal-main{align-items:flex-start;padding:40px clamp(25px,4vw,54px)}.wide .form-panel{max-width:none}.wide .portal-visual{min-height:500px}.wide .form-panel form{max-width:630px}.portal-error{border-left:4px solid #a33c42;background:#fff4f2;padding:16px;color:#783137;border-radius:6px}.portal-error p{margin:0}.back-link{display:inline-block;margin-top:16px}.form-panel #args label{margin-bottom:10px}.form-panel #args br{display:none}.form-panel [hidden]{display:none!important}
@supports (width: 1cqw){.portal-visual{container-type:size}.portal-visual::before{inset:auto;left:50%;top:50%;width:max(100cqw,100cqh);height:max(100cqw,100cqh);transform:translate(-50%,-50%)}}
@media(max-width:800px){.portal-top{padding:12px 18px}.portal-brand{font-size:14px}.portal-layout,.portal-layout.wide{width:calc(100% - 28px);margin:14px auto 24px;border-radius:15px;grid-template-columns:1fr;min-height:unset}.portal-visual,.wide .portal-visual{min-height:200px;max-height:230px;padding:25px}.visual-text h2{font-size:30px;margin-bottom:8px}.visual-text p{font-size:14px;max-width:45ch}.portal-main,.wide .portal-main{padding:28px 22px 35px}.form-panel{max-width:560px}.portal-visual::after{background:linear-gradient(90deg,rgba(6,27,43,.88),rgba(6,27,43,.45))}.field-pair{grid-template-columns:1fr 1fr}}
@media(max-width:360px){.portal-brand{font-size:12px}.portal-nav{font-size:12px}.portal-main,.wide .portal-main{padding:23px 16px}.field-pair{grid-template-columns:1fr}}
'''

# Hospital tools share a compact workspace instead of the oversized login-page layout.
_HOSPITAL_NAV_GROUPS = (
    ('Patient Management',(
        ('register_patient','Register Patient','/register-patient',('verify_registration_otp',)),
        ('view_patients','View Patients','/view-patients',('patient_id_message_review',)),
        ('hospital_patient_signups','Patient Signup Requests','/hospital-patient-signups',()),
        ('patient_enrollment','Enroll Patient Login','/patient-enrollment',()),
        ('hospital_patient_recovery','Patient Password Recovery','/hospital-patient-recovery',()),
    )),
    ('Medical Reports',(
        ('upload_report','Upload Report','/upload-report',()),
        ('view_reports','View Reports','/view-reports',('verify_report',)),
    )),
    ('Inter-Hospital',(
        ('sharing','Access Requests','/sharing',()),
        ('shared_reports','Shared Reports','/shared-reports',()),
    )),
    ('Blockchain',(
        ('audit_ledger','Audit Ledger','/audit-ledger',()),
        ('sepolia_demo','Sepolia Demo','/sepolia',()),
    )),
)
_HOSPITAL_WORKSPACE_ENDPOINTS = frozenset(
    e for _,items in _HOSPITAL_NAV_GROUPS for key,_,_,aliases in items for e in (key,*aliases)
)
_HOSPITAL_WORKSPACE_CSS = r'''
body.hospital-workspace{--ink:#183247;--muted:#577084;--line:#dce6ec;--accent:#087b78;--accent-dark:#086663;background:#edf3f6}
.ws-header{background:white;border-bottom:1px solid #dce6ec}
.ws-header-inner{max-width:1480px;min-height:68px;margin:auto;padding:12px 26px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.ws-top-actions{display:flex;align-items:center;gap:13px;font-size:14px}
.ws-top-actions form{margin:0}
.ws-logout{background:white;color:#375165;border:1px solid #cbdbe4;border-radius:8px;padding:9px 14px;font:inherit;font-weight:650;cursor:pointer}
.ws-logout:hover{background:#e8f2f5}
.ws-layout{max-width:1480px;margin:0 auto;display:grid;grid-template-columns:220px minmax(0,1fr);gap:21px;padding:21px 26px 30px;align-items:start}
.ws-sidebar{padding:13px 10px;background:#fff;border:1px solid #dce6ec;border-radius:14px;box-shadow:0 3px 12px #18394c08}
.ws-sidebar h2{font-size:11px;text-transform:uppercase;letter-spacing:.45px;color:#63788a;line-height:1.3;margin:17px 11px 6px;font-weight:730}
.ws-sidebar a{display:block;padding:9px 11px;margin:2px 0;text-decoration:none;font-size:13px;border-radius:8px;line-height:1.35;color:#38546a;font-weight:600}
.ws-sidebar a:hover{background:#eff6f6;color:#096c6c}
.ws-sidebar a[aria-current=page]{background:#dff1f0;color:#075e60;font-weight:750;box-shadow:inset 3px 0 #087b78}
.ws-sidebar .ws-home{background:#133f52;color:white;font-weight:700;margin:0 0 8px;padding:12px}
.ws-sidebar .ws-home:hover{background:#21596d;color:#fff}
.ws-surface{background:#fff;border:1px solid #dce6ec;border-radius:15px;box-shadow:0 4px 18px #18394c0a;min-width:0;padding:clamp(20px,3vw,34px)}
.ws-surface>.form-panel{max-width:none;margin:0;width:100%}
.ws-surface.ws-narrow>.form-panel{max-width:690px}
.ws-surface .form-panel h1{font-size:clamp(25px,2.7vw,34px);letter-spacing:-.65px;line-height:1.15;margin:0 0 10px}
.ws-surface .form-panel h2{font-size:18px;letter-spacing:-.2px;margin:18px 0 10px}
.ws-surface .form-panel>form{max-width:720px}
.ws-surface .form-panel table{border:1px solid #dce6ec;border-radius:9px;font-size:13px}
.ws-surface th{background:#edf5f7}
.ws-intro{color:#577084;margin:0 0 18px!important}
.ws-card{border:1px solid #dce6ec;border-radius:12px;padding:16px;margin:15px 0;background:#fff;box-shadow:0 2px 10px #163d4e06;min-width:0}
.ws-card h2{margin:0 0 12px!important;color:#173a4e}
.ws-section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 12px}
.ws-section-head h2{margin:0!important}
.ws-section-head>span{color:#4f6778;font-size:13px;background:#edf3f6;border-radius:7px;padding:3px 8px;font-weight:650}
.ws-request-grid{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:16px}
.ws-request-grid>.ws-card{margin:0}
.ws-table-wrap{overflow-x:auto;max-width:100%;border:1px solid #e0e8ee;border-radius:9px}
.ws-table-wrap table{display:table!important;width:100%;border:0!important;border-radius:0!important;min-width:240px;overflow:visible}
.ws-table-wrap th,.ws-table-wrap td{padding:11px 10px;overflow-wrap:anywhere}
.ws-table-wrap tr:last-child td{border-bottom:0}
.ws-table-wrap tbody tr:nth-child(even){background:#f7fafb}
.ws-status{display:inline-block;white-space:nowrap;color:#47617a;background:#edf2f7;font-size:12px;font-weight:700;border-radius:6px;padding:4px 8px}
.ws-status.pending,.ws-status.requested{background:#fff1d8;color:#945500}.ws-status.approved{background:#e2f4e9;color:#206a42}.ws-status.revoked,.ws-status.rejected{background:#fbe8e8;color:#963b3b}
.ws-empty{font-size:13px;color:#577084;padding:13px!important;background:#f7fafb}
.ws-card .ws-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:end;margin:0}
.ws-card .ws-search button{width:auto;white-space:nowrap;min-height:47px;padding:10px 18px}
.ws-found{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-top:15px;padding:13px;background:#ecf7f4;border:1px solid #cde6dc;border-radius:9px}
.ws-found p{margin:4px 0 0!important;font-size:13px;color:#42695c}
.ws-found form{margin:0!important;flex:none}
.ws-found button{min-height:40px;padding:9px 13px}
.ws-page-actions,.ws-row-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.ws-page-actions{margin:16px 0 0}
.ws-primary-link,.ws-row-actions a{display:inline-block;padding:9px 12px;background:#edf6f6;border:1px solid #d2e6e5;border-radius:8px;text-decoration:none;color:#086663;font-weight:650;font-size:13px}
.ws-primary-link{background:#087b78;color:white;border-color:#087b78}
.ws-primary-link:hover{background:#086663;color:white}
.ws-surface .research-note{margin-top:22px}
@media(max-width:1100px){.ws-request-grid{grid-template-columns:1fr}.ws-layout{grid-template-columns:190px minmax(0,1fr);gap:14px;padding:17px 18px 24px}}
@media(max-width:720px){.ws-header-inner{padding:10px 14px;min-height:58px}.ws-top-actions{gap:5px;font-size:12px}.ws-top-actions>a:first-child{display:none}.ws-logout{padding:8px 10px}.ws-layout{display:block;padding:13px 12px 24px}.ws-sidebar{display:flex;align-items:center;gap:8px;overflow-x:auto;padding:9px;margin-bottom:13px;white-space:nowrap}.ws-sidebar h2{display:none}.ws-sidebar a{flex:none;margin:0;padding:8px 10px}.ws-sidebar .ws-home{margin:0;padding:8px 10px}.ws-surface{padding:19px 15px}.ws-card{padding:12px}.ws-card .ws-search{grid-template-columns:1fr;gap:8px}.ws-card .ws-search button{width:100%}.ws-found{align-items:stretch;flex-direction:column}.ws-found form{width:100%}}
'''

def hospital_workspace_html(title,body,wide,endpoint):
    nav = ['<a class="ws-home" href="/hospital-dashboard">‹ Hospital Dashboard</a>']
    for label,items in _HOSPITAL_NAV_GROUPS:
        nav.append('<h2>'+_portal_escape(label)+'</h2>')
        for key,name,path,aliases in items:
            current = ' aria-current="page"' if endpoint in (key,*aliases) else ''
            nav.append('<a href="'+_portal_escape(path,quote=True)+'"'+current+'>'+_portal_escape(name)+'</a>')
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>'''+_portal_escape(title)+''' | Blockchain Healthcare Research</title>
    <style>'''+_PORTAL_CSS+_HOSPITAL_WORKSPACE_CSS+'''</style></head><body class="hospital-workspace">
    <header class="ws-header"><div class="ws-header-inner">
    <a class="portal-brand" href="/hospital-dashboard"><span class="brand-mark" aria-hidden="true">+</span><span>Blockchain Healthcare<br>Research System</span></a>
    <nav class="ws-top-actions" aria-label="Account navigation"><a href="/hospital-dashboard">Dashboard</a><form method="post" action="/hospital-logout"><button class="ws-logout">Log out</button></form></nav>
    </div></header><div class="ws-layout"><nav class="ws-sidebar" aria-label="Hospital menu">'''+''.join(nav)+'''</nav>
    <main class="ws-surface'''+('' if wide else ' ws-narrow')+'''"><div class="form-panel">'''+body+'''
    <p class="research-note">Research prototype — fictional patient data only.</p></div></main></div></body></html>'''


@app.after_request
def apply_portal_theme(response):
    theme = _PORTAL_THEMES.get(request.endpoint)
    # Only known HTML forms/pages. Never alter redirects, files, JSON or existing complete HTML documents.
    if not theme or response.mimetype != 'text/html' or response.is_streamed or response.direct_passthrough:
        return response
    if not (200 <= response.status_code < 300 or 400 <= response.status_code < 500):
        return response
    body = response.get_data(as_text=True)
    if body.lstrip().lower().startswith(('<!doctype','<html')):
        return response
    title, backdrop, role, description, back, wide = theme
    # Plain text errors are escaped, but successful Jinja-rendered forms are kept exactly as rendered.
    if response.status_code >= 400 and '<' not in body:
        body = '<h1>'+_portal_escape(title)+'</h1><div class="portal-error" role="alert"><p>'+_portal_escape(body)+'</p></div><a class="back-link" href="'+_portal_escape(request.path,quote=True)+'">Try again</a>'
    if 'hospital_id' in session and request.endpoint in _HOSPITAL_WORKSPACE_ENDPOINTS:
        response.set_data(hospital_workspace_html(title,body,wide,request.endpoint))
        return response
    layout = 'portal-layout wide' if wide else 'portal-layout'
    response.set_data('''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+_portal_escape(title)+''' | Blockchain Healthcare Research</title><style>'''+_PORTAL_CSS+'''</style></head><body class="'''+backdrop+'''">
<header class="portal-top"><a class="portal-brand" href="/"><span class="brand-mark" aria-hidden="true">+</span><span>Blockchain Healthcare<br>Research System</span></a><a class="portal-nav" href="'''+_portal_escape(back,quote=True)+'''">'''+('Home' if back=='/' else 'Back')+'''</a></header>
<div class="'''+layout+'''"><aside class="portal-visual" aria-label="'''+_portal_escape(role,quote=True)+'''"><div class="visual-text"><h2>'''+_portal_escape(role)+'''</h2><p>'''+_portal_escape(description)+'''</p></div></aside><main class="portal-main"><div class="form-panel">'''+body+'''<p class="research-note">Research prototype — fictional patient data only.</p></div></main></div></body></html>''')
    return response
