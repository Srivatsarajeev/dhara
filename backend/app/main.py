from __future__ import annotations

import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./dhara.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://") and "+psycopg" not in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()
if ENVIRONMENT == "production" and len(SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY must be at least 32 characters in production")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
auth_scheme = HTTPBearer(auto_error=False)

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), default="operator")
    mines: Mapped[list["Mine"]] = relationship(back_populates="owner")
class Mine(Base):
    __tablename__ = "mines"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    mine_type: Mapped[str] = mapped_column(String(80))
    location: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(50), default="Operational")
    production_tonnes: Mapped[float] = mapped_column(Float, default=0)
    workers: Mapped[int] = mapped_column(Integer, default=0)
    reporting_year: Mapped[str] = mapped_column(String(20))
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    owner: Mapped[User] = relationship(back_populates="mines")
    activities: Mapped[list["ActivityRecord"]] = relationship(back_populates="mine", cascade="all, delete-orphan")
class ActivityRecord(Base):
    __tablename__ = "activity_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    mine_id: Mapped[int] = mapped_column(ForeignKey("mines.id"), index=True)
    category: Mapped[str] = mapped_column(String(80))
    activity: Mapped[str] = mapped_column(String(120))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(40))
    factor: Mapped[float] = mapped_column(Float)
    factor_unit: Mapped[str] = mapped_column(String(60))
    source: Mapped[str] = mapped_column(String(255), default="Demonstration factor · configurable")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    mine: Mapped[Mine] = relationship(back_populates="activities")
