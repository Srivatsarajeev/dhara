from .main import Base, EmissionFactor, SessionLocal, engine

DEMO_FACTORS = [
    ("Diesel combustion", "Fuel", "litre", 2.68, "Demonstration factor — configurable"),
    ("Grid electricity", "Electricity", "kWh", 0.71, "Demonstration factor — configurable"),
    ("Explosives", "Mining operations", "kg", 0.22, "Demonstration factor — configurable"),
]

def run():
    Base.metadata.create_all(engine); db=SessionLocal()
    try:
        for name,category,unit,value,source in DEMO_FACTORS:
            if not db.query(EmissionFactor).filter_by(name=name).first(): db.add(EmissionFactor(name=name,category=category,unit=unit,value=value,source=source,is_demo=True))
        db.commit(); print("Seeded DHARA Demonstration Dataset factors.")
    finally: db.close()
if __name__ == "__main__": run()
