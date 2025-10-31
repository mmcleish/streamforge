# StreamForge

**StreamForge** is a multi-tier ABR (Adaptive Bitrate) stream generation and management system designed for device testing. It transforms live interlaced UDP multicast streams into DASH/HLS outputs with optional DRM (Widevine/PlayReady) protection, leveraging distributed hardware encoding (Netint FPGA, Intel QSV, CPU).

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Control Plane (FastAPI + PostgreSQL)                   │
│  - REST API for stream management                        │
│  - Worker orchestration                                  │
│  - Job scheduling                                        │
└────────────────┬────────────────────────────────────────┘
                 │
    ┌────────────┴────────────┬─────────────────┐
    │                         │                 │
┌───▼────────┐    ┌──────────▼──────┐   ┌─────▼──────────┐
│ Ingest     │    │ Encoding Farm    │   │ Packaging      │
│ Workers    │───▶│ (Netint/QSV/CPU) │──▶│ & DRM          │
│            │    │                  │   │                │
│ Deinterlace│    │ Multiple Reps    │   │ DASH/HLS       │
│ → SRT      │    │ H.264/HEVC       │   │ Shaka Packager │
└────────────┘    └──────────────────┘   └────────┬───────┘
                                                   │
                                          ┌────────▼───────┐
                                          │ nginx          │
                                          │ Serve Streams  │
                                          └────────────────┘
```

### Components

1. **Control Plane** - FastAPI-based REST API
   - Manages sources, streams, encoding profiles, encoder nodes
   - Orchestrates the entire pipeline
   - PostgreSQL database for configuration

2. **Ingest Workers** - FFmpeg-based deinterlacing
   - Takes interlaced UDP multicast input
   - Deinterlaces and outputs progressive video via SRT
   - One worker per source stream

3. **Encoding Farm** - Distributed encoding workers
   - Pulls from SRT mezzanine
   - Encodes to multiple representations (bitrates/resolutions)
   - Supports Netint FPGA, Intel QSV, CPU encoding
   - Automatic hardware allocation

4. **Packaging Workers** - Shaka Packager
   - Takes encoded representations
   - Creates DASH/HLS manifests
   - Applies DRM encryption (Widevine/PlayReady)

5. **nginx** - Stream delivery
   - Serves DASH manifests (.mpd)
   - Serves HLS manifests (.m3u8)
   - Serves media segments

## Quick Start

### Prerequisites

- Docker & Docker Compose
- For hardware encoding:
  - Netint Quadra cards with drivers
  - Intel GPUs with QSV support
  - Sufficient CPU cores for CPU encoding

### 1. Clone and Setup

```bash
git clone <your-repo-url> streamforge
cd streamforge
cp .env.example .env
# Edit .env with your configuration
```

### 2. Start the Control Plane

```bash
docker-compose up -d postgres redis control-plane nginx
```

The API will be available at `http://localhost:8000`
API docs: `http://localhost:8000/docs`

### 3. Register Encoder Nodes

Each physical machine with encoding hardware must register:

```bash
curl -X POST http://localhost:8000/api/nodes \
  -H "Content-Type: application/json" \
  -d '{
    "hostname": "encoder-01",
    "ip_address": "10.200.3.10",
    "has_netint": true,
    "netint_device_count": 4,
    "has_qsv": false,
    "cpu_cores": 32,
    "max_jobs": 20
  }'
```

### 4. Create Encoding Profiles

Seed default profiles:

```bash
curl -X POST http://localhost:8000/api/profiles/seed-defaults
```

Or create custom profiles:

```bash
curl -X POST http://localhost:8000/api/profiles \
  -H "Content-Type: application/json" \
  -d '{
    "name": "1080p60_5mbps_h264",
    "width": 1920,
    "height": 1080,
    "framerate": "60000/1001",
    "video_bitrate": 5000,
    "video_codec": "h264",
    "audio_bitrate": 192,
    "audio_channels": 6,
    "encoder_type": "auto"
  }'
```

### 5. Add a Source

```bash
curl -X POST http://localhost:8000/api/sources \
  -H "Content-Type: application/json" \
  -d '{
    "name": "ch1_1080i",
    "udp_url": "udp://239.23.1.36:8000",
    "local_interface": "10.200.3.53",
    "is_interlaced": true,
    "srt_latency": 200
  }'
```

### 6. Create an ABR Stream

```bash
curl -X POST http://localhost:8000/api/streams \
  -H "Content-Type: application/json" \
  -d '{
    "name": "test_stream_1",
    "source_id": 1,
    "drm_type": "both",
    "profiles": [1, 2, 3]
  }'
```

### 7. Start the Stream

