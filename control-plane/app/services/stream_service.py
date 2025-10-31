import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import Stream, StreamStatus, Representation, EncoderNode, EncoderType
from app.config import settings
from app.services.ingest_service import IngestService

logger = logging.getLogger(__name__)


class StreamService:
    """Service for managing complete ABR streams"""
    
    def __init__(self):
        self.ingest_service = IngestService()
    
    async def start_stream(self, stream: Stream, db: AsyncSession):
        """Start an ABR stream (orchestrates source, encoders, packager)"""
        logger.info(f"Starting stream {stream.name} (ID: {stream.id})")
        
        stream.status = StreamStatus.STARTING
        stream.error_message = None
        await db.commit()
        
        try:
            # Step 1: Ensure source is running
            if stream.source.status != StreamStatus.RUNNING:
                logger.info(f"Starting source {stream.source.name} for stream {stream.name}")
                await self.ingest_service.start_ingest(stream.source, db)
            
            # Step 2: Start all encoding representations
            for rep in stream.representations:
                await self._start_representation(rep, stream, db)
            
            # Step 3: Start packager
            await self._start_packager(stream, db)
            
            # Update stream status
            stream.status = StreamStatus.RUNNING
            stream.output_path = f"{settings.STREAM_OUTPUT_PATH}/{stream.id}"
            stream.dash_manifest_url = f"http://localhost:8080/streams/{stream.id}/output.mpd"
            stream.hls_manifest_url = f"http://localhost:8080/streams/{stream.id}/master.m3u8"
            
            await db.commit()
            
            logger.info(f"Stream {stream.name} started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start stream {stream.name}: {e}")
            stream.status = StreamStatus.ERROR
            stream.error_message = str(e)
            await db.commit()
            raise
    
    async def stop_stream(self, stream: Stream, db: AsyncSession):
        """Stop an ABR stream"""
        logger.info(f"Stopping stream {stream.name} (ID: {stream.id})")
        
        stream.status = StreamStatus.STOPPING
        await db.commit()
        
        try:
            # Stop packager
            if stream.packaging_worker_id:
                logger.info(f"Would stop packager: {stream.packaging_worker_id}")
                stream.packaging_worker_id = None
            
            # Stop all representations
            for rep in stream.representations:
                await self._stop_representation(rep, db)
            
            # Note: We don't stop the source here, as other streams might be using it
            # Source can be stopped manually if needed
            
            stream.status = StreamStatus.STOPPED
            await db.commit()
            
            logger.info(f"Stream {stream.name} stopped successfully")
            
        except Exception as e:
            logger.error(f"Failed to stop stream {stream.name}: {e}")
            stream.status = StreamStatus.ERROR
            stream.error_message = str(e)
            await db.commit()
            raise
    
    async def _start_representation(self, rep: Representation, stream: Stream, db: AsyncSession):
        """Start a single encoding representation"""
        logger.info(f"Starting representation {rep.id} for stream {stream.name}")
        
        rep.status = StreamStatus.STARTING
        await db.commit()
        
        try:
            # Find an available encoder node
            encoder_node = await self._allocate_encoder(rep, db)
            
            # Build encoding command
            ffmpeg_cmd = self._build_encoding_command(rep, stream, encoder_node)
            
            logger.info(f"Encoding command: {ffmpeg_cmd}")
            
            # TODO: Actually spawn encoding worker
            # For now, simulate
            rep.encoder_worker_id = f"encoder-{rep.id}-{encoder_node.hostname}"
            rep.encoder_type_used = self._determine_encoder_type(rep, encoder_node)
            rep.output_path = f"{settings.STREAM_OUTPUT_PATH}/{stream.id}/rep_{rep.id}"
            rep.status = StreamStatus.RUNNING
            
            # Update encoder node load
            encoder_node.active_jobs += 1
            
            await db.commit()
            
            logger.info(f"Representation {rep.id} started on {encoder_node.hostname}")
            
        except Exception as e:
            logger.error(f"Failed to start representation {rep.id}: {e}")
            rep.status = StreamStatus.ERROR
            rep.error_message = str(e)
            await db.commit()
            raise
    
    async def _stop_representation(self, rep: Representation, db: AsyncSession):
        """Stop a single encoding representation"""
        logger.info(f"Stopping representation {rep.id}")
        
        rep.status = StreamStatus.STOPPING
        await db.commit()
        
        try:
            # TODO: Actually stop the worker
            if rep.encoder_worker_id:
                logger.info(f"Would stop encoder: {rep.encoder_worker_id}")
            
            # Update encoder node load
            if rep.encoder_worker_id:
                # Extract hostname from worker_id
                # In real implementation, track this properly
                pass
            
            rep.encoder_worker_id = None
            rep.status = StreamStatus.STOPPED
            
            await db.commit()
            
        except Exception as e:
            logger.error(f"Failed to stop representation {rep.id}: {e}")
            rep.status = StreamStatus.ERROR
            rep.error_message = str(e)
            await db.commit()
            raise
    
    async def _start_packager(self, stream: Stream, db: AsyncSession):
        """Start Shaka Packager for DASH/HLS with DRM"""
        logger.info(f"Starting packager for stream {stream.name}")
        
        # TODO: Build Shaka Packager command
        # This will take all representation outputs and create manifests
        
        # Simulate
        stream.packaging_worker_id = f"packager-{stream.id}"
        
        logger.info(f"Packager started for stream {stream.name}")
    
    async def _allocate_encoder(self, rep: Representation, db: AsyncSession) -> EncoderNode:
        """Find an available encoder node for a representation"""
        # Get all online nodes with capacity
        result = await db.execute(
            select(EncoderNode).where(
                EncoderNode.is_online == True,
                EncoderNode.active_jobs < EncoderNode.max_jobs
            ).order_by(EncoderNode.active_jobs)
        )
        nodes = result.scalars().all()
        
        if not nodes:
            raise Exception("No available encoder nodes")
        
        # Filter by capabilities if profile specifies encoder type
        profile = rep.profile
        
        if profile.encoder_type == EncoderType.NETINT:
            suitable_nodes = [n for n in nodes if n.has_netint]
            if suitable_nodes:
                return suitable_nodes[0]
        
        elif profile.encoder_type == EncoderType.QSV:
            suitable_nodes = [n for n in nodes if n.has_qsv]
            if suitable_nodes:
                return suitable_nodes[0]
        
        elif profile.encoder_type == EncoderType.CPU:
            # Any node can do CPU encoding
            return nodes[0]
        
        else:  # AUTO
            # Prefer Netint > QSV > CPU
            for node in nodes:
                if node.has_netint:
                    return node
            for node in nodes:
                if node.has_qsv:
                    return node
            return nodes[0]
        
        # Fallback to first available
        return nodes[0]
    
    def _determine_encoder_type(self, rep: Representation, node: EncoderNode) -> EncoderType:
        """Determine which encoder type to actually use"""
        profile = rep.profile
        
        if profile.encoder_type == EncoderType.AUTO:
            if node.has_netint:
                return EncoderType.NETINT
            elif node.has_qsv:
                return EncoderType.QSV
            else:
                return EncoderType.CPU
        else:
            return profile.encoder_type
    
    def _build_encoding_command(self, rep: Representation, stream: Stream, node: EncoderNode) -> str:
        """Build FFmpeg encoding command"""
        profile = rep.profile
        encoder_type = self._determine_encoder_type(rep, node)
        
        cmd_parts = ["ffmpeg"]
        
        # Input: SRT from source
        source = stream.source
        srt_input = f"srt://{settings.SRT_HOST}:{source.srt_port}?mode=caller&latency={source.srt_latency}"
        cmd_parts.extend(["-i", srt_input])
        
        # Map streams
        cmd_parts.extend(["-map", "0:v:0", "-map", "0:a:0"])
        
        # Video scaling
        cmd_parts.extend([
            "-vf", f"scale={profile.width}:{profile.height}",
            "-r", profile.framerate
        ])
        
        # Video encoding
        if encoder_type == EncoderType.NETINT:
            if profile.video_codec.value == "h264":
                cmd_parts.extend([
                    "-c:v", "h264_ni_quadra_enc",
                    "-xcoder-params", "RcEnable=1",
                    "-b:v", f"{profile.video_bitrate}k"
                ])
            else:  # hevc
                cmd_parts.extend([
                    "-c:v", "hevc_ni_quadra_enc",
                    "-xcoder-params", "RcEnable=1",
                    "-b:v", f"{profile.video_bitrate}k"
                ])
        
        elif encoder_type == EncoderType.QSV:
            if profile.video_codec.value == "h264":
                cmd_parts.extend([
                    "-c:v", "h264_qsv",
                    "-b:v", f"{profile.video_bitrate}k",
                    "-maxrate", f"{profile.video_bitrate}k",
                    "-bufsize", f"{profile.video_bitrate * 2}k"
                ])
            else:  # hevc
                cmd_parts.extend([
                    "-c:v", "hevc_qsv",
                    "-b:v", f"{profile.video_bitrate}k",
                    "-maxrate", f"{profile.video_bitrate}k",
                    "-bufsize", f"{profile.video_bitrate * 2}k"
                ])
        
        else:  # CPU
            if profile.video_codec.value == "h264":
                cmd_parts.extend([
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-b:v", f"{profile.video_bitrate}k"
                ])
            else:  # hevc
                cmd_parts.extend([
                    "-c:v", "libx265",
                    "-preset", "veryfast",
                    "-b:v", f"{profile.video_bitrate}k"
                ])
        
        # Audio encoding
        cmd_parts.extend([
            "-c:a", profile.audio_codec,
            "-b:a", f"{profile.audio_bitrate}k",
            "-ac", str(profile.audio_channels)
        ])
        
        # Output to MP4 segments
        output_dir = rep.output_path
        cmd_parts.extend([
            "-f", "segment",
            "-segment_time", "6",
            "-segment_format", "mp4",
            f"{output_dir}/segment_%05d.mp4"
        ])
        
        return " ".join(cmd_parts)
