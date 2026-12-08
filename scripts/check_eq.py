import sys
sys.path.insert(0, ".")
from backend.database.connection import SessionLocal
from backend.database.models import Equipment

db = SessionLocal()
for eq in db.query(Equipment).order_by(Equipment.equipment_id).all():
    print(f'{eq.equipment_id}: name="{eq.name}", type="{eq.equipment_type}"')
db.close()
