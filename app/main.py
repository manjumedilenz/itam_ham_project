from datetime import date, timedelta
from fastapi import FastAPI, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func
import csv, io
from .database import Base, engine, get_db
from .models import Asset, Employee, Department, Location, Vendor, Assignment, Maintenance, AuditLog
from .seed import seed_data

Base.metadata.create_all(bind=engine)
app = FastAPI(title="IT Hardware Asset Management Medilenz", version="1.0.0", description="Hardware asset lifecycle management API")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

@app.on_event("startup")
def startup():
    from .database import SessionLocal
    db = SessionLocal()
    try: seed_data(db)
    finally: db.close()

def page(request, name, **context):
    return templates.TemplateResponse(name, {"request": request, **context})

def log(db, asset, action, details):
    db.add(AuditLog(asset_id=asset.id if asset else None, action=action, details=details))

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    total = db.query(Asset).count()
    assigned = db.query(Asset).filter(Asset.status == "Assigned").count()
    stock = db.query(Asset).filter(Asset.status == "In Stock").count()
    repair = db.query(Asset).filter(Asset.status == "Under Maintenance").count()
    retired = db.query(Asset).filter(Asset.status == "Retired").count()
    warranty = db.query(Asset).filter(Asset.warranty_end != None, Asset.warranty_end <= date.today()+timedelta(days=30), Asset.status != "Retired").count()
    statuses = db.query(Asset.status, func.count(Asset.id)).group_by(Asset.status).all()
    recent = db.query(AuditLog).options(joinedload(AuditLog.asset)).order_by(AuditLog.created_at.desc()).limit(8).all()
    assets = db.query(Asset).order_by(Asset.created_at.desc()).limit(6).all()
    return page(request, "dashboard.html", title="Dashboard", total=total, assigned=assigned, stock=stock, repair=repair, retired=retired, warranty=warranty, statuses=statuses, recent=recent, assets=assets)

@app.get("/assets", response_class=HTMLResponse)
def assets_page(request: Request, q: str = "", status: str = "", category: str = "", db: Session = Depends(get_db)):
    query = db.query(Asset).options(joinedload(Asset.assigned_to), joinedload(Asset.location))
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Asset.asset_tag.ilike(like), Asset.serial_number.ilike(like), Asset.manufacturer.ilike(like), Asset.model.ilike(like)))
    if status: query = query.filter(Asset.status == status)
    if category: query = query.filter(Asset.category == category)
    rows = query.order_by(Asset.id.desc()).all()
    return page(request, "assets.html", title="Asset Inventory", assets=rows, q=q, selected_status=status, selected_category=category, statuses=["In Stock","Assigned","Under Maintenance","Lost","Retired"], categories=["Laptop","Desktop","Monitor","Printer","Server","Network Device","Mobile","Other"])

@app.get("/assets/new", response_class=HTMLResponse)
def new_asset_page(request: Request, db: Session = Depends(get_db)):
    return page(request, "asset_form.html", title="Register Asset", vendors=db.query(Vendor).all(), locations=db.query(Location).all(), asset=None)

@app.post("/assets/new")
def create_asset(asset_tag: str=Form(...), serial_number: str=Form(...), category: str=Form(...), manufacturer: str=Form(...), model: str=Form(...), purchase_date: str=Form(""), purchase_cost: float=Form(0), warranty_end: str=Form(""), vendor_id: str=Form(""), location_id: str=Form(""), notes: str=Form(""), db: Session=Depends(get_db)):
    if db.query(Asset).filter(or_(Asset.asset_tag==asset_tag, Asset.serial_number==serial_number)).first():
        raise HTTPException(400, "Asset tag or serial number already exists.")
    a = Asset(asset_tag=asset_tag.strip(), serial_number=serial_number.strip(), category=category, manufacturer=manufacturer, model=model, purchase_date=date.fromisoformat(purchase_date) if purchase_date else None, purchase_cost=purchase_cost, warranty_end=date.fromisoformat(warranty_end) if warranty_end else None, vendor_id=int(vendor_id) if vendor_id else None, location_id=int(location_id) if location_id else None, notes=notes)
    db.add(a); db.flush(); log(db,a,"Asset registered",f"{a.asset_tag} registered in inventory"); db.commit()
    return RedirectResponse(f"/assets/{a.id}", status_code=303)

