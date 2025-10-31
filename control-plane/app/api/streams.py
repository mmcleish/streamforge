from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List

from app.database import get_db
from app.models import Stream, StreamStatus, Source, EncodingProfile, Representation
from app.schemas import StreamCreate, StreamUpdate, StreamResponse, StreamControlRequest
from app.services.stream_service import StreamService

router = APIRouter()


@router.get("/", response_model=List[StreamResponse])
async def list_streams(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all streams with their representations"""
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .offset(skip)
        .limit(limit)
    )
    streams = result.scalars().all()
    return streams


@router.get("/{stream_id}", response_model=StreamResponse)
async def get_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific stream"""
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .where(Stream.id == stream_id)
    )
    stream = result.scalar_one_or_none()
    
    if not stream:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stream {stream_id} not found"
        )
    
    return stream


@router.post("/", response_model=StreamResponse, status_code=status.HTTP_201_CREATED)
async def create_stream(
    stream_create: StreamCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new ABR stream"""
    # Check if name already exists
    result = await db.execute(
        select(Stream).where(Stream.name == stream_create.name)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stream with name '{stream_create.name}' already exists"
        )
    
    # Verify source exists
    result = await db.execute(
        select(Source).where(Source.id == stream_create.source_id)
    )
    source = result.scalar_one_or_none()
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {stream_create.source_id} not found"
        )
    
    # Verify all profiles exist
    if not stream_create.profiles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one encoding profile must be specified"
        )
    
    result = await db.execute(
        select(EncodingProfile).where(EncodingProfile.id.in_(stream_create.profiles))
    )
    profiles = result.scalars().all()
    
    if len(profiles) != len(stream_create.profiles):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more encoding profiles not found"
        )
    
    # Create stream
    stream = Stream(
        name=stream_create.name,
        source_id=stream_create.source_id,
        drm_type=stream_create.drm_type,
        status=StreamStatus.STOPPED
    )
    
    db.add(stream)
    await db.flush()  # Get stream.id
    
    # Create representations
    for profile in profiles:
        representation = Representation(
            stream_id=stream.id,
            profile_id=profile.id,
            status=StreamStatus.STOPPED
        )
        db.add(representation)
    
    await db.commit()
    
    # Reload with relationships
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .where(Stream.id == stream.id)
    )
    stream = result.scalar_one()
    
    return stream


@router.patch("/{stream_id}", response_model=StreamResponse)
async def update_stream(
    stream_id: int,
    stream_update: StreamUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a stream"""
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .where(Stream.id == stream_id)
    )
    stream = result.scalar_one_or_none()
    
    if not stream:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stream {stream_id} not found"
        )
    
    # Can't update if stream is running
    if stream.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update stream while it's running. Stop it first."
        )
    
    # Update fields
    update_data = stream_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(stream, field, value)
    
    await db.commit()
    await db.refresh(stream)
    
    return stream


@router.delete("/{stream_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a stream"""
    result = await db.execute(
        select(Stream).where(Stream.id == stream_id)
    )
    stream = result.scalar_one_or_none()
    
    if not stream:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stream {stream_id} not found"
        )
    
    # Can't delete if running
    if stream.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete stream while it's running. Stop it first."
        )
    
    await db.delete(stream)
    await db.commit()


@router.post("/{stream_id}/start", response_model=StreamResponse)
async def start_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Start an ABR stream (starts source + all encoders + packager)"""
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .where(Stream.id == stream_id)
    )
    stream = result.scalar_one_or_none()
    
    if not stream:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stream {stream_id} not found"
        )
    
    if stream.status == StreamStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stream is already running"
        )
    
    # Start the stream
    stream_service = StreamService()
    await stream_service.start_stream(stream, db)
    
    return stream


@router.post("/{stream_id}/stop", response_model=StreamResponse)
async def stop_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Stop an ABR stream"""
    result = await db.execute(
        select(Stream)
        .options(
            selectinload(Stream.source),
            selectinload(Stream.representations).selectinload(Representation.profile)
        )
        .where(Stream.id == stream_id)
    )
    stream = result.scalar_one_or_none()
    
    if not stream:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stream {stream_id} not found"
        )
    
    if stream.status == StreamStatus.STOPPED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stream is already stopped"
        )
    
    # Stop the stream
    stream_service = StreamService()
    await stream_service.stop_stream(stream, db)
    
    return stream
