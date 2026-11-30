"""API integration tests for Chat and Escalations endpoints."""

from fastapi.testclient import TestClient

from app.models.escalation import Escalation


def test_api_chat_normal_flow(client: TestClient):
    payload = {
        "message": "What foods are rich in folate for pregnancy?",
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "answered"
    assert data["escalation_required"] is False
    assert data["escalation_id"] is None
    assert data["response"] is not None
    assert "Thank you" in data["response"]


def test_api_chat_emergency_escalation_flow(client: TestClient):
    payload = {
        "message": "I have heavy bleeding and feel faint.",
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "escalated"
    assert data["escalation_required"] is True
    assert data["escalation_id"] is not None
    assert data["response"] is None
    assert len(data["triggered_rules"]) >= 1
    assert data["triggered_rules"][0]["rule_id"] == "RULE_HEAVY_BLEEDING"


def test_api_chat_empty_message_validation(client: TestClient):
    payload = {"message": "   "}
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 422


def test_api_list_escalations(client: TestClient, sample_escalation: Escalation):
    response = client.get("/api/v1/escalations?status=open")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["items"][0]["status"] == "open"


def test_api_list_escalations_filter_severity(client: TestClient, sample_escalation: Escalation):
    # Critical should return our sample
    res_crit = client.get("/api/v1/escalations?severity=critical")
    assert res_crit.status_code == 200
    assert res_crit.json()["total"] >= 1

    # Low should return 0
    res_low = client.get("/api/v1/escalations?severity=low")
    assert res_low.status_code == 200
    assert res_low.json()["total"] == 0


def test_api_list_escalations_invalid_page(client: TestClient):
    response = client.get("/api/v1/escalations?page=0")
    assert response.status_code in (400, 422)