```bash
curl -X POST http://localhost:8000/api/streams/1/start
```

### 8. Access the Stream

- DASH: `http://localhost:8080/streams/1/output.mpd`
- HLS: `http://localhost:8080/streams/1/master.m3u8`

## API Reference

### Sources

- `GET /api/sources` - List all sources
- `POST /api/sources` - Create a source
- `GET /api/sources/{id}` - Get source details
- `PATCH /api/sources/{id}` - Update source
- `DELETE /api/sources/{id}` - Delete source
- `POST /api/sources/{id}/start` - Start ingest worker
- `POST /api/sources/{id}/stop` - Stop ingest worker

### Streams

- `GET /api/streams` - List all streams
- `POST /api/streams` - Create a stream
- `GET /api/streams/{id}` - Get stream details
- `PATCH /api/streams/{id}` - Update stream
- `DELETE /api/streams/{id}` - Delete stream
- `POST /api/streams/{id}/start` - Start stream
- `POST /api/streams/{id}/stop` - Stop stream

### Encoding Profiles

- `GET /api/profiles` - List all profiles
- `POST /api/profiles` - Create a profile
- `POST /api/profiles/seed-defaults` - Create default profiles
- `GET /api/profiles/{id}` - Get profile details
- `DELETE /api/profiles/{id}` - Delete profile

### Encoder Nodes

- `GET /api/nodes` - List all nodes
- `POST /api/nodes` - Register a node
- `GET /api/nodes/{id}` - Get node details
- `PATCH /api/nodes/{id}` - Update node
- `POST /api/nodes/{id}/heartbeat` - Node heartbeat
- `DELETE /api/nodes/{id}` - Delete node

## Configuration

### Environment Variables

See `.env.example` for all available options.

Key settings:

- `DB_PASSWORD` - PostgreSQL password
- `SRT_BASE_PORT` - Starting port for SRT streams (default: 9000)
- `STREAM_OUTPUT_PATH` - Where to store output files
- `MAX_ENCODING_WORKERS` - Maximum concurrent encoding jobs
- DRM test credentials (Widevine/PlayReady)

### Hardware Encoding

#### Netint Quadra

Requires:
- Netint drivers installed on encoder nodes
- FFmpeg compiled with Netint support
- `/dev/transcoder*` devices accessible

Set `encoder_type: "netint"` in profiles or use `"auto"` for automatic selection.

#### Intel QSV

Requires:
- Intel GPU with QSV support
- FFmpeg compiled with `--enable-libmfx`
- `/dev/dri/renderD*` devices accessible

Set `encoder_type: "qsv"` in profiles.

#### CPU Encoding

Always available as fallback. Uses libx264/libx265.

Set `encoder_type: "cpu"` in profiles.

## Development

### Project Structure

```
streamforge/
├── control-plane/          # FastAPI application
│   ├── app/
│   │   ├── api/           # REST endpoints
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   └── services/      # Business logic
│   └── alembic/           # Database migrations
├── ingest-worker/          # Deinterlace workers (TODO)
├── encoding-worker/        # Encoding workers (TODO)
├── packaging-worker/       # Packaging workers (TODO)
├── nginx/                  # Stream delivery
└── docker-compose.yml
```

### Running Locally

```bash
# Start dependencies
docker-compose up -d postgres redis

# Run control plane in development mode
cd control-plane
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Database Migrations

```bash
cd control-plane

# Create a new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Roadmap

### Phase 1: Core API (Current)
- ✅ Database models
- ✅ REST API endpoints
- ✅ Basic orchestration logic
- ⏳ Worker implementation (Docker containers)

### Phase 2: Workers
- ⏳ Ingest worker (FFmpeg deinterlace → SRT)
- ⏳ Encoding worker (FFmpeg with hardware support)
- ⏳ Packaging worker (Shaka Packager with DRM)

### Phase 3: Dashboard
- ⏳ React web UI
- ⏳ Real-time monitoring (WebSocket)
- ⏳ Stream creation wizard
- ⏳ Health status dashboard

### Phase 4: Advanced Features
- ⏳ Automatic failover
- ⏳ Load balancing optimization
- ⏳ Metrics and analytics
- ⏳ Alert system
- ⏳ Multi-region support

## Testing

Currently, this is **Phase 1** - the API and database layer are implemented but workers are simulated.

To test the API:

```bash
# Start the stack
docker-compose up -d

# Check health
curl http://localhost:8000/health

# Explore the API docs
open http://localhost:8000/docs
```

## License

[Your License Here]

## Contributing

[Your contribution guidelines]

## Support

For issues, questions, or feature requests, please open an issue on GitHub.
