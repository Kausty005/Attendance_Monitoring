from fastapi.testclient import TestClient


def test_create_class_and_students_without_exposing_embeddings(
    client: TestClient, teacher_token: str
):
    headers = {"Authorization": f"Bearer {teacher_token}"}

    cls_res = client.post(
        "/api/v1/classes",
        headers=headers,
        json={"name": "CS-401 Computer Vision", "academic_year": "2026-27"},
    )
    assert cls_res.status_code == 201
    class_id = cls_res.json()["id"]

    st_res = client.post(
        "/api/v1/students",
        headers=headers,
        json={
            "roll_number": "24CS101",
            "full_name": "Priya Nair",
            "class_id": class_id,
            "consent_obtained": True,
        },
    )
    assert st_res.status_code == 201
    student = st_res.json()
    assert "encrypted_embedding" not in student
    assert "embedding" not in student
    assert student["embedding_count"] == 0

    # Bulk CSV import
    csv_payload = "roll_number,full_name,consent_obtained\n24CS102,Rohan Verma,true\n"
    imp_res = client.post(
        "/api/v1/students/bulk-import",
        headers=headers,
        data={"class_id": class_id},
        files={"file": ("roster.csv", csv_payload.encode("utf-8"), "text/csv")},
    )
    assert imp_res.status_code == 200
    assert imp_res.json()["created"] == 1
