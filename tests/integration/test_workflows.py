import pytest
from app.db.models import User
from app.core.security import hash_password, create_access_token
def _user_token(db, email, role):
    user = User(email=email, full_name=email, hashed_password=hash_password("password123"), role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest.fixture()
def staff_user(db_session):
    return _user_token(db_session, "staff@college.edu", "staff")


@pytest.fixture()
def admin_user(db_session):
    return _user_token(db_session, "admin@college.edu", "admin")


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
class TestAuth:
    def test_register_and_login(self, client, db_session):
        r = client.post("/api/v1/auth/register", json={
            "email": "alice@college.edu", "full_name": "Alice", "password": "secret123",
            "roll_number": "R-2001"})
        assert r.status_code == 201
        body = r.json()
        assert body["role"] == "student"
        assert body["student_id"] is not None

        r = client.post("/api/v1/auth/login", data={"username": "alice@college.edu", "password": "secret123"})
        assert r.status_code == 200
        token = r.json()["access_token"]

        r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["email"] == "alice@college.edu"
        assert r.json()["student_id"] is not None

    def test_duplicate_registration_rejected(self, client):
        payload = {"email": "bob@college.edu", "full_name": "Bob", "password": "secret123", "roll_number": "R-2002"}
        assert client.post("/api/v1/auth/register", json=payload).status_code == 201
        assert client.post("/api/v1/auth/register", json=payload).status_code == 409

    def test_login_wrong_password(self, client):
        client.post("/api/v1/auth/register", json={
            "email": "carol@college.edu", "full_name": "Carol", "password": "secret123", "roll_number": "R-2003"})
        assert client.post("/api/v1/auth/login",
                           data={"username": "carol@college.edu", "password": "wrongpass"}).status_code == 401

    def test_protected_route_requires_token(self, client):
        assert client.get("/api/v1/chat/sessions").status_code == 401
        assert client.get("/api/v1/departments").status_code == 401
        assert client.get("/api/v1/students").status_code == 401

    def test_student_blocked_from_admin_routes(self, client, db_session):
        _, headers = _user_token(db_session, "roled@college.edu", "student")
        assert client.get("/api/v1/departments", headers=headers).status_code == 403
        assert client.get("/api/v1/students", headers=headers).status_code == 403
        assert client.get("/api/v1/enrollments", headers=headers).status_code == 403

    def test_staff_allowed_admin_routes(self, client, db_session):
        _, headers = _user_token(db_session, "roled@college.edu", "staff")
        assert client.get("/api/v1/departments", headers=headers).status_code == 200


# ---------------------------------------------------------------------------
# Department CRUD
# ---------------------------------------------------------------------------
class TestDepartmentCRUD:
    def _headers(self, client, db_session):
        return _user_token(db_session, "deptadmin@college.edu", "staff")[1]

    def test_full_crud(self, client, db_session):
        headers = self._headers(client, db_session)
        created = client.post("/api/v1/departments", json={"name": "Computer Science", "code": "CS"}, headers=headers)
        assert created.status_code == 201
        dept_id = created.json()["id"]

        listed = client.get("/api/v1/departments", headers=headers).json()
        assert any(d["id"] == dept_id for d in listed)

        fetched = client.get(f"/api/v1/departments/{dept_id}", headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["code"] == "CS"

        updated = client.patch(f"/api/v1/departments/{dept_id}", json={"name": "Computer Science and Engg", "code": "CSE"}, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["name"] == "Computer Science and Engg"

        assert client.delete(f"/api/v1/departments/{dept_id}", headers=headers).status_code == 204
        assert client.get(f"/api/v1/departments/{dept_id}", headers=headers).status_code == 404

    def test_duplicate_code_rejected(self, client, db_session):
        headers = self._headers(client, db_session)
        client.post("/api/v1/departments", json={"name": "Physics", "code": "PHY"}, headers=headers)
        assert client.post("/api/v1/departments", json={"name": "Physics Again", "code": "PHY"}, headers=headers).status_code == 409


# ---------------------------------------------------------------------------
# Course CRUD
# ---------------------------------------------------------------------------
class TestCourseCRUD:
    def _setup(self, client, db_session):
        headers = _user_token(db_session, "courseadmin@college.edu", "staff")[1]
        dept = client.post("/api/v1/departments", json={"name": "Mathematics", "code": "MATH"}, headers=headers).json()
        return headers, dept["id"]

    def test_full_crud_with_jsonb_details(self, client, db_session):
        headers, dept_id = self._setup(client, db_session)
        details = {"eligibility": "10+2 with Maths"}
        created = client.post("/api/v1/courses", json={
            "code": "MATH101", "title": "Calculus", "duration": "3 years",
            "details": details, "fees": 25000, "department_id": dept_id}, headers=headers)
        assert created.status_code == 201
        course_id = created.json()["id"]
        assert created.json()["details"] == details
        assert float(created.json()["fees"]) == 25000

        fetched = client.get(f"/api/v1/courses/{course_id}", headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["details"]["eligibility"] == "10+2 with Maths"
        assert float(fetched.json()["fees"]) == 25000
        assert fetched.json()["department_id"] == dept_id

        updated_details = {"eligibility": "Any stream"}
        updated = client.patch(f"/api/v1/courses/{course_id}", json={
            "code": "MATH101", "title": "Advanced Calculus", "duration": "4 years",
            "details": updated_details, "fees": 30000, "department_id": dept_id}, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["details"]["eligibility"] == "Any stream"
        assert float(updated.json()["fees"]) == 30000

        assert client.delete(f"/api/v1/courses/{course_id}", headers=headers).status_code == 204
        assert client.get(f"/api/v1/courses/{course_id}", headers=headers).status_code == 404

    def test_details_jsonb_round_trip_rich_fields(self, client, db_session):
        headers, dept_id = self._setup(client, db_session)
        details = {
            "eligibility": "12th with PCM",
            "seats": 60,
            "mode": "Offline",
            "objective": "Foundation in core mathematics.",
            "syllabus": "Calculus, Algebra, Statistics",
            "career_paths": ["Data Analyst", "Actuary"],
            "website": "https://example.edu/math",
        }
        created = client.post("/api/v1/courses", json={
            "code": "MATH201", "title": "Mathematics Hons", "duration": "4 years",
            "details": details, "department_id": dept_id}, headers=headers)
        assert created.status_code == 201
        assert created.json()["details"] == details
        assert created.json()["details"]["seats"] == 60
        assert created.json()["details"]["career_paths"] == ["Data Analyst", "Actuary"]
        assert created.json()["details"]["website"] == "https://example.edu/math"

        course_id = created.json()["id"]
        listed = client.get("/api/v1/courses", headers=headers).json()
        stored = next(c for c in listed if c["id"] == course_id)
        assert stored["details"]["objective"] == details["objective"]

        updated = client.patch(f"/api/v1/courses/{course_id}", json={
            "code": "MATH201", "title": "Mathematics Hons", "duration": "4 years",
            "details": {"eligibility": "12th with PCM", "mode": "Hybrid"},
            "department_id": dept_id}, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["details"] == {"eligibility": "12th with PCM", "mode": "Hybrid"}
        assert "seats" not in updated.json()["details"]

    def test_requires_valid_department(self, client, db_session):
        headers, _ = self._setup(client, db_session)
        r = client.post("/api/v1/courses", json={
            "code": "XXX1", "title": "Ghost", "duration": "1 year", "department_id": 99999}, headers=headers)
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Student CRUD
# ---------------------------------------------------------------------------
class TestStudentCRUD:
    def test_full_crud(self, client, db_session):
        headers = _user_token(db_session, "studadmin@college.edu", "admin")[1]
        created = client.post("/api/v1/students", json={
            "roll_number": "R-3001", "name": "Dana", "email": "dana@college.edu",
            "semester": 3, "profile": "{"}, headers=headers)
        assert created.status_code == 201
        student_id = created.json()["id"]
        assert created.json()["semester"] == 3

        updated = client.patch(f"/api/v1/students/{student_id}", json={
            "roll_number": "R-3001", "name": "Dana Updated", "email": "dana@college.edu",
            "semester": 4, "profile": None}, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["name"] == "Dana Updated"
        assert updated.json()["semester"] == 4

        assert client.delete(f"/api/v1/students/{student_id}", headers=headers).status_code == 204

    def test_duplicate_roll_rejected(self, client, db_session):
        headers = _user_token(db_session, "studadmin2@college.edu", "admin")[1]
        client.post("/api/v1/students", json={"roll_number": "R-4001", "name": "Eve", "email": "eve@college.edu"}, headers=headers)
        assert client.post("/api/v1/students", json={"roll_number": "R-4001", "name": "Eve2", "email": "eve2@college.edu"}, headers=headers).status_code == 409


# ---------------------------------------------------------------------------
# Enrollment CRUD + status transitions
# class TestEnrollment:
    def _setup(self, client, db_session):
        headers = _user_token(db_session, "enroll@college.edu", "staff")[1]

        dept = client.post(
            "/api/v1/departments",
            json={"name": "Biology", "code": "BIO"},
            headers=headers
        ).json()

        course = client.post(
            "/api/v1/courses",
            json={
                "code": "BIO101",
                "title": "Botany",
                "duration": "3 years",
                "department_id": dept["id"]
            },
            headers=headers
        ).json()

        student = client.post(
            "/api/v1/students",
            json={
                "roll_number": "R-5001",
                "name": "Frank",
                "email": "frank@college.edu"
            },
            headers=headers
        ).json()

        return headers, student["id"], course["id"]

    def test_enroll_and_status_transitions(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        created = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        )

        assert created.status_code == 201
        assert created.json()["status"] == "pending"

        enrollment_id = created.json()["id"]

        assert client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        ).status_code == 409

        promoted = client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        )

        assert promoted.status_code == 200
        assert promoted.json()["status"] == "active"

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "completed"},
            headers=headers
        ).status_code == 200

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        ).status_code == 400

        assert client.delete(
            f"/api/v1/enrollments/{enrollment_id}",
            headers=headers
        ).status_code == 204

    def test_enrollment_rejects_missing_student_or_course(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        missing_student = client.post(
            "/api/v1/enrollments",
            json={"student_id": 999999, "course_id": course_id},
            headers=headers
        )

        assert missing_student.status_code == 404

        missing_course = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": 999999},
            headers=headers
        )

        assert missing_course.status_code == 404


# ---------------------------------------------------------------------------
class TestEnrollment:
    def _setup(self, client, db_session):
        headers = _user_token(db_session, "enroll@college.edu", "staff")[1]

        dept = client.post(
            "/api/v1/departments",
            json={"name": "Biology", "code": "BIO"},
            headers=headers
        ).json()

        course = client.post(
            "/api/v1/courses",
            json={
                "code": "BIO101",
                "title": "Botany",
                "duration": "3 years",
                "department_id": dept["id"]
            },
            headers=headers
        ).json()

        student = client.post(
            "/api/v1/students",
            json={
                "roll_number": "R-5001",
                "name": "Frank",
                "email": "frank@college.edu"
            },
            headers=headers
        ).json()

        return headers, student["id"], course["id"]

    def test_enroll_and_status_transitions(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        created = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        )

        assert created.status_code == 201
        assert created.json()["status"] == "pending"

        enrollment_id = created.json()["id"]

        assert client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        ).status_code == 409

        promoted = client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        )

        assert promoted.status_code == 200
        assert promoted.json()["status"] == "active"

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "completed"},
            headers=headers
        ).status_code == 200

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        ).status_code == 400

        assert client.delete(
            f"/api/v1/enrollments/{enrollment_id}",
            headers=headers
        ).status_code == 204

    def test_enrollment_rejects_missing_student_or_course(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        missing_student = client.post(
            "/api/v1/enrollments",
            json={"student_id": 999999, "course_id": course_id},
            headers=headers
        )

        assert missing_student.status_code == 404

        missing_course = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": 999999},
            headers=headers
        )

        assert missing_course.status_code == 404


