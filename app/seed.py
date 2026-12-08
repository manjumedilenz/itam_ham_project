from datetime import date, timedelta
from sqlalchemy.orm import Session
from .models import Department, Location, Employee, Vendor, Asset, AuditLog

def seed_data(db: Session):
    if db.query(Department).first():
        return
    it = Department(name="Information Technology", description="IT Operations")
    hr = Department(name="Human Resources", description="People Operations")
    finance = Department(name="Finance", description="Finance and Accounts")
    blr = Location(name="Bengaluru HQ", building="Main Building")
    mys = Location(name="Mysuru Office", building="Office 2")
    vendor = Vendor(name="Example Technology Supplies", contact_person="Sales Team", email="sales@example.com")
    db.add_all([it, hr, finance, blr, mys, vendor])
    db.flush()
    people = [
        Employee(employee_code="EMP001", full_name="Arun Kumar", email="arun@example.com", department=it, location=blr),
        Employee(employee_code="EMP002", full_name="Priya Sharma", email="priya@example.com", department=hr, location=blr),
        Employee(employee_code="EMP003", full_name="Rahul N", email="rahul@example.com", department=finance, location=mys),
    ]
    db.add_all(people)
    db.flush()
    samples = [
        Asset(asset_tag="IT-LAP-0001", serial_number="DEMO-SN-1001", category="Laptop", manufacturer="Dell", model="Latitude 5440", status="Assigned", condition="Good", purchase_date=date.today()-timedelta(days=180), purchase_cost=72000, warranty_end=date.today()+timedelta(days=550), vendor=vendor, location=blr, assigned_to=people[0]),
        Asset(asset_tag="IT-LAP-0002", serial_number="DEMO-SN-1002", category="Laptop", manufacturer="HP", model="ProBook 440", status="In Stock", condition="Good", purchase_date=date.today()-timedelta(days=90), purchase_cost=65000, warranty_end=date.today()+timedelta(days=640), vendor=vendor, location=blr),
        Asset(asset_tag="IT-MON-0001", serial_number="DEMO-SN-2001", category="Monitor", manufacturer="LG", model="24MP400", status="In Stock", condition="Good", purchase_date=date.today()-timedelta(days=300), purchase_cost=11000, warranty_end=date.today()+timedelta(days=430), vendor=vendor, location=mys),
        Asset(asset_tag="IT-PRN-0001", serial_number="DEMO-SN-3001", category="Printer", manufacturer="Brother", model="HL-L2321D", status="Under Maintenance", condition="Fair", purchase_cost=14500, warranty_end=date.today()-timedelta(days=20), vendor=vendor, location=blr),
    ]
    db.add_all(samples)
    db.flush()
    db.add(AuditLog(asset=samples[0], action="Asset assigned", details="Demo asset assigned to Arun Kumar"))
    db.commit()
