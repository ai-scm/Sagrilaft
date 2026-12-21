"""Base de datos con una sesión por petición, como en producción.

El arnés de integración comparte una sola sesión de SQLAlchemy entre todas las peticiones
(sirve para pruebas secuenciales y para revisar la base dentro de la misma transacción).
Las pruebas que mandan peticiones a la vez (subidas simultáneas, un navegador real que
guarda y renueva al mismo tiempo) necesitan lo que hace `get_db` en producción: una
sesión nueva por petición. Si comparten la sesión, una petición la usa mientras otra hace
commit y SQLAlchemy falla ("This session is in 'prepared' state").
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from infrastructure.persistencia.database import Base, get_db
from main import app as aplicacion_sagrilaft


def usar_una_sesion_por_peticion(tmp_path):
    """Instala una base SQLite en archivo con una sesión por petición.

    Devuelve (motor, Sesiones) para revisar la base desde la prueba. El arnés limpia la
    sustitución de `get_db` al terminar la prueba.
    """
    motor = create_engine(
        f"sqlite:///{tmp_path / 'concurrente.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(motor)
    Sesiones = sessionmaker(autocommit=False, autoflush=False, bind=motor)

    def sesion_de_la_peticion():
        sesion = Sesiones()
        try:
            yield sesion
        finally:
            sesion.close()

    aplicacion_sagrilaft.dependency_overrides[get_db] = sesion_de_la_peticion
    return motor, Sesiones
