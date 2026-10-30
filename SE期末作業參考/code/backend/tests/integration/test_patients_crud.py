import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.models.patient import Patient
from app.schemas.patient import PatientCreate, PatientUpdate
import uuid
import json

class TestPatientCrud:
    """
    Integration tests for patient CRUD operations, requires admin privileges.
    """

    def test_create_patient(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test creating a new patient as an admin."""
        patient_in = PatientCreate(
            name="New Patient",
            password="newpassword123",
            dob="1995-05-20",
            phone="0911223344",
            email=f"new_patient_{uuid.uuid4().hex[:6]}@example.com",
            card_number=f"CARD{uuid.uuid4().hex[:8]}"
        )
        # Use model_dump_json() to handle date serialization
        response = authenticated_client_admin.post("/api/v1/patients/", data=patient_in.model_dump_json())
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == patient_in.name
        assert data["email"] == patient_in.email
        
        # Verify in DB
        patient_in_db = db_session.query(Patient).filter(Patient.email == patient_in.email).first()
        assert patient_in_db is not None
        assert patient_in_db.name == patient_in.name

    def test_read_patient(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test reading a patient by ID as an admin."""
        patient_in = PatientCreate(
            name="Readable Patient",
            password="readablepassword",
            dob="1992-11-11",
            phone="0988776655",
            email=f"readable_{uuid.uuid4().hex[:6]}@example.com",
            card_number=f"READ{uuid.uuid4().hex[:8]}"
        )
        response = authenticated_client_admin.post("/api/v1/patients/", data=patient_in.model_dump_json())
        assert response.status_code == 201
        created_patient_id = response.json()["patient_id"]

        response = authenticated_client_admin.get(f"/api/v1/patients/{created_patient_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Readable Patient"
        assert data["patient_id"] == created_patient_id

    def test_read_patient_not_found(self, authenticated_client_admin: TestClient):
        """Test reading a non-existent patient as an admin."""
        non_existent_id = uuid.uuid4()
        response = authenticated_client_admin.get(f"/api/v1/patients/{non_existent_id}")
        assert response.status_code == 404

    def test_update_patient(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test updating a patient's information as an admin."""
        patient_in = PatientCreate(
            name="Updatable Patient",
            password="updatablepassword",
            dob="1980-01-01",
            phone="0912121212",
            email=f"updatable_{uuid.uuid4().hex[:6]}@example.com",
            card_number=f"UPDATE{uuid.uuid4().hex[:8]}"
        )
        create_response = authenticated_client_admin.post("/api/v1/patients/", data=patient_in.model_dump_json())
        assert create_response.status_code == 201
        patient_id = create_response.json()["patient_id"]

        update_payload = {"name": "Patient Was Updated", "phone": "0999999999"}
        response = authenticated_client_admin.put(f"/api/v1/patients/{patient_id}", json=update_payload)
        
        assert response.status_code == 200
        updated_data = response.json()
        assert updated_data["name"] == "Patient Was Updated"
        assert updated_data["phone"] == "0999999999"

        # Verify in DB
        db_session.commit()
        patient_in_db = db_session.query(Patient).filter(Patient.patient_id == patient_id).first()
        assert patient_in_db.name == "Patient Was Updated"
        assert patient_in_db.phone == "0999999999"

        def test_delete_patient(self, authenticated_client_admin: TestClient, db_session: Session):

            """Test deleting a patient as an admin."""

            patient_in = PatientCreate(

                name="Deletable Patient",

                password="deletablepassword",

                dob="2000-12-25",

                phone="0933445566",

                email=f"deletable_{uuid.uuid4().hex[:6]}@example.com",

                card_number=f"DELETE{uuid.uuid4().hex[:8]}"

            )

            create_response = authenticated_client_admin.post("/api/v1/patients/", data=patient_in.model_dump_json())

            assert create_response.status_code == 201

            patient_id = create_response.json()["patient_id"]

    

            delete_response = authenticated_client_admin.delete(f"/api/v1/patients/{patient_id}")

            assert delete_response.status_code == 204

            

            # Verify it's gone from the DB

            # We need to commit the session to see the change in the test

            db_session.commit()

            patient_in_db = db_session.query(Patient).filter(Patient.patient_id == patient_id).first()

            assert patient_in_db is None

    