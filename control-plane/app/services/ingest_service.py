import asyncio
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import Source, StreamStatus
from app.config import settings

logger = logging.getLogger(__name__)


class IngestService:
    """Service for managing ingest workers (deinterlace + SRT output)"""
    
    async def allocate_srt_port(self, db: AsyncSession) -> int:
        """Allocate an available SRT port"""
        # Get all used ports
        result = await db.execute(
            select(Source.srt_port).where(Source.srt_port.isnot(None))
        )
        used_ports = set(row[0] for row in result.all())
        
        # Find next available port
        port = settings.SRT_BASE_PORT
        while port in used_ports:
            port += 1
            
            if port > settings.SRT_BASE_PORT + settings.MAX_INGEST_WORKERS:
                raise Exception("No available SRT ports")
        
        return port
    
    async def start_ingest(self, source: Source, db: AsyncSession):
        """Start an ingest worker for a source"""
        logger.info(f"Starting ingest for source {source.name} (ID: {source.id})")
        
        # Update status
        source.status = StreamStatus.STARTING
        await db.commit()
        
        try:
            # Build FFmpeg command for deinterlace + SRT output
            ffmpeg_cmd = self._build_ingest_command(source)
            
            logger.info(f"Ingest command: {ffmpeg_cmd}")
            
            # In production, this would spawn a Docker container or systemd service
            # For now, we'll simulate it
            # TODO: Implement actual worker spawning
            
            # Simulate container ID
            source.ingest_worker_id = f"ingest-{source.id}-container"
            source.status = StreamStatus.RUNNING
            
            await db.commit()
            
            logger.info(f"Ingest worker started for source {source.name}")
            
        except Exception as e:
            logger.error(f"Failed to start ingest for source {source.name}: {e}")
            source.status = StreamStatus.ERROR
            await db.commit()
            raise
    
    async def stop_ingest(self, source: Source, db: AsyncSession):
        """Stop an ingest worker"""
        logger.info(f"Stopping ingest for source {source.name} (ID: {source.id})")
        
        source.status = StreamStatus.STOPPING
        await db.commit()
        
        try:
            # TODO: Actually stop the Docker container or process
            if source.ingest_worker_id:
                logger.info(f"Would stop container: {source.ingest_worker_id}")
            
            source.ingest_worker_id = None
            source.status = StreamStatus.STOPPED
            
            await db.commit()
            
            logger.info(f"Ingest worker stopped for source {source.name}")
            
        except Exception as e:
            logger.error(f"Failed to stop ingest for source {source.name}: {e}")
            source.status = StreamStatus.ERROR
            await db.commit()
            raise
    
    def _build_ingest_command(self, source: Source) -> str:
        """Build FFmpeg command for ingest worker"""
        cmd_parts = ["ffmpeg"]
        
        # Input
        input_url = source.udp_url
        if source.local_interface:
            # Add localaddr parameter for multicast
            if '?' in input_url:
                input_url += f"&localaddr={source.local_interface}"
            else:
                input_url += f"?localaddr={source.local_interface}"
        
        cmd_parts.extend(["-i", input_url])
        
        # Deinterlace if needed
        if source.is_interlaced:
            cmd_parts.extend(["-vf", "yadif"])
        
        # Maintain frame rate (60000/1001 for 59.94fps)
        cmd_parts.extend(["-r", "60000/1001"])
        
        # Output codec: copy or re-encode slightly for SRT
        # For mezzanine, we want high quality
        cmd_parts.extend([
            "-c:v", "libx264",
            "-preset", "ultrafast",  # Speed over compression
            "-crf", "18",  # High quality
            "-c:a", "aac",
            "-b:a", "192k",
            "-ac", "6"
        ])
        
        # SRT output
        srt_url = f"srt://{settings.SRT_HOST}:{source.srt_port}?mode=listener&latency={source.srt_latency}"
        cmd_parts.extend([
            "-f", "mpegts",
            srt_url
        ])
        
        return " ".join(cmd_parts)
