import uuid
from typing import Optional

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from geoalchemy2.shape import to_shape
from sqlalchemy import ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Place(Base):
    __tablename__ = "places"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type_id: Mapped[str] = mapped_column(String(36), ForeignKey("places_types.id"))
    asset_id: Mapped[Optional[str]] = mapped_column(String(36))
    # PostGIS geometry column; not restricted to POINT so polygon shapes (e.g. zip code boundaries) can be stored too
    geom: Mapped[Optional[WKBElement]] = mapped_column(
        Geometry(srid=4326),
        nullable=True,
    )

    # Names may repeat as long as the geometry differs.
    # link to documentation
    # https://docs.sqlalchemy.org/en/21/core/constraints.html#sqlalchemy.schema.Index
    __table_args__ = (
        Index(
            "uq_places_name_geom",  # name of the new index; the columns follow
            "name",
            "geom",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )

    @property
    def geometry_type(self):
        if self.geom is None:
            return None

        return to_shape(self.geom).geom_type.upper()

    @property
    def geometry_data(self):
        if self.geom is None:
            return None

        geometry = to_shape(self.geom)

        if geometry.geom_type.upper() == "POINT":
            return list(geometry.coords[0])

        if geometry.geom_type.upper() == "LINESTRING":
            return [list(point) for point in geometry.coords]

        if geometry.geom_type.upper() == "POLYGON":
            return [
                list(point)
                for point in geometry.exterior.coords
            ]

        raise ValueError(
            f"Unsupported geometry type: {geometry.geom_type}"
        )


class PlaceType(Base):
    __tablename__ = "places_types"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), unique=True)
