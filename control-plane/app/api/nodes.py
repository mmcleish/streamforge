from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime

from app.database import get_db
from app.models import EncoderNode
from app.schemas import EncoderNodeCreate, EncoderNodeUpdate, EncoderNodeResponse

router = APIRouter()


@router.get("/", response_model=List[EncoderNodeResponse])
async def list_nodes(
    skip: int = 0,
    limit: int = 100,
    only_online: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """List all encoder nodes"""
    query = select(EncoderNode)
    
    if only_online:
        query = query.where(EncoderNode.is_online == True)
    
    result = await db.execute(
        query.offset(skip).limit(limit)
    )
    nodes = result.scalars().all()
    return nodes


@router.get("/{node_id}", response_model=EncoderNodeResponse)
async def get_node(
    node_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific encoder node"""
    result = await db.execute(
        select(EncoderNode).where(EncoderNode.id == node_id)
    )
    node = result.scalar_one_or_none()
    
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoder node {node_id} not found"
        )
    
    return node


@router.post("/", response_model=EncoderNodeResponse, status_code=status.HTTP_201_CREATED)
async def register_node(
    node_create: EncoderNodeCreate,
    db: AsyncSession = Depends(get_db)
):
    """Register a new encoder node"""
    # Check if hostname already exists
    result = await db.execute(
        select(EncoderNode).where(EncoderNode.hostname == node_create.hostname)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Encoder node with hostname '{node_create.hostname}' already exists"
        )
    
    node = EncoderNode(
        **node_create.model_dump(),
        is_online=True,
        last_heartbeat=datetime.utcnow()
    )
    
    db.add(node)
    await db.commit()
    await db.refresh(node)
    
    return node


@router.patch("/{node_id}", response_model=EncoderNodeResponse)
async def update_node(
    node_id: int,
    node_update: EncoderNodeUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update an encoder node"""
    result = await db.execute(
        select(EncoderNode).where(EncoderNode.id == node_id)
    )
    node = result.scalar_one_or_none()
    
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoder node {node_id} not found"
        )
    
    # Update fields
    update_data = node_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(node, field, value)
    
    node.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(node)
    
    return node


@router.post("/{node_id}/heartbeat", response_model=EncoderNodeResponse)
async def node_heartbeat(
    node_id: int,
    active_jobs: int,
    db: AsyncSession = Depends(get_db)
):
    """Update node heartbeat (called by worker nodes periodically)"""
    result = await db.execute(
        select(EncoderNode).where(EncoderNode.id == node_id)
    )
    node = result.scalar_one_or_none()
    
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoder node {node_id} not found"
        )
    
    node.last_heartbeat = datetime.utcnow()
    node.active_jobs = active_jobs
    node.is_online = True
    
    await db.commit()
    await db.refresh(node)
    
    return node


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node(
    node_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete an encoder node"""
    result = await db.execute(
        select(EncoderNode).where(EncoderNode.id == node_id)
    )
    node = result.scalar_one_or_none()
    
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoder node {node_id} not found"
        )
    
    # TODO: Check if node has active jobs
    if node.active_jobs > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete node with active jobs"
        )
    
    await db.delete(node)
    await db.commit()
