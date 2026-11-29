from sqlalchemy import ForeignKey, Text, Integer, Float, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry
from database import Base
from datetime import datetime


class Region(Base):
    __tablename__ = "regiones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(Text, nullable=True)
    geometry: Mapped[Geometry] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
    provincias: Mapped[list["Provincia"]] = relationship("Provincia", back_populates="region")


class Provincia(Base):
    __tablename__ = "provincias"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(Text, nullable=True)
    region_id: Mapped[int] = mapped_column(ForeignKey("regiones.id"), nullable=True)
    geometry: Mapped[Geometry] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
    region: Mapped["Region"] = relationship("Region", back_populates="provincias")
    municipios: Mapped[list["Municipio"]] = relationship("Municipio", back_populates="provincia")


class Municipio(Base):
    __tablename__ = "municipios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(Text, nullable=True)
    provincia_nombre: Mapped[str] = mapped_column(Text, nullable=True)
    provincia_id: Mapped[int] = mapped_column(ForeignKey("provincias.id"), nullable=True)
    geometry: Mapped[Geometry] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
    provincia: Mapped["Provincia"] = relationship("Provincia", back_populates="municipios")


class Transformador(Base):
    __tablename__ = "transformadores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero_serie: Mapped[str] = mapped_column(Text)       # nombre/código del transformador
    capacidad_kva: Mapped[float] = mapped_column(Float)
    latitud: Mapped[float] = mapped_column(Float)
    longitud: Mapped[float] = mapped_column(Float)
    sector: Mapped[str] = mapped_column(Text)
    geometria: Mapped[Geometry] = mapped_column(Geometry("POINT", srid=4326))
    distribuidora: Mapped[str] = mapped_column(Text, nullable=True)
    estado: Mapped[str] = mapped_column(Text, nullable=True, default="ACTIVO")
    voltaje_primario: Mapped[str] = mapped_column(Text, nullable=True)
    voltaje_secundario: Mapped[str] = mapped_column(Text, nullable=True)
    abonados: Mapped[list["Abonado"]] = relationship(
        "Abonado", back_populates="transformador", cascade="all, delete-orphan"
    )
    lecturas: Mapped[list["LecturaTransformador"]] = relationship(
        "LecturaTransformador", back_populates="transformador", cascade="all, delete-orphan"
    )
    alertas: Mapped[list["Alerta"]] = relationship(
        "Alerta", back_populates="transformador", cascade="all, delete-orphan"
    )


class Abonado(Base):
    __tablename__ = "abonados"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transformador_id: Mapped[int] = mapped_column(ForeignKey("transformadores.id"))
    nombre: Mapped[str] = mapped_column(Text)
    nic: Mapped[str] = mapped_column(Text, unique=True)
    consumo_mensual_kwh: Mapped[float] = mapped_column(Float, default=0.0)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    transformador: Mapped["Transformador"] = relationship("Transformador", back_populates="abonados")


