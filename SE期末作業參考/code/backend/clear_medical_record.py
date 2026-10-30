import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from app.db.base import Base
from app.models.medical_record import MedicalRecord
from dotenv import load_dotenv

# Load environment variables (e.g., DATABASE_URL)
load_dotenv(dotenv_path='backend/.env')
load_dotenv(dotenv_path='backend/.env.test', override=True)

# Determine the database URL
# For this attempt, we will explicitly target the test.db in the project root
DATABASE_URL = "sqlite:///./test.db"

print(f"Attempting to clear MEDICAL_RECORD table in database: {DATABASE_URL}")

# Ensure relative paths for sqlite are handled correctly if not absolute
if "sqlite:///" in DATABASE_URL and not os.path.isabs(DATABASE_URL.replace("sqlite:///", "")):
    db_file_relative_path = DATABASE_URL.replace("sqlite:///", "")
    # Construct the absolute path relative to the project root
    absolute_db_path = os.path.join(os.getcwd(), db_file_relative_path)
    DATABASE_URL = f"sqlite:///{absolute_db_path}"

print(f"Final database path being used: {DATABASE_URL}")

# Create the SQLAlchemy engine
engine = create_engine(DATABASE_URL)

# Create a session local class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def clear_medical_record_table():
    db = SessionLocal()
    try:
        inspector = inspect(engine)
        all_tables = inspector.get_table_names()
        print(f"Tables found in the database: {all_tables}")

        table_name_to_check = 'medical_record' # SQLAlchemy typically uses lowercase for table names

        if table_name_to_check not in all_tables:
            print(f"Table '{table_name_to_check}' does not exist in the database. No records to delete.")
            return

        print(f"Schema for table '{table_name_to_check}':")
        columns = inspector.get_columns(table_name_to_check)
        for column in columns:
            print(f"- {column['name']} ({column['type']})")

        initial_count = db.query(MedicalRecord).count()
        if initial_count == 0:
            print("MEDICAL_RECORD table is already empty. No deletion needed.")
            return

        num_deleted = db.query(MedicalRecord).delete()
        db.commit()
        print(f"Successfully deleted {num_deleted} records from MEDICAL_RECORD table.")
    except Exception as e:
        db.rollback()
        print(f"Error clearing MEDICAL_RECORD table: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    clear_medical_record_table()