@app.get("/assets/{asset_id}", response_class=HTMLResponse)
def asset_detail(request: Request, asset_id: int, db: Session=Depends(get_db)):
    a = db.query(Asset).options(joinedload(Asset.vendor),joinedload(Asset.location),joinedload(Asset.assigned_to)).filter(Asset.id==asset_id).first()
    if not a: raise HTTPException(404,"Asset not found")
    history = db.query(AuditLog).filter(AuditLog.asset_id==asset_id).order_by(AuditLog.created_at.desc()).all()
    assignments = db.query(Assignment).options(joinedload(Assignment.employee)).filter(Assignment.asset_id==asset_id).order_by(Assignment.assigned_at.desc()).all()
    maintenance = db.query(Maintenance).filter(Maintenance.asset_id==asset_id).order_by(Maintenance.id.desc()).all()
    employees = db.query(Employee).order_by(Employee.full_name).all()
    return page(request,"asset_detail.html",title=a.asset_tag,asset=a,history=history,assignments=assignments,maintenance=maintenance,employees=employees)

@app.post("/assets/{asset_id}/assign")
def assign_asset(asset_id: int, employee_id: int=Form(...), remarks: str=Form(""), db: Session=Depends(get_db)):
    a=db.get(Asset,asset_id); e=db.get(Employee,employee_id)
    if not a or not e: raise HTTPException(404,"Asset or employee not found")
    if a.status=="Retired": raise HTTPException(400,"Retired assets cannot be assigned")
    if a.assigned_to_id: raise HTTPException(400,"Return the current assignment before reassigning")
    a.assigned_to_id=e.id; a.status="Assigned"
    db.add(Assignment(asset_id=a.id,employee_id=e.id,remarks=remarks))
    log(db,a,"Asset assigned",f"Assigned to {e.full_name} ({e.employee_code})")
    db.commit()
    return RedirectResponse(f"/assets/{asset_id}",status_code=303)

@app.post("/assets/{asset_id}/return")
def return_asset(asset_id: int, remarks: str=Form(""), db: Session=Depends(get_db)):
    a=db.get(Asset,asset_id)
    if not a: raise HTTPException(404,"Asset not found")
    if not a.assigned_to_id: raise HTTPException(400,"Asset is not assigned")
    current=a.assigned_to
    assignment=db.query(Assignment).filter(Assignment.asset_id==a.id,Assignment.returned_at==None).order_by(Assignment.id.desc()).first()
    if assignment:
        from datetime import datetime
        assignment.returned_at=datetime.utcnow()
        if remarks: assignment.remarks=(assignment.remarks or "")+" | Return: "+remarks
    a.assigned_to_id=None; a.status="In Stock"
    log(db,a,"Asset returned",f"Returned by {current.full_name if current else 'employee'}")
    db.commit()
    return RedirectResponse(f"/assets/{asset_id}",status_code=303)

@app.post("/assets/{asset_id}/status")
def update_status(asset_id: int, status: str=Form(...), db: Session=Depends(get_db)):
    allowed=["In Stock","Under Maintenance","Lost","Retired"]
    a=db.get(Asset,asset_id)
    if not a: raise HTTPException(404,"Asset not found")
    if status not in allowed: raise HTTPException(400,"Invalid status")
    if status in ["Retired","Lost"] and a.assigned_to_id: raise HTTPException(400,"Return the asset before changing to Lost or Retired")
    old=a.status; a.status=status
    log(db,a,"Status changed",f"{old} → {status}")
    db.commit()
    return RedirectResponse(f"/assets/{asset_id}",status_code=303)

@app.get("/employees", response_class=HTMLResponse)
def employees_page(request: Request, db: Session=Depends(get_db)):
    return page(request,"employees.html",title="Employees",employees=db.query(Employee).options(joinedload(Employee.department),joinedload(Employee.location)).order_by(Employee.full_name).all(),departments=db.query(Department).all(),locations=db.query(Location).all())

@app.post("/employees/new")
def create_employee(employee_code: str=Form(...),full_name: str=Form(...),email: str=Form(""),department_id: str=Form(""),location_id: str=Form(""),db: Session=Depends(get_db)):
    if db.query(Employee).filter(Employee.employee_code==employee_code).first(): raise HTTPException(400,"Employee code already exists")
    db.add(Employee(employee_code=employee_code,full_name=full_name,email=email or None,department_id=int(department_id) if department_id else None,location_id=int(location_id) if location_id else None)); db.commit()
    return RedirectResponse("/employees",status_code=303)