# class TestEnrollment:
    def _setup(self, client, db_session):
        headers = _user_token(db_session, "enroll@college.edu", "staff")[1]

        dept = client.post(
            "/api/v1/departments",
            json={"name": "Biology", "code": "BIO"},
            headers=headers
        ).json()

        course = client.post(
            "/api/v1/courses",
            json={
                "code": "BIO101",
                "title": "Botany",
                "duration": "3 years",
                "department_id": dept["id"]
            },
            headers=headers
        ).json()

        student = client.post(
            "/api/v1/students",
            json={
                "roll_number": "R-5001",
                "name": "Frank",
                "email": "frank@college.edu"
            },
            headers=headers
        ).json()

        return headers, student["id"], course["id"]

    def test_enroll_and_status_transitions(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        created = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        )

        assert created.status_code == 201
        assert created.json()["status"] == "pending"

        enrollment_id = created.json()["id"]

        assert client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": course_id},
            headers=headers
        ).status_code == 409

        promoted = client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        )

        assert promoted.status_code == 200
        assert promoted.json()["status"] == "active"

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "completed"},
            headers=headers
        ).status_code == 200

        assert client.patch(
            f"/api/v1/enrollments/{enrollment_id}",
            json={"status": "active"},
            headers=headers
        ).status_code == 400

        assert client.delete(
            f"/api/v1/enrollments/{enrollment_id}",
            headers=headers
        ).status_code == 204

    def test_enrollment_rejects_missing_student_or_course(self, client, db_session):
        headers, student_id, course_id = self._setup(client, db_session)

        missing_student = client.post(
            "/api/v1/enrollments",
            json={"student_id": 999999, "course_id": course_id},
            headers=headers
        )

        assert missing_student.status_code == 404

        missing_course = client.post(
            "/api/v1/enrollments",
            json={"student_id": student_id, "course_id": 999999},
            headers=headers
        )

        assert missing_course.status_code == 404
    def _register_student(self, client, email, roll):
        r = client.post("/api/v1/auth/register", json={"email": email, "full_name": "Stu", "password": "secret123", "roll_number": roll})
        token = client.post("/api/v1/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
        return r.json()["student_id"], {"Authorization": f"Bearer {token}"}

    def test_student_crud_and_staff_status_update(self, client, db_session):
        student_id, student_headers = self._register_student(client, "sreq@college.edu", "R-6001")
        staff_headers = _user_token(db_session, "srstaff@college.edu", "staff")[1]

        created = client.post("/api/v1/service-requests", headers=student_headers, json={
            "student_id": student_id, "request_type": "ID card", "details": "Need new ID"})
        assert created.status_code == 201
        request_id = created.json()["id"]
        assert created.json()["status"] == "pending"

        listed = client.get("/api/v1/service-requests", headers=student_headers).json()
        assert any(r["id"] == request_id for r in listed)

        processed = client.patch(f"/api/v1/service-requests/{request_id}", headers=staff_headers, json={"status": "in_progress"}).json()
        assert processed["status"] == "in_progress"

        assert client.delete(f"/api/v1/service-requests/{request_id}", headers=staff_headers).status_code == 400  # not pending/rejected

    def test_student_cannot_modify_others_request(self, client, db_session):
        student_id, headers = self._register_student(client, "sreq2@college.edu", "R-6002")
        created = client.post("/api/v1/service-requests", headers=headers, json={
            "student_id": student_id, "request_type": "Bonafide", "details": "Cert"})
        request_id = created.json()["id"]

        other_id, other_headers = self._register_student(client, "sreq3@college.edu", "R-6003")
        assert client.post("/api/v1/service-requests", headers=other_headers, json={
            "student_id": other_id, "request_type": "ID card", "details": "Other"})

        assert client.patch(f"/api/v1/service-requests/{request_id}", headers=other_headers, json={"status": "in_progress"}).status_code == 403

    def test_student_can_delete_own_pending_request(self, client, db_session):
        student_id, headers = self._register_student(client, "sreq4@college.edu", "R-6004")
        created = client.post("/api/v1/service-requests", headers=headers, json={
            "student_id": student_id, "request_type": "Exam form", "details": "form"})
        request_id = created.json()["id"]
        assert client.delete(f"/api/v1/service-requests/{request_id}", headers=headers).status_code == 204
        assert client.get(f"/api/v1/service-requests/{request_id}", headers=headers).status_code == 404


# ---------------------------------------------------------------------------
# Student portal
# ---------------------------------------------------------------------------
class TestStudentPortal:
    def test_student_dashboard_returns_own_data(self, client, db_session):
        r = client.post("/api/v1/auth/register", json={
            "email": "portal@college.edu", "full_name": "Portal User", "password": "secret123", "roll_number": "R-7001"})
        assert r.status_code == 201
        student_id = r.json()["student_id"]
        token = client.post("/api/v1/auth/login", data={"username": "portal@college.edu", "password": "secret123"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        staff_user, staff_headers = _user_token(db_session, "portalstaff@college.edu", "staff")
        dept = client.post("/api/v1/departments", json={"name": "Zoology", "code": "ZOO"}, headers=staff_headers).json()
        course = client.post("/api/v1/courses", json={
            "code": "ZOO101", "title": "Animal Science", "duration": "3 years",
            "details": {"eligibility": "12th with Biology"}, "department_id": dept["id"]}, headers=staff_headers).json()
        client.post("/api/v1/enrollments", json={"student_id": student_id, "course_id": course["id"]}, headers=staff_headers)
        client.post("/api/v1/service-requests", json={"student_id": student_id, "request_type": "ID card", "details": "renew"}, headers=headers)

        dash = client.get("/api/v1/student/dashboard", headers=headers)
        assert dash.status_code == 200
        body = dash.json()
        assert body["student"]["roll_number"] == "R-7001"
        assert len(body["enrollments"]) == 1
        assert body["enrollments"][0]["course"]["code"] == "ZOO101"
        assert body["enrollments"][0]["course"]["department_name"] == "Zoology"
        assert len(body["service_requests"]) == 1
        assert body["service_requests"][0]["request_type"] == "ID card"


# ---------------------------------------------------------------------------
# Chat history
# ---------------------------------------------------------------------------
class TestChat:
    def test_chat_response_includes_saved_session_and_message_ids(self, client, db_session, monkeypatch):
        _, headers = _user_token(db_session, "chatids@college.edu", "staff")

        monkeypatch.setattr("app.services.chat_service.retrieve", lambda db, q, limit=5: [])
        response = client.post("/api/v1/chat", json={"message": "What documents do I need?"}, headers=headers)

        assert response.status_code == 200
        body = response.json()
        assert body["session_id"] is not None
        assert body["message_id"] is not None

        from app.db.models import ChatMessage
        saved = db_session.get(ChatMessage, body["message_id"])
        assert saved is not None
        assert saved.session_id == body["session_id"]

    def test_create_session_and_get_messages(self, client, db_session):
        _, headers = _user_token(db_session, "chat@college.edu", "staff")
        session = client.post("/api/v1/chat/sessions", json={"title": "Admissions"}, headers=headers)
        assert session.status_code == 201
        session_id = session.json()["id"]

        from app.db.models import ChatMessage
        db_session.add(ChatMessage(session_id=session_id, question="Hi", answer="Hello", source_references="[]"))
        db_session.add(ChatMessage(session_id=session_id, question="Q2", answer="A2", source_references="[]"))
        db_session.commit()

        msgs = client.get(f"/api/v1/chat/sessions/{session_id}", headers=headers)
        assert msgs.status_code == 200
        assert len(msgs.json()) == 2

    def test_delete_individual_message(self, client, db_session):
        _, headers = _user_token(db_session, "chatdel@college.edu", "staff")
        session = client.post("/api/v1/chat/sessions", json={"title": "Delete"}, headers=headers).json()
        session_id = session["id"]

        from app.db.models import ChatMessage
        db_session.add(ChatMessage(session_id=session_id, question="Q1", answer="A1", source_references="[]"))
        keep = ChatMessage(session_id=session_id, question="Q2", answer="A2", source_references="[]")
        db_session.add(keep)
        db_session.commit()
        db_session.refresh(keep)
        m1 = db_session.query(ChatMessage).filter(ChatMessage.session_id == session_id,
                                                 ChatMessage.question == "Q1").one()

        r = client.delete(f"/api/v1/chat/sessions/{session_id}/messages/{m1.id}", headers=headers)
        assert r.status_code == 204

        remaining = client.get(f"/api/v1/chat/sessions/{session_id}", headers=headers).json()
        assert len(remaining) == 1
        assert remaining[0]["question"] == "Q2"

    def test_delete_message_wrong_session(self, client, db_session):
        _, headers = _user_token(db_session, "chatwrong@college.edu", "staff")
        session = client.post("/api/v1/chat/sessions", json={"title": "X"}, headers=headers).json()
        session_id = session["id"]
        other = client.post("/api/v1/chat/sessions", json={"title": "Y"}, headers=headers).json()

        from app.db.models import ChatMessage
        m = ChatMessage(session_id=other["id"], question="Q", answer="A", source_references="[]")
        db_session.add(m)
        db_session.commit()
        db_session.refresh(m)

        r = client.delete(f"/api/v1/chat/sessions/{session_id}/messages/{m.id}", headers=headers)
        assert r.status_code == 404

    def test_delete_message_other_users_session(self, client, db_session):
        _, other_headers = _user_token(db_session, "owner@college.edu", "staff")
        _, headers = _user_token(db_session, "intruder@college.edu", "staff")
        session = client.post("/api/v1/chat/sessions", json={"title": "Mine"}, headers=other_headers).json()

        from app.db.models import ChatMessage
        m = ChatMessage(session_id=session["id"], question="Q", answer="A", source_references="[]")
        db_session.add(m)
        db_session.commit()
        db_session.refresh(m)

        r = client.delete(f"/api/v1/chat/sessions/{session['id']}/messages/{m.id}", headers=headers)
        assert r.status_code == 404

    def test_delete_message_not_found(self, client, db_session):
        _, headers = _user_token(db_session, "chatnf@college.edu", "staff")
        session = client.post("/api/v1/chat/sessions", json={"title": "NF"}, headers=headers).json()
        r = client.delete(f"/api/v1/chat/sessions/{session['id']}/messages/999999", headers=headers)
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# User & Role Management (admin only)
# ---------------------------------------------------------------------------
class TestUserManagement:
    def test_staff_cannot_access_users_router(self, client, db_session):
        _, staff_headers = _user_token(db_session, "umstaff@college.edu", "staff")
        assert client.get("/api/v1/users", headers=staff_headers).status_code == 403
        assert client.post("/api/v1/users", headers=staff_headers,
                           json={"email": "x@y.com", "full_name": "X", "password": "password123", "role": "staff"}).status_code == 403

    def test_admin_can_list_and_create_staff(self, client, db_session):
        _, admin_headers = _user_token(db_session, "umadmin@college.edu", "admin")

        listed = client.get("/api/v1/users", headers=admin_headers)
        assert listed.status_code == 200

        created = client.post("/api/v1/users", headers=admin_headers, json={
            "email": "newstaff@college.edu", "full_name": "New Staff",
            "password": "password123", "role": "staff"})
        assert created.status_code == 201
        assert created.json()["role"] == "staff"
        assert created.json()["is_active"] is True
        staff_id = created.json()["id"]

        dup = client.post("/api/v1/users", headers=admin_headers, json={
            "email": "newstaff@college.edu", "full_name": "Dup",
            "password": "password123", "role": "staff"})
        assert dup.status_code == 409

        # The new staff can log in and is blocked from /users
        token = client.post("/api/v1/auth/login",
                            data={"username": "newstaff@college.edu", "password": "password123"}).json()["access_token"]
        check = client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
        assert check.status_code == 403

    def test_admin_cannot_delete_admin(self, client, db_session):
        _, admin_headers = _user_token(db_session, "umadmin4@college.edu", "admin")
        created = client.post("/api/v1/users", headers=admin_headers, json={
            "email": "otheradmin@college.edu", "full_name": "OA",
            "password": "password123", "role": "admin"})
        assert created.status_code == 201
        other_admin_id = created.json()["id"]
        assert client.delete(f"/api/v1/users/{other_admin_id}", headers=admin_headers).status_code == 400

    def test_admin_can_delete_non_admin_user(self, client, db_session):
        _, admin_headers = _user_token(db_session, "umadmin5@college.edu", "admin")
        created = client.post("/api/v1/users", headers=admin_headers, json={
            "email": "deleteme@college.edu", "full_name": "Delete Me",
            "password": "password123", "role": "student"})
        assert created.status_code == 201
        user_id = created.json()["id"]
        assert client.delete(f"/api/v1/users/{user_id}", headers=admin_headers).status_code == 204
        assert client.get(f"/api/v1/users/{user_id}", headers=admin_headers).status_code == 404


# ---------------------------------------------------------------------------
# RAG workflow
# ---------------------------------------------------------------------------
class TestRAG:
    def test_index_and_retrieve_with_sources(self, client, db_session, staff_user):
        _, headers = staff_user
        from sqlalchemy import select

        from app.db.models import KnowledgeChunk
        from app.services.vector_store import similarity_search

        doc = client.post("/api/v1/documents", headers=headers, files={
            "file": ("policy.txt", b"Admission requires a valid document.", "text/plain")})
        assert doc.status_code == 201
        document_id = doc.json()["id"]
        assert doc.json()["status"] == "indexed"

        chunks = list(db_session.scalars(
            select(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)))
        assert len(chunks) >= 1

        matches = similarity_search(db_session, "admission document")
        assert matches
        assert matches[0][1].id == document_id

    def test_grounded_answer_and_no_answer(self, db_session, monkeypatch):
        remote = {"provider_called": []}

        from app.db.models import KnowledgeChunk, KnowledgeDocument
        from app.services import chat_service
        from app.services.embedding import embed

        class FakeProvider:
            def answer(self, question, context):
                remote["provider_called"].append(context)
                return "grounded answer"

        monkeypatch.setattr("app.services.chat_service.get_provider", lambda: FakeProvider())
        monkeypatch.setattr("app.services.chat_service.retrieve", lambda db, q, limit=5: [])

        result = chat_service.answer_question(db_session, "Hello?", user_id=None)
        assert result["answer"] == chat_service.NO_ANSWER
        assert not remote["provider_called"]
        assert result["sources"] == []

        document = KnowledgeDocument(title="policy", filename="policy.txt", content_type="text/plain",
                                     storage_path="", size_bytes=0, status="indexed")
        db_session.add(document)
        db_session.flush()
        chunk = KnowledgeChunk(document_id=document.id, chunk_index=0,
                               text="Admission requires a valid document.",
                               embedding=embed("admission document"))
        db_session.add(chunk)
        db_session.commit()
        fake_matches = [(chunk, document, 0.9)]
        monkeypatch.setattr("app.services.chat_service.retrieve", lambda db, q, limit=5: fake_matches)

        result = chat_service.answer_question(db_session, "What is required for admission?", user_id=None)
        assert result["answer"] == "grounded answer"
        assert remote["provider_called"] == [["Admission requires a valid document."]]
        assert result["sources"][0]["document_id"] == document.id

