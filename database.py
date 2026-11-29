from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from config import DATABASE_URL

# los datos de conexión vienen de config.py (variables de entorno o archivo .env)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# ahora creamos el session local que es la que nos permitira hacer las consultas a la base de datos
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ahora creamos la base declarativa para definir los modelos
Base = declarative_base()

# ahora creamos la funcion para extraer los  datos de la base datos


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
