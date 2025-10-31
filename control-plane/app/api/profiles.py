from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.database import get_db
from app.models import EncodingProfile
from app.schemas import EncodingProfileCreate, EncodingProfileResponse

router = APIRouter()


@router.get("/", response_model=List[EncodingProfileResponse])
async def list_profiles(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all encoding profiles"""
    result = await db.execute(
        select(EncodingProfile).offset(skip).limit(limit)
    )
    profiles = result.scalars().all()
    return profiles


@router.get("/{profile_id}", response_model=EncodingProfileResponse)
async def get_profile(
    profile_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific encoding profile"""
    result = await db.execute(
        select(EncodingProfile).where(EncodingProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoding profile {profile_id} not found"
        )
    
    return profile


@router.post("/", response_model=EncodingProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_profile(
    profile_create: EncodingProfileCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new encoding profile"""
    # Check if name already exists
    result = await db.execute(
        select(EncodingProfile).where(EncodingProfile.name == profile_create.name)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Encoding profile with name '{profile_create.name}' already exists"
        )
    
    profile = EncodingProfile(**profile_create.model_dump())
    
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    
    return profile


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete an encoding profile"""
    result = await db.execute(
        select(EncodingProfile).where(EncodingProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoding profile {profile_id} not found"
        )
    
    # TODO: Check if profile is in use by any active representations
    
    await db.delete(profile)
    await db.commit()


@router.post("/seed-defaults", response_model=List[EncodingProfileResponse])
async def seed_default_profiles(
    db: AsyncSession = Depends(get_db)
):
    """Create a set of common encoding profiles"""
    default_profiles = [
        {
            "name": "1080p60_5mbps_h264",
            "width": 1920,
            "height": 1080,
            "framerate": "60000/1001",
            "video_bitrate": 5000,
            "video_codec": "h264",
            "audio_bitrate": 192,
        },
        {
            "name": "720p60_2.5mbps_h264",
            "width": 1280,
            "height": 720,
            "framerate": "60000/1001",
            "video_bitrate": 2500,
            "video_codec": "h264",
            "audio_bitrate": 128,
        },
        {
            "name": "480p30_1mbps_h264",
            "width": 854,
            "height": 480,
            "framerate": "30",
            "video_bitrate": 1000,
            "video_codec": "h264",
            "audio_bitrate": 96,
        },
        {
            "name": "1080p60_4mbps_hevc",
            "width": 1920,
            "height": 1080,
            "framerate": "60000/1001",
            "video_bitrate": 4000,
            "video_codec": "hevc",
            "audio_bitrate": 192,
        },
        {
            "name": "720p60_2mbps_hevc",
            "width": 1280,
            "height": 720,
            "framerate": "60000/1001",
            "video_bitrate": 2000,
            "video_codec": "hevc",
            "audio_bitrate": 128,
        },
    ]
    
    created_profiles = []
    for profile_data in default_profiles:
        # Check if already exists
        result = await db.execute(
            select(EncodingProfile).where(EncodingProfile.name == profile_data["name"])
        )
        existing = result.scalar_one_or_none()
        
        if not existing:
            profile = EncodingProfile(**profile_data)
            db.add(profile)
            created_profiles.append(profile)
    
    await db.commit()
    
    # Refresh all created profiles
    for profile in created_profiles:
        await db.refresh(profile)
    
    return created_profiles
