import sqlite3, hashlib, secrets
from datetime import date, datetime, timedelta
from urllib.parse import quote
from io import BytesIO
import pandas as pd
import qrcode
import streamlit as st

DB="gym_admin.db"
def conn():
    c=sqlite3.connect(DB,check_same_thread=False); c.row_factory=sqlite3.Row; return c
def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY,code TEXT UNIQUE,name TEXT NOT NULL,phone TEXT,email TEXT,plan TEXT,start TEXT,end TEXT,fee REAL,status TEXT DEFAULT 'Active');
        CREATE TABLE IF NOT EXISTS trainers(id INTEGER PRIMARY KEY,name TEXT,phone TEXT,specialty TEXT,salary REAL,status TEXT DEFAULT 'Active');
        CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,member_id INTEGER,amount REAL,paid_on TEXT,method TEXT,note TEXT);
        CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY,member_id INTEGER,code TEXT,name TEXT,day TEXT,at TEXT,UNIQUE(member_id,day));
        CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,member_id INTEGER,kind TEXT,title TEXT,details TEXT,trainer_id INTEGER,created TEXT);
        CREATE TABLE IF NOT EXISTS pt(id INTEGER PRIMARY KEY,member_id INTEGER,trainer_id INTEGER,sessions INTEGER,rate REAL,start TEXT,status TEXT DEFAULT 'Active');
        CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,day TEXT,category TEXT,description TEXT,amount REAL,vendor TEXT);
        CREATE TABLE IF NOT EXISTS salaries(id INTEGER PRIMARY KEY,trainer_id INTEGER,month TEXT,amount REAL,paid_on TEXT,method TEXT);
        """)
        if not c.execute("SELECT 1 FROM users WHERE username='admin'").fetchone():
            c.execute("INSERT INTO users VALUES(?,?)",("admin",hashlib.sha256(b"admin123").hexdigest()))
def sql(q,p=()):
    with conn() as c: return pd.read_sql_query(q,c,params=p)
def write(q,p=()):
    with conn() as c: c.execute(q,p); c.commit()
def wa(phone,msg):
    n=''.join(x for x in str(phone or '') if x.isdigit())
    if len(n)==10:n='91'+n
    return 'https://wa.me/'+n+'?text='+quote(msg) if n else ''
def qr(value):
    b=BytesIO(); qrcode.make(value).save(b,format='PNG'); return b.getvalue()
init()
st.set_page_config(page_title="FitCore Gym Admin",page_icon="🏋️",layout="wide")
st.title("🏋️ FITCORE | Gym Administration Pro")
st.caption("Members • Trainers • QR Attendance • Plans • Renewals • WhatsApp • Finance")
if "auth" not in st.session_state: st.session_state.auth=False
if not st.session_state.auth:
    st.subheader("Administrator login")
    st.info("Demo credentials: admin / admin123. Change the password after login.")
    with st.form("login"):
        u=st.text_input("Username","admin"); p=st.text_input("Password",type="password")
        go=st.form_submit_button("Sign in",type="primary")
    if go:
        x=sql("SELECT password FROM users WHERE username=?",(u,))
        if not x.empty and x.iloc[0,0]==hashlib.sha256(p.encode()).hexdigest():
            st.session_state.auth=True; st.rerun()
        st.error("Invalid login")
    st.stop()
with st.sidebar:
    st.header("Modules")
    page=st.radio("Navigate",["Dashboard","Members","Trainers","QR Attendance","Diet & Workout","Personal Training","Renewal Reminders","WhatsApp Reminders","Expenses","Salary Management","Reports","Settings"])
    if st.button("Sign out"): st.session_state.auth=False; st.rerun()

if page=="Dashboard":
    m=sql("SELECT * FROM members"); t=sql("SELECT * FROM trainers WHERE status='Active'")
    p=sql("SELECT * FROM payments"); e=sql("SELECT * FROM expenses"); a=sql("SELECT * FROM attendance WHERE day=?",(str(date.today()),))
    k=st.columns(5)
    for c,label,val in zip(k,["Members","Active members","Trainers","Today's check-ins","Net cashflow"],[len(m),int((m.status=="Active").sum()) if len(m) else 0,len(t),len(a),f"₹{(p.amount.sum() if len(p) else 0)-(e.amount.sum() if len(e) else 0):,.0f}"]): c.metric(label,val)
    st.subheader("Renewals due in 7 days")
    if len(m):
        m["expiry"]=pd.to_datetime(m.end,errors="coerce")
        st.dataframe(m[(m.expiry.dt.date>=date.today())&(m.expiry.dt.date<=date.today()+timedelta(days=7))][["code","name","phone","plan","end"]],use_container_width=True,hide_index=True)
    st.subheader("Latest members"); st.dataframe(m.tail(8),use_container_width=True,hide_index=True)

elif page=="Members":
    st.subheader("Member registration")
    with st.form("new_member",clear_on_submit=True):
        a,b,c=st.columns(3); name=a.text_input("Full name *"); phone=b.text_input("Phone (include country code)"); email=c.text_input("Email")
        a,b,c=st.columns(3); plan=a.selectbox("Membership plan",["Monthly","Quarterly","Half-yearly","Yearly"]); start=b.date_input("Start date",date.today()); fee=c.number_input("Fee ₹",min_value=0.0,step=500.0)
        days={"Monthly":30,"Quarterly":90,"Half-yearly":180,"Yearly":365}[plan]; end=st.date_input("Expiry date",start+timedelta(days=days))
        if st.form_submit_button("Add member",type="primary"):
            if not name.strip(): st.error("Name required")
            else:
                code="FC"+secrets.token_hex(3).upper()
                write("INSERT INTO members(code,name,phone,email,plan,start,end,fee) VALUES(?,?,?,?,?,?,?,?)",(code,name,phone,email,plan,str(start),str(end),fee))
                st.success("Member added: "+code)
    m=sql("SELECT * FROM members ORDER BY id DESC"); term=st.text_input("Search name / code / phone")
    if term and len(m): m=m[m.apply(lambda r:term.lower() in str(r.name).lower() or term.lower() in str(r.code).lower() or term in str(r.phone),axis=1)]
    st.dataframe(m,use_container_width=True,hide_index=True)
    if len(m):
        st.download_button("Export members CSV",m.to_csv(index=False).encode(),"members.csv","text/csv")
        chosen=st.selectbox("Member to update",m.id.tolist()); status=st.selectbox("Status",["Active","Inactive","On hold"])
        if st.button("Update member status"): write("UPDATE members SET status=? WHERE id=?",(status,int(chosen))); st.success("Updated")
        with st.form("payment"):
            amount=st.number_input("Payment amount ₹",min_value=1.0); paid=st.date_input("Payment date",date.today()); method=st.selectbox("Payment method",["UPI","Cash","Card","Bank transfer"]); note=st.text_input("Receipt note")
            if st.form_submit_button("Record payment"):
                write("INSERT INTO payments(member_id,amount,paid_on,method,note) VALUES(?,?,?,?,?)",(int(chosen),amount,str(paid),method,note)); st.success("Payment saved")

elif page=="Trainers":
    st.subheader("Trainer management")
    with st.form("trainer"):
        a,b=st.columns(2); name=a.text_input("Trainer name"); phone=b.text_input("Phone")
        a,b,c=st.columns(3); specialty=a.text_input("Specialty"); salary=b.number_input("Monthly salary ₹",min_value=0.0); joined=c.date_input("Joining date",date.today())
        if st.form_submit_button("Add trainer"):
            if name.strip(): write("INSERT INTO trainers(name,phone,specialty,salary) VALUES(?,?,?,?)",(name,phone,specialty,salary)); st.success("Trainer added")
    t=sql("SELECT * FROM trainers"); st.dataframe(t,use_container_width=True,hide_index=True)
    if len(t):
        tid=st.selectbox("Trainer ID",t.id.tolist()); status=st.selectbox("Trainer status",["Active","Inactive"])
        if st.button("Update trainer"): write("UPDATE trainers SET status=? WHERE id=?",(status,int(tid))); st.success("Updated")

elif page=="QR Attendance":
    m=sql("SELECT * FROM members WHERE status='Active'")
    if not len(m): st.info("Add active members first")
    else:
        opts={f"{r.code} — {r['name']}":r for _,r in m.iterrows()}; selected=st.selectbox("Member QR",list(opts)); r=opts[selected]
        val="FITCORE:"+r.code; st.image(qr(val),width=180); st.download_button("Download QR",qr(val),r.code+".png","image/png")
        st.caption("Scan using a QR scanner and paste the decoded value below.")
        raw=st.text_input("Scanned QR value")
        if st.button("Check in",type="primary"):
            code=raw.replace("FITCORE:","").strip(); found=sql("SELECT * FROM members WHERE code=? AND status='Active'",(code,))
            if not len(found): st.error("Invalid or inactive member QR")
            else:
                x=found.iloc[0]
                try:
                    write("INSERT INTO attendance(member_id,code,name,day,at) VALUES(?,?,?,?,?)",(int(x.id),x.code,x["name"],str(date.today()),datetime.now().strftime("%H:%M:%S")))
                    st.success("Attendance marked: "+x["name"])
                except sqlite3.IntegrityError: st.warning("Already checked in today")
    st.subheader("Today's attendance"); st.dataframe(sql("SELECT * FROM attendance WHERE day=? ORDER BY at DESC",(str(date.today()),)),use_container_width=True,hide_index=True)

elif page=="Diet & Workout":
    m=sql("SELECT id,name,code FROM members WHERE status='Active'"); t=sql("SELECT id,name FROM trainers WHERE status='Active'")
    if len(m):
        mm={f"{r['name']} ({r.code})":int(r.id) for _,r in m.iterrows()}; tt={"Unassigned":None}; tt.update({r["name"]:int(r.id) for _,r in t.iterrows()})
        with st.form("plan"):
            member=st.selectbox("Member",list(mm)); kind=st.selectbox("Type",["Diet","Workout","Combined"]); title=st.text_input("Plan title"); trainer=st.selectbox("Trainer",list(tt)); details=st.text_area("Plan details")
            if st.form_submit_button("Save plan"):
                write("INSERT INTO plans(member_id,kind,title,details,trainer_id,created) VALUES(?,?,?,?,?,?)",(mm[member],kind,title,details,tt[trainer],str(date.today()))); st.success("Plan saved")
    st.dataframe(sql("SELECT p.*,m.name member,t.name trainer FROM plans p LEFT JOIN members m ON m.id=p.member_id LEFT JOIN trainers t ON t.id=p.trainer_id ORDER BY p.id DESC"),use_container_width=True,hide_index=True)

elif page=="Personal Training":
    m=sql("SELECT id,name FROM members WHERE status='Active'"); t=sql("SELECT id,name FROM trainers WHERE status='Active'")
    if len(m) and len(t):
        mm={r["name"]:int(r.id) for _,r in m.iterrows()}; tt={r["name"]:int(r.id) for _,r in t.iterrows()}
        with st.form("pt"):
            member=st.selectbox("Member",list(mm)); trainer=st.selectbox("Trainer",list(tt)); sessions=st.number_input("Sessions",1,200,12); rate=st.number_input("Rate per session ₹",min_value=0.0); start=st.date_input("Start",date.today())
            if st.form_submit_button("Create PT package"): write("INSERT INTO pt(member_id,trainer_id,sessions,rate,start) VALUES(?,?,?,?,?)",(mm[member],tt[trainer],sessions,rate,str(start))); st.success("PT package saved")
    st.dataframe(sql("SELECT pt.*,m.name member,t.name trainer FROM pt LEFT JOIN members m ON m.id=pt.member_id LEFT JOIN trainers t ON t.id=pt.trainer_id"),use_container_width=True,hide_index=True)

elif page=="Renewal Reminders":
    m=sql("SELECT * FROM members WHERE status='Active'")
    if len(m):
        m["expiry"]=pd.to_datetime(m.end,errors="coerce"); m["days_left"]=(m.expiry-pd.Timestamp(date.today())).dt.days
        due=m[m.days_left<=30].sort_values("days_left")
        st.caption("Expired memberships and memberships expiring within 30 days")
        st.dataframe(due[["code","name","phone","plan","end","days_left"]],use_container_width=True,hide_index=True)
        if len(due):
            r=due.iloc[st.selectbox("Choose member",range(len(due)),format_func=lambda i:due.iloc[i]["name"]+" — "+str(due.iloc[i].days_left)+" days")]
            link=wa(r.phone,f"Hi {r['name']}, your gym membership ends on {r.end}. Please contact us to renew.")
            if link: st.link_button("Open WhatsApp renewal reminder",link)

elif page=="WhatsApp Reminders":
    m=sql("SELECT * FROM members WHERE status='Active'")
    if len(m):
        opts={r["name"]+" — "+str(r.phone):r for _,r in m.iterrows()}; r=opts[st.selectbox("Member",list(opts))]
        msg=st.text_area("Message",f"Hi {r['name']}, greetings from our gym. Your membership expires on {r.end}. Contact us for renewal.")
        link=wa(r.phone,msg)
        if link: st.link_button("Open WhatsApp",link)
        st.caption("This opens a pre-filled chat; staff must review and press Send. Automated messaging needs official WhatsApp Business API and member opt-in.")

elif page=="Expenses":
    with st.form("expense"):
        a,b=st.columns(2); day=a.date_input("Date",date.today()); cat=b.selectbox("Category",["Rent","Electricity","Water","Equipment","Maintenance","Marketing","Cleaning","Other"])
        desc=st.text_input("Description"); a,b=st.columns(2); amount=a.number_input("Amount ₹",min_value=0.0); vendor=b.text_input("Paid to / vendor")
        if st.form_submit_button("Save expense") and amount>0: write("INSERT INTO expenses(day,category,description,amount,vendor) VALUES(?,?,?,?,?)",(str(day),cat,desc,amount,vendor)); st.success("Expense saved")
    e=sql("SELECT * FROM expenses ORDER BY day DESC"); st.dataframe(e,use_container_width=True,hide_index=True); st.metric("Total expenses",f"₹{e.amount.sum() if len(e) else 0:,.2f}")

elif page=="Salary Management":
    t=sql("SELECT * FROM trainers")
    if len(t):
        with st.form("salary"):
            tid=st.selectbox("Trainer",t.id.tolist(),format_func=lambda i:t[t.id==i].iloc[0]["name"]); month=st.text_input("Salary month YYYY-MM",date.today().strftime("%Y-%m")); amount=st.number_input("Amount paid ₹",min_value=0.0); paid=st.date_input("Paid date",date.today()); method=st.selectbox("Method",["Bank transfer","UPI","Cash"])
            if st.form_submit_button("Record salary"): write("INSERT INTO salaries(trainer_id,month,amount,paid_on,method) VALUES(?,?,?,?,?)",(int(tid),month,amount,str(paid),method)); st.success("Salary recorded")
    s=sql("SELECT s.*,t.name trainer FROM salaries s LEFT JOIN trainers t ON t.id=s.trainer_id"); st.dataframe(s,use_container_width=True,hide_index=True)

elif page=="Reports":
    p=sql("SELECT * FROM payments"); e=sql("SELECT * FROM expenses"); s=sql("SELECT * FROM salaries")
    a,b,c=st.columns(3); a.metric("Membership collections",f"₹{p.amount.sum() if len(p) else 0:,.0f}"); b.metric("Expenses",f"₹{e.amount.sum() if len(e) else 0:,.0f}"); c.metric("Trainer salaries",f"₹{s.amount.sum() if len(s) else 0:,.0f}")
    if len(p): st.subheader("Collections by date"); st.line_chart(p.groupby("paid_on").amount.sum())
    if len(e): st.subheader("Expenses by category"); st.bar_chart(e.groupby("category").amount.sum())
    st.subheader("Attendance summary"); st.dataframe(sql("SELECT day,COUNT(*) check_ins FROM attendance GROUP BY day ORDER BY day DESC"),use_container_width=True,hide_index=True)

elif page=="Settings":
    st.warning("Demo uses a simple password hash. For public hosting use a hardened authentication setup and HTTPS.")
    with st.form("password"):
        old=st.text_input("Current password",type="password"); new=st.text_input("New password (10+ characters)",type="password")
        if st.form_submit_button("Change password"):
            x=sql("SELECT password FROM users WHERE username='admin'")
            if len(x) and x.iloc[0,0]==hashlib.sha256(old.encode()).hexdigest() and len(new)>=10:
                write("UPDATE users SET password=? WHERE username='admin'",(hashlib.sha256(new.encode()).hexdigest(),)); st.success("Password changed")
            else: st.error("Current password incorrect or new password too short")