class LecturaTransformador(Base):
    __tablename__ = "lecturas_transformador"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transformador_id: Mapped[int] = mapped_column(ForeignKey("transformadores.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    carga_actual_kva: Mapped[float] = mapped_column(Float)
    usuarios_activos: Mapped[int] = mapped_column(Integer, default=0)
    transformador: Mapped["Transformador"] = relationship(
        "Transformador", back_populates="lecturas"
    )


class Sector(Base):
    """Sector/barrio con su polígono (p. ej. los 12 sectores de Santo Domingo Oeste)."""
    __tablename__ = "sectores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(Text, unique=True)
    municipio: Mapped[str] = mapped_column(Text, nullable=True)
    distribuidora: Mapped[str] = mapped_column(Text, nullable=True)  # EDESUR | EDEESTE | EDENORTE
    geometry: Mapped[Geometry] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
    reportes: Mapped[list["ReporteApagon"]] = relationship("ReporteApagon", back_populates="sector")


class ReporteApagon(Base):
    """Reporte ciudadano de un apagón. Sin nombre ni correo: no hace falta para el análisis."""
    __tablename__ = "reportes_apagon"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sector_id: Mapped[int] = mapped_column(ForeignKey("sectores.id"), index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fin: Mapped[datetime] = mapped_column(DateTime, nullable=True)  # None = sigue sin luz
    programado: Mapped[bool] = mapped_column(Boolean, default=False)
    postes_mal_estado: Mapped[bool] = mapped_column(Boolean, default=False)
    cables_colgando: Mapped[bool] = mapped_column(Boolean, default=False)
    transformador_danado: Mapped[bool] = mapped_column(Boolean, default=False)
    conexiones_irregulares: Mapped[bool] = mapped_column(Boolean, default=False)
    comentario: Mapped[str] = mapped_column(Text, nullable=True)
    ubicacion: Mapped[Geometry] = mapped_column(Geometry("POINT", srid=4326), nullable=True)
    fuente: Mapped[str] = mapped_column(Text, default="ciudadano")  # ciudadano | prueba
    creado: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    sector: Mapped["Sector"] = relationship("Sector", back_populates="reportes")


class PotenciaNoServida(Base):
    """Datos reales del OC-SENI: MW no servidos por distribuidora y hora, por familia de causa."""
    __tablename__ = "potencia_no_servida"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    momento: Mapped[datetime] = mapped_column(DateTime, index=True)
    distribuidora: Mapped[str] = mapped_column(Text, index=True)
    mw_total: Mapped[float] = mapped_column(Float)
    mantenimiento: Mapped[float] = mapped_column(Float, default=0.0)
    generacion: Mapped[float] = mapped_column(Float, default=0.0)
    transmision: Mapped[float] = mapped_column(Float, default=0.0)
    distribucion: Mapped[float] = mapped_column(Float, default=0.0)


class Alerta(Base):
    __tablename__ = "alertas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transformador_id: Mapped[int] = mapped_column(ForeignKey("transformadores.id"))
    tipo: Mapped[str] = mapped_column(Text)   # SOBRECARGA | ROBO | FALLA
    nivel: Mapped[str] = mapped_column(Text)  # ADVERTENCIA | CRITICO
    descripcion: Mapped[str] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resuelta: Mapped[bool] = mapped_column(Boolean, default=False)
    transformador: Mapped["Transformador"] = relationship("Transformador", back_populates="alertas")


class CambioTransformador(Base):
    """Por qué se amplió (o se pide ampliar) un transformador: qué carga nueva apareció."""
    __tablename__ = "cambios_transformador"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transformador_id: Mapped[int] = mapped_column(ForeignKey("transformadores.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    estado: Mapped[str] = mapped_column(Text, default="SOLICITUD")  # SOLICITUD | REALIZADO
    kva_antes: Mapped[float] = mapped_column(Float)
    kva_nuevo: Mapped[float] = mapped_column(Float)
    motivos: Mapped[str] = mapped_column(Text)            # lista separada por ';'
    nuevas_viviendas: Mapped[int] = mapped_column(Integer, default=0)
    nuevos_negocios: Mapped[int] = mapped_column(Integer, default=0)
    carga_nueva_kw: Mapped[float] = mapped_column(Float, nullable=True)
    hubo_averia: Mapped[bool] = mapped_column(Boolean, default=False)
    registrado_por: Mapped[str] = mapped_column(Text, default="tecnico")  # tecnico | ciudadano | prueba
    comentario: Mapped[str] = mapped_column(Text, nullable=True)


class VerificacionFactura(Base):
    """Factura revisada con el verificador. Anónima: sin nombre, NIC ni dirección."""
    __tablename__ = "verificaciones_factura"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creado: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    distribuidora: Mapped[str] = mapped_column(Text)
    sector: Mapped[str] = mapped_column(Text, nullable=True)
    dias: Mapped[int] = mapped_column(Integer)
    kwh: Mapped[float] = mapped_column(Float)
    monto: Mapped[float] = mapped_column(Float)
    monto_tarifa: Mapped[float] = mapped_column(Float)
    kwh_aparatos: Mapped[float] = mapped_column(Float, nullable=True)
    lectura: Mapped[str] = mapped_column(Text, default="no_se")
    reclamar: Mapped[bool] = mapped_column(Boolean, default=False)
    hallazgos: Mapped[str] = mapped_column(Text, nullable=True)  # títulos separados por ';'
