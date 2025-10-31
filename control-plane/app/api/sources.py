from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.database import get_db
from app.models import Source, StreamStatus
from app.schemas import SourceCreate, SourceUpdate, SourceResponse
from app.services.ingest_service import IngestService

router = APIRouter()


@router.get("/", response_model=List[SourceResponse])
async def list_sources(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all sources"""
    result = await db.execute(
        select(Source).offset(skip).limit(limit)
    )
    sources = result.scalars().all()
    return sources


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(
    source_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific source"""
    result = await db.execute(
        select(Source).where(Source.id == source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    return source


@router.post("/", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def create_source(
    source_create: SourceCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new source"""
    # Check if name already exists
    result = await db.execute(
        select(Source).where(Source.name == source_create.name)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Source with name '{source_create.name}' already exists"
        )
    
    # Assign SRT port
    ingest_service = IngestService()
    srt_port = await ingest_service.allocate_srt_port(db)
    
    # Create source
    source = Source(
        **source_create.model_dump(),
        srt_port=srt_port,
        status=StreamStatus.STOPPED
    )
    
    db.add(source)
    await db.commit()
    await db.refresh(source)
    
    return source


@router.patch("/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: int,
    source_update: SourceUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a source"""
    result = await db.execute(
        select(Source).where(Source.id == source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    # Can't update if source is running
    if source.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update source while it's running. Stop it first."
        )
    
    # Update fields
    update_data = source_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(source, field, value)
    
    await db.commit()
    await db.refresh(source)
    
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a source"""
    result = await db.execute(
        select(Source).where(Source.id == source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    # Can't delete if running
    if source.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete source while it's running. Stop it first."
        )
    
    await db.delete(source)
    await db.commit()


@router.post("/{source_id}/start", response_model=SourceResponse)
async def start_source(
    source_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Start a source ingest worker"""
    result = await db.execute(
        select(Source).where(Source.id == source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    if source.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source is already running"
        )
    
    # Start ingest worker
    ingest_service = IngestService()
    await ingest_service.start_ingest(source, db)
    
    return source


@router.post("/{source_id}/stop", response_model=SourceResponse)
async def stop_source(
    source_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Stop a source ingest worker"""
    result = await db.execute(
        select(Source).where(Source.id == source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    if source.status == StreamStatus.STOPPED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source is already stopped"
        )
    
    # Stop ingest worker
    ingest_service = IngestService()
    await ingest_service.stop_ingest(source, db)
    
    return source