@app.get("/vendors", response_class=HTMLResponse)
def vendors_page(request: Request, db: Session=Depends(get_db)):
    return page(request,"vendors.html",title="Vendors",vendors=db.query(Vendor).order_by(Vendor.name).all())

@app.post("/vendors/new")
def create_vendor(name: str=Form(...),contact_person: str=Form(""),email: str=Form(""),phone: str=Form(""),db: Session=Depends(get_db)):
    if db.query(Vendor).filter(Vendor.name==name).first(): raise HTTPException(400,"Vendor already exists")
    db.add(Vendor(name=name,contact_person=contact_person,email=email,phone=phone)); db.commit()
    return RedirectResponse("/vendors",status_code=303)

@app.get("/maintenance", response_class=HTMLResponse)
def maintenance_page(request: Request, db: Session=Depends(get_db)):
    rows=db.query(Maintenance).options(joinedload(Maintenance.asset)).order_by(Maintenance.id.desc()).all()
    return page(request,"maintenance.html",title="Maintenance",records=rows,assets=db.query(Asset).order_by(Asset.asset_tag).all())

@app.post("/maintenance/new")
def create_maintenance(asset_id: int=Form(...),issue: str=Form(...),vendor_name: str=Form(""),cost: float=Form(0),db: Session=Depends(get_db)):
    a=db.get(Asset,asset_id)
    if not a: raise HTTPException(404,"Asset not found")
    db.add(Maintenance(asset_id=asset_id,issue=issue,vendor_name=vendor_name,cost=cost,status="Open"))
    a.status="Under Maintenance"; log(db,a,"Maintenance opened",issue); db.commit()
    return RedirectResponse("/maintenance",status_code=303)

@app.post("/maintenance/{record_id}/close")
def close_maintenance(record_id: int, db: Session=Depends(get_db)):
    m=db.get(Maintenance,record_id)
    if not m: raise HTTPException(404,"Maintenance record not found")
    m.status="Closed"; m.closed_on=date.today()
    if m.asset.status=="Under Maintenance": m.asset.status="In Stock"
    log(db,m.asset,"Maintenance closed",m.issue); db.commit()
    return RedirectResponse("/maintenance",status_code=303)

@app.get("/reports",response_class=HTMLResponse)
def reports_page(request: Request,db: Session=Depends(get_db)):
    total_cost=db.query(func.sum(Asset.purchase_cost)).scalar() or 0
    by_category=db.query(Asset.category,func.count(Asset.id)).group_by(Asset.category).all()
    expiring=db.query(Asset).filter(Asset.warranty_end!=None,Asset.warranty_end<=date.today()+timedelta(days=90),Asset.warranty_end>=date.today(),Asset.status!="Retired").order_by(Asset.warranty_end).all()
    return page(request,"reports.html",title="Reports",total_cost=total_cost,by_category=by_category,expiring=expiring)

@app.get("/export/assets.csv")
def export_assets(db: Session=Depends(get_db)):
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(["Asset Tag","Serial Number","Category","Manufacturer","Model","Status","Condition","Assigned To","Location","Purchase Date","Purchase Cost","Warranty End"])
    for a in db.query(Asset).options(joinedload(Asset.assigned_to),joinedload(Asset.location)).order_by(Asset.asset_tag):
        writer.writerow([a.asset_tag,a.serial_number,a.category,a.manufacturer,a.model,a.status,a.condition,a.assigned_to.full_name if a.assigned_to else "",a.location.name if a.location else "",a.purchase_date or "",a.purchase_cost,a.warranty_end or ""])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=hardware_assets.csv"})

@app.get("/api/assets")
def api_assets(db: Session=Depends(get_db)):
    return [{"id":a.id,"asset_tag":a.asset_tag,"serial_number":a.serial_number,"category":a.category,"manufacturer":a.manufacturer,"model":a.model,"status":a.status,"purchase_cost":a.purchase_cost,"warranty_end":str(a.warranty_end) if a.warranty_end else None} for a in db.query(Asset).all()]

@app.get("/api/summary")
def api_summary(db: Session=Depends(get_db)):
    return {"total_assets":db.query(Asset).count(),"assigned":db.query(Asset).filter(Asset.status=="Assigned").count(),"in_stock":db.query(Asset).filter(Asset.status=="In Stock").count(),"under_maintenance":db.query(Asset).filter(Asset.status=="Under Maintenance").count(),"retired":db.query(Asset).filter(Asset.status=="Retired").count()}