class CarbonSink(Base):
    __tablename__ = "carbon_sinks"
    id: Mapped[int] = mapped_column(primary_key=True)
    mine_id: Mapped[int] = mapped_column(ForeignKey("mines.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    tonnes_co2e: Mapped[float] = mapped_column(Float)
class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    mine_id: Mapped[int] = mapped_column(ForeignKey("mines.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    reduction_percent: Mapped[float] = mapped_column(Float)
    cost_inr: Mapped[float] = mapped_column(Float)
    years: Mapped[float] = mapped_column(Float)
    feasibility_score: Mapped[float] = mapped_column(Float)
class EmissionFactor(Base):
    __tablename__ = "emission_factors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str] = mapped_column(String(40))
    value: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(255))
    is_demo: Mapped[bool] = mapped_column(default=True)
class Roadmap(Base):
    __tablename__ = "roadmaps"
    id: Mapped[int] = mapped_column(primary_key=True)
    mine_id: Mapped[int] = mapped_column(ForeignKey("mines.id"), index=True)
    scenario_id: Mapped[Optional[int]] = mapped_column(ForeignKey("scenarios.id"), nullable=True)
    target_year: Mapped[int] = mapped_column(Integer)
    target_reduction_percent: Mapped[float] = mapped_column(Float)
    milestones: Mapped[str] = mapped_column(String(2000))
class GeneratedReport(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    mine_id: Mapped[int] = mapped_column(ForeignKey("mines.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

class Credentials(BaseModel): email: str; password: str = Field(min_length=8); name: Optional[str] = None
class MineInput(BaseModel):
    name: str = Field(min_length=2); mine_type: str; location: str; status: str = "Operational"
    production_tonnes: float = Field(ge=0); workers: int = Field(ge=0); reporting_year: str
class ActivityInput(BaseModel):
    mine_id: int; category: str; activity: str; value: float = Field(ge=0); unit: str
    factor: float = Field(ge=0); factor_unit: str; source: str = "Demonstration factor · configurable"
class SinkInput(BaseModel): mine_id: int; name: str; tonnes_co2e: float = Field(ge=0)
class ScenarioInput(BaseModel):
    mine_id: int; name: str; reduction_percent: float = Field(ge=0, le=100); cost_inr: float = Field(ge=0); years: float = Field(gt=0); feasibility_score: float = Field(ge=0, le=100)
class FactorInput(BaseModel): name: str; category: str; unit: str; value: float = Field(ge=0); source: str; is_demo: bool = True
class RoadmapInput(BaseModel): mine_id: int; scenario_id: Optional[int] = None; target_year: int = Field(ge=2025, le=2100); target_reduction_percent: float = Field(ge=0,le=100); milestones: str = Field(min_length=3)

def db_session():
    db = SessionLocal()
    try: yield db
    finally: db.close()
def password_hash(password: str) -> str:
    salt = os.urandom(16); digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return base64.b64encode(salt + digest).decode()
def password_ok(password: str, stored: str) -> bool:
    raw = base64.b64decode(stored.encode()); return hmac.compare_digest(raw[16:], hashlib.pbkdf2_hmac("sha256", password.encode(), raw[:16], 310_000))
def token_for(user: User) -> str:
    expiry = int((datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)).timestamp())
    data = f"{user.id}:{user.role}:{expiry}"; signature = hmac.new(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{data}:{signature}".encode()).decode()
def current_user(credentials: HTTPAuthorizationCredentials = Depends(auth_scheme), db: Session = Depends(db_session)) -> User:
    if not credentials: raise HTTPException(status_code=401, detail="Authentication required")
    try:
        data, signature = base64.urlsafe_b64decode(credentials.credentials).decode().rsplit(":", 1)
        user_id, _, expiry = data.split(":")
        valid = hmac.compare_digest(signature, hmac.new(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest())
        if not valid or int(expiry) < int(datetime.now(timezone.utc).timestamp()): raise ValueError
    except Exception: raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.get(User, int(user_id))
    if not user: raise HTTPException(status_code=401, detail="Unknown user")
    return user
def mine_for_user(mine_id: int, user: User, db: Session) -> Mine:
    mine = db.get(Mine, mine_id)
    if not mine: raise HTTPException(status_code=404, detail="Mine not found")
    if mine.owner_id != user.id and user.role != "admin": raise HTTPException(status_code=403, detail="Mine access denied")
    return mine
def mine_data(m: Mine): return {"id":m.id,"name":m.name,"mine_type":m.mine_type,"location":m.location,"status":m.status,"production_tonnes":m.production_tonnes,"workers":m.workers,"reporting_year":m.reporting_year}
def require_admin(user: User):
    if user.role != "admin": raise HTTPException(status_code=403, detail="Administrator access required")
def pdf_bytes(title: str, body: str) -> bytes:
    safe = body.replace("(", "[").replace(")", "]").replace("\\", "/")[:1200]
    stream = f"BT /F1 18 Tf 54 760 Td ({title}) Tj /F1 10 Tf 0 -32 Td ({safe}) Tj ET"
    objects=["<< /Type /Catalog /Pages 2 0 R >>","<< /Type /Pages /Kids [3 0 R] /Count 1 >>","<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>","<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"]
    pdf="%PDF-1.4\n"; offsets=[0]
    for i,obj in enumerate(objects,1): offsets.append(len(pdf.encode()));pdf+=f"{i} 0 obj\n{obj}\nendobj\n"
    start=len(pdf.encode());pdf+=f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n"+"".join(f"{x:010d} 00000 n \n" for x in offsets[1:])+f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF"
    return pdf.encode()

app = FastAPI(title="DHARA API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
@app.get("/health")
def health(): return {"status":"ok","service":"dhara-api"}
@app.post("/auth/register", status_code=201)
def register(data: Credentials, db: Session = Depends(db_session)):
    if db.scalar(select(User).where(User.email == data.email.lower())): raise HTTPException(409, "Email already registered")
    user = User(email=data.email.lower(), name=data.name or data.email.split("@")[0], password_hash=password_hash(data.password)); db.add(user); db.commit(); db.refresh(user)
    return {"access_token":token_for(user),"token_type":"bearer","user":{"id":user.id,"email":user.email,"role":user.role}}
@app.post("/auth/login")
def login(data: Credentials, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not password_ok(data.password, user.password_hash): raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return {"access_token":token_for(user),"token_type":"bearer","user":{"id":user.id,"email":user.email,"role":user.role}}
@app.get("/mines")
def list_mines(user: User = Depends(current_user), db: Session = Depends(db_session)): return [mine_data(m) for m in db.scalars(select(Mine).where(Mine.owner_id == user.id)).all()]
@app.post("/mines", status_code=201)
def create_mine(data: MineInput, user: User = Depends(current_user), db: Session = Depends(db_session)):
    mine=Mine(**data.model_dump(),owner_id=user.id);db.add(mine);db.commit();db.refresh(mine);return mine_data(mine)
@app.get("/mines/{mine_id}")
def get_mine(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)): return mine_data(mine_for_user(mine_id,user,db))
@app.put("/mines/{mine_id}")
def update_mine(mine_id:int,data:MineInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine=mine_for_user(mine_id,user,db)
    for key,value in data.model_dump().items(): setattr(mine,key,value)
    db.commit();return mine_data(mine)
@app.post("/activities",status_code=201)
def add_activity(data:ActivityInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(data.mine_id,user,db);record=ActivityRecord(**data.model_dump());db.add(record);db.commit();db.refresh(record);return {"id":record.id,"emission_tco2e":record.value*record.factor/1000}
@app.get("/activities")
def activities(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(mine_id,user,db);return [{"id":x.id,"activity":x.activity,"value":x.value,"unit":x.unit,"factor":x.factor,"factor_unit":x.factor_unit,"source":x.source,"emission_tco2e":x.value*x.factor/1000} for x in db.scalars(select(ActivityRecord).where(ActivityRecord.mine_id==mine_id)).all()]
@app.get("/emissions/summary")
def emission_summary(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(mine_id,user,db);records=db.scalars(select(ActivityRecord).where(ActivityRecord.mine_id==mine_id)).all();gross=sum(x.value*x.factor/1000 for x in records)
    sources={}
    for x in records: sources[x.category]=sources.get(x.category,0)+x.value*x.factor/1000
    return {"gross_tco2e":gross,"by_category":sources,"records":len(records)}
@app.post("/carbon-sinks",status_code=201)
def add_sink(data:SinkInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(data.mine_id,user,db);sink=CarbonSink(**data.model_dump());db.add(sink);db.commit();return {"id":sink.id}
@app.get("/carbon-gap")
def carbon_gap(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(mine_id,user,db);gross=emission_summary(mine_id,user,db)["gross_tco2e"];sinks=sum(db.scalars(select(CarbonSink.tonnes_co2e).where(CarbonSink.mine_id==mine_id)).all());return {"gross_tco2e":gross,"sinks_tco2e":sinks,"remaining_tco2e":max(0,gross-sinks)}
@app.post("/scenarios",status_code=201)
def add_scenario(data:ScenarioInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(data.mine_id,user,db);s=Scenario(**data.model_dump());db.add(s);db.commit();db.refresh(s);baseline=emission_summary(data.mine_id,user,db)["gross_tco2e"];return {"id":s.id,"baseline_tco2e":baseline,"reduction_tco2e":baseline*s.reduction_percent/100,"remaining_tco2e":baseline*(1-s.reduction_percent/100),"feasibility_score":s.feasibility_score}
@app.get("/admin/emission-factors")
def factors(user:User=Depends(current_user),db:Session=Depends(db_session)):
    require_admin(user);return [{"id":x.id,"name":x.name,"category":x.category,"unit":x.unit,"value":x.value,"source":x.source,"is_demo":x.is_demo} for x in db.scalars(select(EmissionFactor)).all()]
@app.post("/admin/emission-factors",status_code=201)
def create_factor(data:FactorInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    require_admin(user);f=EmissionFactor(**data.model_dump());db.add(f);db.commit();db.refresh(f);return {"id":f.id,"name":f.name}
@app.put("/admin/emission-factors/{factor_id}")
def update_factor(factor_id:int,data:FactorInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    require_admin(user);f=db.get(EmissionFactor,factor_id)
    if not f: raise HTTPException(404,"Emission factor not found")
    for k,v in data.model_dump().items():setattr(f,k,v)
    db.commit();return {"id":f.id,"name":f.name}
@app.post("/roadmaps",status_code=201)
def create_roadmap(data:RoadmapInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(data.mine_id,user,db);r=Roadmap(**data.model_dump());db.add(r);db.commit();db.refresh(r);return {"id":r.id,"target_year":r.target_year,"target_reduction_percent":r.target_reduction_percent}
@app.get("/roadmaps")
def roadmaps(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine_for_user(mine_id,user,db);return [{"id":r.id,"target_year":r.target_year,"target_reduction_percent":r.target_reduction_percent,"milestones":r.milestones} for r in db.scalars(select(Roadmap).where(Roadmap.mine_id==mine_id)).all()]
@app.post("/reports",status_code=201)
def create_report(mine_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    mine=mine_for_user(mine_id,user,db);report=GeneratedReport(mine_id=mine_id,title=f"DHARA Carbon Assessment — {mine.name}");db.add(report);db.commit();db.refresh(report);return {"id":report.id,"title":report.title,"generated_at":report.generated_at}
@app.get("/reports/{report_id}/pdf")
def report_pdf(report_id:int,user:User=Depends(current_user),db:Session=Depends(db_session)):
    report=db.get(GeneratedReport,report_id)
    if not report: raise HTTPException(404,"Report not found")
    mine=mine_for_user(report.mine_id,user,db);summary=emission_summary(mine.id,user,db);gap=carbon_gap(mine.id,user,db)
    body=f"Mine: {mine.name} | Period: {mine.reporting_year} | Gross emissions: {summary['gross_tco2e']:.2f} tCO2e | Carbon sinks: {gap['sinks_tco2e']:.2f} tCO2e | Remaining gap: {gap['remaining_tco2e']:.2f} tCO2e | Demonstration factors must be reviewed before formal reporting."
    return Response(pdf_bytes(report.title,body),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="dhara-report-{report.id}.pdf"'})
