import pytest
import uuid
from datetime import datetime
from sqlalchemy import create_engine, Column, String, select
from sqlalchemy.orm import sessionmaker
from app.db.base import Base, UUIDType

# Define a test model using UUIDType
class TestModel(Base):
    __tablename__ = "test_table"
    id = Column(UUIDType, primary_key=True, default=uuid.uuid4)
    name = Column(String)
    created_at = Column(String) # For simplicity, not testing datetime for now

# Setup in-memory SQLite database for testing
@pytest.fixture(scope="module")
def setup_database():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    yield Session, engine
    Base.metadata.drop_all(engine)

@pytest.fixture
def db_session(setup_database):
    Session, _ = setup_database
    session = Session()
    yield session
    session.close()

def test_uuid_type_process_bind_param():
    uuid_type = UUIDType()

    # Test with None
    assert uuid_type.process_bind_param(None, None) is None

    # Test with UUID object
    test_uuid_obj = uuid.uuid4()
    assert uuid_type.process_bind_param(test_uuid_obj, None) == str(test_uuid_obj)

    # Test with string UUID
    test_uuid_str = str(uuid.uuid4())
    assert uuid_type.process_bind_param(test_uuid_str, None) == test_uuid_str

    # Test with non-UUID string that can be converted
    valid_uuid_str = "a1b2c3d4-e5f6-7890-1234-567890abcdef"
    assert uuid_type.process_bind_param(valid_uuid_str, None) == valid_uuid_str

    # Test with invalid string (should raise ValueError, handled by uuid.UUID constructor)
    with pytest.raises(ValueError):
        uuid_type.process_bind_param("invalid-uuid-string", None)

def test_uuid_type_process_result_value():
    uuid_type = UUIDType()

    # Test with None
    assert uuid_type.process_result_value(None, None) is None

    # Test with UUID object (should return as is)
    test_uuid_obj = uuid.uuid4()
    assert uuid_type.process_result_value(test_uuid_obj, None) == test_uuid_obj

    # Test with string UUID
    test_uuid_str = str(uuid.uuid4())
    result_uuid = uuid_type.process_result_value(test_uuid_str, None)
    assert isinstance(result_uuid, uuid.UUID)
    assert str(result_uuid) == test_uuid_str

def test_crud_with_uuid_type(db_session):
    # Create
    test_uuid = uuid.uuid4()
    new_entry = TestModel(id=test_uuid, name="Test Entry", created_at=str(datetime.now()))
    db_session.add(new_entry)
    db_session.commit()
    db_session.refresh(new_entry)

    assert isinstance(new_entry.id, uuid.UUID)
    assert new_entry.id == test_uuid

    # Read
    retrieved_entry = db_session.execute(
        select(TestModel).filter(TestModel.id == test_uuid)
    ).scalar_one_or_none()

    assert retrieved_entry is not None
    assert retrieved_entry.id == test_uuid
    assert retrieved_entry.name == "Test Entry"
    assert isinstance(retrieved_entry.id, uuid.UUID)

    # Read with string UUID in filter (tests bind_expression implicitly)
    retrieved_entry_str = db_session.execute(
        select(TestModel).filter(TestModel.id == str(test_uuid))
    ).scalar_one_or_none()
    assert retrieved_entry_str is not None
    assert retrieved_entry_str.id == test_uuid

def test_uuid_type_bind_expression_coverage(db_session):
    # This test specifically ensures the bind_expression branch is hit
    test_uuid_obj = uuid.uuid4()
    new_entry = TestModel(id=test_uuid_obj, name="Another Entry", created_at=str(datetime.now()))
    db_session.add(new_entry)
    db_session.commit()

    # Perform a query where a UUID is explicitly passed as a bind parameter
    # and would trigger bind_expression to cast it to Text
    retrieved_entry = db_session.query(TestModel).filter(TestModel.id == test_uuid_obj).first()
    assert retrieved_entry is not None
    assert retrieved_entry.id == test_uuid_obj
