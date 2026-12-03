import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from database import get_db
from models import PlaceType
from request_models.place_types_model import PlaceTypeCreate
from response_models.place_types_model import (
    PlaceTypeResponse,
    PlaceTypeListResponse,
    PlaceTypeDeleteResponse,
)
from utlis import load_seed_data

router = APIRouter(prefix="/places/types", tags=["place/types"])

# Get the path of the default place types YAML file
SEED_PLACE_TYPES_FILE = Path(
    os.getenv("SEED_PLACE_TYPES_FILE", default="/data/place_types.yaml")
)


# https://docs.sqlalchemy.org/en/20/core/connections.html#engine-insertmanyvalues
def seed_default_place_types(db: Session):
    """Seed default place types."""

    table_has_data = db.scalar(
        select(PlaceType.id).limit(1)
    ) is not None  # Check if data exists

    if table_has_data:
        return

    if not SEED_PLACE_TYPES_FILE.is_file():
        logging.warning(
            f"Place types seed file not found: {SEED_PLACE_TYPES_FILE}, skipping seed"
        )
        return

    place_types = load_seed_data(SEED_PLACE_TYPES_FILE, "place_types")
    logging.debug(f'{place_types=}')
    """
    [{'name': 'Country'}, {'name': 'State'}, {'name': 'City'}, {'name': 'asset'}]
    """

    if not place_types:
        return

    # Extract place type names
    rows = []

    for item in place_types:
        rows.append({"name": item["name"]})

    logging.debug(f"{rows=}")
    """
    rows=[{'name': 'Country'}, {'name': 'State'}, {'name': 'City'}, {'name': 'asset'}]
    """

    db.execute(
        insert(PlaceType),
        rows,
    )  # Insert default types

    db.commit()  # Save the insert


@router.post(
    "",
    response_model=PlaceTypeResponse,
    tags=["place/types"],
    summary="Create Place Type",
)
def create_place_type(
    place_type: PlaceTypeCreate,
    db: Session = Depends(get_db),
):
    """Create a new place type."""
    try:
        stmt = (
            insert(PlaceType)
            .values(
                name=place_type.name,
            )
            .returning(PlaceType)  # Return the inserted PlaceType
        )

        new_place_type = db.execute(
            stmt
        ).scalar_one()  # Get the inserted PlaceType

        db.commit()  # Save the insert

        logging.debug(
            f'{new_place_type=}'
        )

    except Exception as e:
        db.rollback()  # Undo the insert

        logging.error(
            f"Error creating place type: {str(e)}"
        )

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    finally:
        db.close()

    return PlaceTypeResponse(
        id=place_type.id,
        name=place_type.name,
    )


@router.get(
    "/{id}",
    response_model=PlaceTypeResponse,
    tags=["place/types"],
    summary="Get Place Type details by ID",
)
def get_place_type(
    id: str,
    db: Session = Depends(get_db),
):
    """Get a place type by its ID."""
    try:
        place_type = db.scalar(
            select(PlaceType).where(
                PlaceType.id == id
            )  # Find place type by ID
        )

    except Exception as e:
        logging.error(
            f"Error fetching place type: {str(e)}"
        )

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    finally:
        db.close()

    if place_type is None:
        logging.debug(f'{id=}')

        raise HTTPException(
            status_code=404,
            detail="Place type not found",
        )

    logging.debug(
    f'{place_type.id=}, {place_type.name=}')

    return PlaceTypeResponse(
        id=place_type.id,
        name=place_type.name,
    )


@router.get(
    "",
    response_model=list[PlaceTypeListResponse],
    tags=["place/types"],
    summary="Get List Of Place Types",
)
def get_all_place_types(
    db: Session = Depends(get_db),
    page: int = Query(
        0,
        ge=0,
        description="Page number",
    ),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
        description="Number of items per page",
    ),
    name: Optional[str] = Query(
        default=None,
        description="The case insensitive 'substring' filter",
    ),
):
    """Get all place types."""
    try:
        stmt = select(PlaceType)  # Select all place types

        if name is not None:
            stmt = stmt.where(
                PlaceType.name.ilike(
                    f"%{name}%"
                )  # Filter by name
            )

        stmt = (
            stmt
            .offset(page * page_size)  # Skip previous pages
            .limit(page_size)  # Limit results
        )

        place_types = db.scalars(
            stmt
        ).all()  # Get all PlaceType objects

    except Exception as e:
        logging.error(
            f"Error fetching place types: {str(e)}"
        )

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    finally:
        db.close()

    logging.debug(f'{place_types=}')

    return [
        PlaceTypeListResponse(
            id=place_type.id,
            name=place_type.name,
        )
        for place_type in place_types
    ]


@router.put(
    "/{id}",
    response_model=PlaceTypeResponse,
    tags=["place/types"],
    summary="Update Place Type",
)
def update_place_type(
    id: str,
    place_type: PlaceTypeCreate,
    db: Session = Depends(get_db),
):
    """Update a place type by its ID."""
    try:
        stmt = (
            update(PlaceType)
            .where(PlaceType.id == id)
            .values(
                name=place_type.name,
            )
            .returning(PlaceType)  # Return the updated PlaceType
        )

        updated_place_type = db.execute(
            stmt
        ).scalar_one_or_none()  # Get the updated PlaceType

        if updated_place_type is None:
            db.rollback()

            logging.debug(f'{id=}')
            raise HTTPException(
                status_code=404,
                detail="Place type not found",
            )

        db.commit()  # Save the update

        logging.info(
            f"Place type updated successfully: {updated_place_type.id}"
        )
        logging.debug(f'{updated_place_type=}')

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()  # Undo the update

        logging.error(
            f"Error updating place type: {str(e)}"
        )

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    finally:
        db.close()

    return PlaceTypeResponse(
        id=place_type.id,
        name=place_type.name,
    )


@router.delete(
    "/{id}",
    response_model=PlaceTypeDeleteResponse,
    tags=["place/types"],
    summary="Delete Place Type",
)
def delete_place_type(
    id: str,
    db: Session = Depends(get_db),
):
    """Delete a place type by its ID."""
    try:
        stmt = (
            delete(PlaceType)
            .where(PlaceType.id == id)
            .returning(
                PlaceType.id
            )  # Return the deleted ID
        )

        deleted_id = db.execute(
            stmt
        ).scalar_one_or_none()  # Get the deleted ID

        if deleted_id is None:
            db.rollback()

            logging.debug(f'{id=}')

            raise HTTPException(
                status_code=404,
                detail="Place type not found",
            )

        db.commit()  # Save the delete

        logging.info(
            f"Place type deleted successfully: {deleted_id}"
        )

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()  # Undo the delete

        logging.error(
            f"Error deleting place type: {str(e)}"
        )

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    finally:
        db.close()

    return PlaceTypeDeleteResponse(
        id=deleted_id,
    )
