from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ProcessPoolExecutor
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from src import logger_setup
from src.read_secrets import config
from datetime import datetime
import json
import io


logger, log_stream, s3, aws_log_bucket_name = logger_setup.setup_s3_error_logger()



db_dialect = config["db_dialect"]
username = config["username"]
password = config["password"]
hostname = config["hostname"]
port = config["port"]
database_name = config["database_name"]

db_dialect = "mysql"
username = "prodraverrw"
password = "ACmtXBXhUc_E1GWV"
hostname = "raverprod.cct7vwwwdvxn.us-east-1.rds.amazonaws.com"
port = 7807
database_name = "prodraver"
    
DATABASE_URL = f"{db_dialect}://{username}:{password}@{hostname}:{port}/{database_name}?charset=utf8mb4"

try:
    engine = create_engine(
                DATABASE_URL, 
                pool_size = 0, # To indicate no size limit for the pool
                max_overflow = -1, # To indicate no limit to the number of connections that can be created beyond pool size
                pool_recycle = 3600, # To recycle database connections in a connection pool after 1 hour
                pool_pre_ping = True # To check database connections before usage
            )
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    logger.info("Database connection created successfully!")

except Exception as error:
    logger.error(f"Error while creating connection to database: {error}")
    raise error

finally:        
    current_time_utc = datetime.now()
    log_file_name = f"{current_time_utc.strftime('%Y-%m-%d')}/logs_{current_time_utc.strftime('%Y%m%d')}.log"
    s3.upload_fileobj(io.BytesIO(log_stream.getvalue().encode()), aws_log_bucket_name, log_file_name)


Base = declarative_base()

job_store = {
    'default': SQLAlchemyJobStore(engine = engine)
}

executors = {
    'default': {'type': 'threadpool', 'max_workers': 20},
    'processpool': ProcessPoolExecutor(max_workers=5)
}

job_defaults = {
    'coalesce': False,
    'max_instances': 3
}