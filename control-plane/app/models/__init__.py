from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey, Enum, Float, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class StreamStatus(str, PyEnum):
    """Status of a stream"""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    ERROR = "error"
    STOPPING = "stopping"


class EncoderType(str, PyEnum):
    """Type of encoder hardware"""
    NETINT = "netint"
    QSV = "qsv"  # Intel Quick Sync
    CPU = "cpu"
    AUTO = "auto"


class VideoCodec(str, PyEnum):
    """Video codec"""
    H264 = "h264"
    HEVC = "hevc"


class DRMType(str, PyEnum):
    """DRM system"""
    NONE = "none"
    WIDEVINE = "widevine"
    PLAYREADY = "playready"
    BOTH = "both"


class Source(Base):
    """Input source streams (UDP multicast)"""
    __tablename__ = "sources"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    udp_url = Column(String, nullable=False)  # e.g., udp://239.23.1.36:8000
    local_interface = Column(String, nullable=True)  # e.g., 10.200.3.53
    is_interlaced = Column(Boolean, default=True)
    
    # Mezzanine SRT output
    srt_port = Column(Integer, nullable=True)  # Assigned SRT port
    srt_latency = Column(Integer, default=200)  # milliseconds
    
    # Status
    status = Column(Enum(StreamStatus), default=StreamStatus.STOPPED)
    ingest_worker_id = Column(String, nullable=True)  # Docker container ID
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    streams = relationship("Stream", back_populates="source", cascade="all, delete-orphan")


class EncodingProfile(Base):
    """Encoding profile template (resolution, bitrate, codec)"""
    __tablename__ = "encoding_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)  # e.g., "1080p60_5mbps"
    
    # Video settings
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    framerate = Column(String, default="60000/1001")  # Can be "30", "60", "60000/1001"
    video_bitrate = Column(Integer, nullable=False)  # kbps
    video_codec = Column(Enum(VideoCodec), default=VideoCodec.H264)
    
    # Audio settings
    audio_codec = Column(String, default="aac")
    audio_bitrate = Column(Integer, default=128)  # kbps
    audio_channels = Column(Integer, default=6)
    
    # Encoder preference
    encoder_type = Column(Enum(EncoderType), default=EncoderType.AUTO)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class Stream(Base):
    """ABR stream configuration"""
    __tablename__ = "streams"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    
    # Source
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    source = relationship("Source", back_populates="streams")
    
    # DRM Configuration
    drm_type = Column(Enum(DRMType), default=DRMType.NONE)
    
    # Output paths
    output_path = Column(String, nullable=True)  # e.g., /streams/{stream_id}/
    dash_manifest_url = Column(String, nullable=True)
    hls_manifest_url = Column(String, nullable=True)
    
    # Status
    status = Column(Enum(StreamStatus), default=StreamStatus.STOPPED)
    error_message = Column(Text, nullable=True)
    
    # Packaging worker
    packaging_worker_id = Column(String, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    representations = relationship("Representation", back_populates="stream", cascade="all, delete-orphan")


class Representation(Base):
    """Single encoding representation (one bitrate/resolution)"""
    __tablename__ = "representations"
    
    id = Column(Integer, primary_key=True, index=True)
    stream_id = Column(Integer, ForeignKey("streams.id"), nullable=False)
    stream = relationship("Stream", back_populates="representations")
    
    # Encoding profile
    profile_id = Column(Integer, ForeignKey("encoding_profiles.id"), nullable=False)
    profile = relationship("EncodingProfile")
    
    # Assigned encoder worker
    encoder_worker_id = Column(String, nullable=True)  # Docker container ID or worker hostname
    encoder_type_used = Column(Enum(EncoderType), nullable=True)
    
    # Output path for this representation's segments
    output_path = Column(String, nullable=True)
    
    # Status
    status = Column(Enum(StreamStatus), default=StreamStatus.STOPPED)
    error_message = Column(Text, nullable=True)
    
    # Stats (optional, for monitoring)
    current_bitrate = Column(Float, nullable=True)  # Actual bitrate in kbps
    dropped_frames = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class EncoderNode(Base):
    """Physical encoding nodes (machines with encoders)"""
    __tablename__ = "encoder_nodes"
    
    id = Column(Integer, primary_key=True, index=True)
    hostname = Column(String, unique=True, index=True, nullable=False)
    ip_address = Column(String, nullable=False)
    
    # Capabilities
    has_netint = Column(Boolean, default=False)
    netint_device_count = Column(Integer, default=0)
    has_qsv = Column(Boolean, default=False)
    cpu_cores = Column(Integer, default=0)
    
    # Current load
    active_jobs = Column(Integer, default=0)
    max_jobs = Column(Integer, default=10)
    
    # Status
    is_online = Column(Boolean, default=True)
    last_heartbeat = Column(DateTime, default=datetime.utcnow)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
