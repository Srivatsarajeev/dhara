import os
import uuid
os.environ["DATABASE_URL"] = "sqlite:///./test_dhara.db"
from fastapi.testclient import TestClient
from app.main import app

def test_health():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

def test_auth_mine_activity_and_summary():
    with TestClient(app) as client:
        client.get("/health")
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        auth = client.post("/auth/register", json={"email":email,"password":"password123","name":"Test"}).json()["access_token"]
        headers={"Authorization":f"Bearer {auth}"}
        mine=client.post("/mines",headers=headers,json={"name":"Test Mine","mine_type":"Open-cast","location":"Jharkhand","production_tonnes":0,"workers":0,"reporting_year":"FY 2024-25"}).json()
        result=client.post("/activities",headers=headers,json={"mine_id":mine["id"],"category":"Fuel","activity":"Diesel","value":1000,"unit":"litres","factor":2.68,"factor_unit":"kgCO2e/litre"})
        assert result.status_code == 201 and result.json()["emission_tco2e"] == 2.68
        assert client.get(f"/emissions/summary?mine_id={mine['id']}",headers=headers).json()["gross_tco2e"] == 2.68
