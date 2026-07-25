from fastapi.testclient import TestClient
from main import app
import traceback

with TestClient(app) as client:
    try:
        response = client.post("/api/research", json={"topic": "test"}, headers={"X-API-Key": "myresearchapikey123"})
        print("STATUS:", response.status_code)
        print("BODY:", response.json())
    except Exception as e:
        traceback.print_exc()
