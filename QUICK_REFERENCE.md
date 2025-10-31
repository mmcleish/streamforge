# StreamForge Quick Reference

## Common Commands

### Setup
```bash
./setup.sh                          # First-time setup
docker-compose up -d                # Start all services
docker-compose down                 # Stop all services
docker-compose logs -f control-plane # View logs
```

### API Operations

**Base URL:** `http://localhost:8000`

#### Sources
```bash
# List sources
curl http://localhost:8000/api/sources | jq

# Create source
curl -X POST http://localhost:8000/api/sources \
  -H 'Content-Type: application/json' \
  -d '{"name":"ch1","udp_url":"udp://239.23.1.36:8000","local_interface":"10.200.3.53","is_interlaced":true}'

# Start source
curl -X POST http://localhost:8000/api/sources/1/start

# Stop source
curl -X POST http://localhost:8000/api/sources/1/stop
```

#### Encoding Profiles
```bash
# Seed defaults
curl -X POST http://localhost:8000/api/profiles/seed-defaults

# List profiles
curl http://localhost:8000/api/profiles | jq

# Create custom profile
curl -X POST http://localhost:8000/api/profiles \
  -H 'Content-Type: application/json' \
  -d '{"name":"custom","width":1920,"height":1080,"framerate":"60000/1001","video_bitrate":5000,"video_codec":"h264"}'
```

#### Encoder Nodes
```bash
# List nodes
curl http://localhost:8000/api/nodes | jq

# Register Netint node
curl -X POST http://localhost:8000/api/nodes \
  -H 'Content-Type: application/json' \
  -d '{"hostname":"encoder-01","ip_address":"10.0.0.10","has_netint":true,"netint_device_count":4,"cpu_cores":32,"max_jobs":20}'

# Register QSV node
curl -X POST http://localhost:8000/api/nodes \
  -H 'Content-Type: application/json' \
  -d '{"hostname":"encoder-02","ip_address":"10.0.0.11","has_qsv":true,"cpu_cores":16,"max_jobs":10}'
```

#### Streams
```bash
# List streams
curl http://localhost:8000/api/streams | jq

# Create stream (3 representations, no DRM)
curl -X POST http://localhost:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{"name":"stream1","source_id":1,"drm_type":"none","profiles":[1,2,3]}'

# Create stream with DRM
curl -X POST http://localhost:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{"name":"stream2","source_id":1,"drm_type":"both","profiles":[1,2]}'

# Start stream
curl -X POST http://localhost:8000/api/streams/1/start

# Stop stream
curl -X POST http://localhost:8000/api/streams/1/stop

# Get stream details
curl http://localhost:8000/api/streams/1 | jq

# Check stream status
curl http://localhost:8000/api/streams/1 | jq '.status'
```

## Stream URLs

After starting a stream:

**DASH:** `http://localhost:8080/streams/{stream_id}/output.mpd`
**HLS:** `http://localhost:8080/streams/{stream_id}/master.m3u8`

## Testing Playback

```bash
# Test with ffplay (DASH)
ffplay http://localhost:8080/streams/1/output.mpd

# Test with ffplay (HLS)
ffplay http://localhost:8080/streams/1/master.m3u8

# Test source multicast
ffprobe udp://239.23.1.36:8000?localaddr=10.200.3.53
```

## Status Checks

```bash
# API health
curl http://localhost:8000/health

# Database
docker exec streamforge-postgres-1 pg_isready

# All streams status
curl http://localhost:8000/api/streams | jq '.[] | {name, status}'

# All sources status
curl http://localhost:8000/api/sources | jq '.[] | {name, status, srt_port}'

# Node utilization
curl http://localhost:8000/api/nodes | jq '.[] | {hostname, active_jobs, max_jobs, is_online}'
```

## Troubleshooting

```bash
# View logs
docker-compose logs -f

# View specific service
docker-compose logs -f control-plane

# Check container status
docker-compose ps

# Restart control plane
docker-compose restart control-plane

# Full restart
docker-compose down && docker-compose up -d

# Database shell
docker exec -it streamforge-postgres-1 psql -U streamforge streamforge
```

## Configuration Files

- `.env` - Environment variables
- `docker-compose.yml` - Service definitions
- `control-plane/alembic.ini` - Database migration config

## API Documentation

Interactive Swagger UI: `http://localhost:8000/docs`
ReDoc: `http://localhost:8000/redoc`

## Default Ports

- `8000` - Control Plane API
- `8080` - nginx (stream delivery)
- `5432` - PostgreSQL
- `6379` - Redis
- `9000+` - SRT streams (configurable)

## Workflow Example

```bash
# 1. Start services
./setup.sh

# 2. Create defaults
curl -X POST http://localhost:8000/api/profiles/seed-defaults

# 3. Register encoder
curl -X POST http://localhost:8000/api/nodes \
  -H 'Content-Type: application/json' \
  -d '{"hostname":"encoder-01","ip_address":"10.0.0.10","has_netint":true,"netint_device_count":4,"max_jobs":20}'

# 4. Add source
curl -X POST http://localhost:8000/api/sources \
  -H 'Content-Type: application/json' \
  -d '{"name":"ch1","udp_url":"udp://239.23.1.36:8000","local_interface":"10.200.3.53","is_interlaced":true}'

# 5. Create stream
curl -X POST http://localhost:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{"name":"test","source_id":1,"drm_type":"none","profiles":[1,2,3]}'

# 6. Start stream
curl -X POST http://localhost:8000/api/streams/1/start

# 7. Play stream
ffplay http://localhost:8080/streams/1/output.mpd
```

## Database Operations

```bash
# Backup
docker exec streamforge-postgres-1 pg_dump -U streamforge streamforge > backup.sql

# Restore
docker exec -i streamforge-postgres-1 psql -U streamforge streamforge < backup.sql

# Run migrations
docker exec streamforge-control-plane-1 alembic upgrade head

# Rollback migration
docker exec streamforge-control-plane-1 alembic downgrade -1
```

## Environment Variables (Key Ones)

```bash
DB_PASSWORD=changeme                  # Database password
SRT_BASE_PORT=9000                    # Starting SRT port
STREAM_OUTPUT_PATH=/mnt/streams       # Output directory
MAX_ENCODING_WORKERS=100              # Max concurrent encoders
WIDEVINE_KEY_SERVER=https://...       # Widevine DRM server
PLAYREADY_TEST_SERVER=https://...     # PlayReady DRM server
```

## File Locations

- Streams: `/mnt/streams/{stream_id}/`
- Logs: `docker-compose logs`
- Config: `.env`
- Database: Docker volume `postgres_data`

## Support & Documentation

- Full README: `README.md`
- Deployment Guide: `DEPLOYMENT.md`
- Project Summary: `PROJECT_SUMMARY.md`
- API Docs: http://localhost:8000/docs
