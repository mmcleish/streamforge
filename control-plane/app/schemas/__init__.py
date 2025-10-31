from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from app.models import StreamStatus, EncoderType, VideoCodec, DRMType


# ============ Source Schemas ============

class SourceCreate(BaseModel):
    name: str = Field(..., description="Unique name for the source")
    udp_url: str = Field(..., description="UDP multicast URL (e.g., udp://239.23.1.36:8000)")
    local_interface: Optional[str] = Field(None, description="Local interface IP for multicast")
    is_interlaced: bool = Field(True, description="Whether source is interlaced")
    srt_latency: int = Field(200, description="SRT latency in milliseconds")


class SourceUpdate(BaseModel):
    name: Optional[str] = None
    udp_url: Optional[str] = None
    local_interface: Optional[str] = None
    is_interlaced: Optional[bool] = None
    srt_latency: Optional[int] = None


class SourceResponse(BaseModel):
    id: int
    name: str
    udp_url: str
    local_interface: Optional[str]
    is_interlaced: bool
    srt_port: Optional[int]
    srt_latency: int
    status: StreamStatus
    ingest_worker_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============ Encoding Profile Schemas ============

class EncodingProfileCreate(BaseModel):
    name: str = Field(..., description="Profile name (e.g., '1080p60_5mbps')")
    width: int = Field(..., ge=128, le=3840)
    height: int = Field(..., ge=128, le=2160)
    framerate: str = Field("60000/1001", description="Framerate (e.g., '30', '60', '60000/1001')")
    video_bitrate: int = Field(..., ge=100, description="Video bitrate in kbps")
    video_codec: VideoCodec = Field(VideoCodec.H264)
    audio_codec: str = Field("aac")
    audio_bitrate: int = Field(128, ge=64, le=512)
    audio_channels: int = Field(6, ge=1, le=8)
    encoder_type: EncoderType = Field(EncoderType.AUTO)


class EncodingProfileResponse(BaseModel):
    id: int
    name: str
    width: int
    height: int
    framerate: str
    video_bitrate: int
    video_codec: VideoCodec
    audio_codec: str
    audio_bitrate: int
    audio_channels: int
    encoder_type: EncoderType
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============ Representation Schemas ============

class RepresentationCreate(BaseModel):
    profile_id: int = Field(..., description="Encoding profile to use")


class RepresentationResponse(BaseModel):
    id: int
    stream_id: int
    profile_id: int
    profile: EncodingProfileResponse
    encoder_worker_id: Optional[str]
    encoder_type_used: Optional[EncoderType]
    output_path: Optional[str]
    status: StreamStatus
    error_message: Optional[str]
    current_bitrate: Optional[float]
    dropped_frames: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============ Stream Schemas ============

class StreamCreate(BaseModel):
    name: str = Field(..., description="Unique stream name")
    source_id: int = Field(..., description="Source ID to use")
    drm_type: DRMType = Field(DRMType.NONE, description="DRM protection")
    profiles: List[int] = Field(..., description="List of encoding profile IDs")


class StreamUpdate(BaseModel):
    name: Optional[str] = None
    drm_type: Optional[DRMType] = None


class StreamResponse(BaseModel):
    id: int
    name: str
    source_id: int
    source: SourceResponse
    drm_type: DRMType
    output_path: Optional[str]
    dash_manifest_url: Optional[str]
    hls_manifest_url: Optional[str]
    status: StreamStatus
    error_message: Optional[str]
    packaging_worker_id: Optional[str]
    representations: List[RepresentationResponse]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============ Encoder Node Schemas ============

class EncoderNodeCreate(BaseModel):
    hostname: str
    ip_address: str
    has_netint: bool = False
    netint_device_count: int = 0
    has_qsv: bool = False
    cpu_cores: int = 0
    max_jobs: int = 10


class EncoderNodeUpdate(BaseModel):
    has_netint: Optional[bool] = None
    netint_device_count: Optional[int] = None
    has_qsv: Optional[bool] = None
    cpu_cores: Optional[int] = None
    max_jobs: Optional[int] = None
    is_online: Optional[bool] = None


class EncoderNodeResponse(BaseModel):
    id: int
    hostname: str
    ip_address: str
    has_netint: bool
    netint_device_count: int
    has_qsv: bool
    cpu_cores: int
    active_jobs: int
    max_jobs: int
    is_online: bool
    last_heartbeat: datetime
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============ Control Schemas ============

class StreamControlRequest(BaseModel):
    action: str = Field(..., description="Action: 'start' or 'stop'")


class BulkStreamControlRequest(BaseModel):
    stream_ids: List[int]
    action: str = Field(..., description="Action: 'start' or 'stop'")
