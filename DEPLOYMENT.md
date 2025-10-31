# StreamForge Deployment Guide

## Prerequisites

### Required Software
- Docker 20.10+
- Docker Compose 2.0+
- Git

### Hardware Requirements

**Control Plane Node** (1 machine)
- 4+ CPU cores
- 8+ GB RAM
- 50+ GB storage
- Network connectivity to all encoder nodes

**Encoder Nodes** (1+ machines)
- For Netint: Netint Quadra cards with drivers installed
- For QSV: Intel CPU with Quick Sync Video support
- For CPU: 16+ cores recommended
- 16+ GB RAM per node
- Network connectivity to control plane and multicast sources

## Deployment Steps

### 1. Control Plane Deployment

**On your control plane server:**

```bash
# Clone the repository
cd /opt
tar -xzf streamforge.tar.gz
cd streamforge

# Configure environment
cp .env.example .env
nano .env  # Edit with your settings

# Key settings to configure:
# - DB_PASSWORD: Choose a strong password
# - SRT_BASE_PORT: Starting port for SRT (default 9000)
# - STREAM_OUTPUT_PATH: Where to store output files
# - WIDEVINE_* / PLAYREADY_*: DRM credentials if using DRM

# Start services
./setup.sh

# Verify control plane is running
curl http://localhost:8000/health
# Should return: {"status": "healthy"}

# Access API documentation
# Open browser: http://<control-plane-ip>:8000/docs
```

### 2. Network Configuration

**Firewall Rules**

Open these ports on the control plane:
- `8000/tcp` - API access
- `8080/tcp` - Stream delivery (nginx)
- `5432/tcp` - PostgreSQL (if nodes need direct access)
- `9000-9100/tcp` - SRT ports (adjust range based on MAX_INGEST_WORKERS)

Open these ports on encoder nodes:
- SSH for management
- Access to control plane API (8000/tcp)
- Access to SRT ports on control plane

**Multicast Routing**

Ensure encoder nodes can receive UDP multicast streams:
```bash
# Add multicast route (example)
ip route add 239.0.0.0/8 dev eth0

# Verify multicast reception
ffprobe udp://239.23.1.36:8000?localaddr=10.200.3.53
```

### 3. Register Encoder Nodes

For each physical machine with encoding hardware:

```bash
# Register the node via API
curl -X POST http://<control-plane-ip>:8000/api/nodes \
  -H 'Content-Type: application/json' \
  -d '{
    "hostname": "encoder-01",
    "ip_address": "10.200.3.10",
    "has_netint": true,
    "netint_device_count": 4,
    "has_qsv": false,
    "cpu_cores": 32,
    "max_jobs": 20
  }'

# Example for QSV node
curl -X POST http://<control-plane-ip>:8000/api/nodes \
  -H 'Content-Type: application/json' \
  -d '{
    "hostname": "encoder-02",
    "ip_address": "10.200.3.11",
    "has_netint": false,
    "has_qsv": true,
    "cpu_cores": 16,
    "max_jobs": 10
  }'
```

**Verify nodes are registered:**
```bash
curl http://<control-plane-ip>:8000/api/nodes | jq
```

### 4. Create Encoding Profiles

**Option A: Use default profiles**
```bash
curl -X POST http://<control-plane-ip>:8000/api/profiles/seed-defaults
```

This creates:
- 1080p60 @ 5 Mbps (H.264)
- 720p60 @ 2.5 Mbps (H.264)
- 480p30 @ 1 Mbps (H.264)
- 1080p60 @ 4 Mbps (HEVC)
- 720p60 @ 2 Mbps (HEVC)

**Option B: Create custom profiles**
```bash
curl -X POST http://<control-plane-ip>:8000/api/profiles \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "2160p60_10mbps_hevc",
    "width": 3840,
    "height": 2160,
    "framerate": "60000/1001",
    "video_bitrate": 10000,
    "video_codec": "hevc",
    "audio_bitrate": 192,
    "audio_channels": 6,
    "encoder_type": "netint"
  }'
```

**List all profiles:**
```bash
curl http://<control-plane-ip>:8000/api/profiles | jq
```

### 5. Add Sources

For each UDP multicast source:

```bash
curl -X POST http://<control-plane-ip>:8000/api/sources \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "channel_1_hd",
    "udp_url": "udp://239.23.1.36:8000",
    "local_interface": "10.200.3.53",
    "is_interlaced": true,
    "srt_latency": 200
  }'
```

**Verify sources:**
```bash
curl http://<control-plane-ip>:8000/api/sources | jq
```

### 6. Create ABR Streams

```bash
# Example: 3-ladder H.264 stream without DRM
curl -X POST http://<control-plane-ip>:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "stream_ch1_h264",
    "source_id": 1,
    "drm_type": "none",
    "profiles": [1, 2, 3]
  }'

# Example: 2-ladder HEVC stream with Widevine + PlayReady
curl -X POST http://<control-plane-ip>:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "stream_ch1_hevc_drm",
    "source_id": 1,
    "drm_type": "both",
    "profiles": [4, 5]
  }'
```

### 7. Start Streams

```bash
# Start a specific stream
curl -X POST http://<control-plane-ip>:8000/api/streams/1/start

# Check stream status
curl http://<control-plane-ip>:8000/api/streams/1 | jq '.status'
```

### 8. Access Streams

Once a stream is running:

**DASH Manifest:**
```
http://<control-plane-ip>:8080/streams/1/output.mpd
```

**HLS Manifest:**
```
http://<control-plane-ip>:8080/streams/1/master.m3u8
```

**Test playback:**
```bash
# Using ffplay (DASH)
ffplay http://<control-plane-ip>:8080/streams/1/output.mpd

# Using ffplay (HLS)
ffplay http://<control-plane-ip>:8080/streams/1/master.m3u8
```

## Scaling Considerations

### For 40+ Concurrent Streams

**Resource Estimation:**

Per stream with 3 representations:
- 1 ingest worker (deinterlace)
- 3 encoding workers
- 1 packaging worker
= 5 workers per stream

For 40 streams: ~200 workers

**Hardware Recommendation:**

With 4 Netint cards (each supporting ~20 concurrent encodes):
- Control plane: 1 server (8-core, 16GB RAM)
- Encoder nodes: 2-3 servers with Netint cards
- Each Netint node: 32-core CPU, 64GB RAM, 4x Netint Quadra

**Storage:**

Estimate ~1 GB per hour per stream for segment storage.
For 40 streams × 24 hours = ~1 TB daily (with retention policy)

Use network storage (NFS/Ceph) mounted at `STREAM_OUTPUT_PATH`

### Load Balancing

The control plane automatically:
1. Distributes jobs across registered encoder nodes
2. Prefers hardware encoders (Netint > QSV > CPU)
3. Tracks node capacity (`active_jobs` vs `max_jobs`)
4. Prevents overloading any single node

**Monitor node utilization:**
```bash
curl http://<control-plane-ip>:8000/api/nodes?only_online=true | jq '.[] | {hostname, active_jobs, max_jobs}'
```

## Monitoring & Maintenance

### Health Checks

```bash
# Control plane health
curl http://<control-plane-ip>:8000/health

# Database connection
docker exec streamforge-postgres-1 pg_isready

# Stream status overview
curl http://<control-plane-ip>:8000/api/streams | jq '.[] | {name, status}'
```

### Logs

```bash
# Control plane logs
docker-compose logs -f control-plane

# All service logs
docker-compose logs -f

# Specific container
docker logs streamforge-control-plane-1
```

### Backup

**Database backup:**
```bash
docker exec streamforge-postgres-1 pg_dump -U streamforge streamforge > backup_$(date +%Y%m%d).sql
```

**Restore:**
```bash
docker exec -i streamforge-postgres-1 psql -U streamforge streamforge < backup_20240101.sql
```

## Troubleshooting

### Stream Won't Start

1. Check source is accessible:
```bash
ffprobe udp://239.23.1.36:8000?localaddr=10.200.3.53
```

2. Check encoder node availability:
```bash
curl http://<control-plane-ip>:8000/api/nodes?only_online=true
```

3. Check logs:
```bash
docker-compose logs control-plane | tail -100
```

4. Check stream error message:
```bash
curl http://<control-plane-ip>:8000/api/streams/1 | jq '.error_message'
```

### No Available Encoder Nodes

**Symptoms:** Stream fails to start with "No available encoder nodes"

**Solutions:**
- Register more nodes
- Increase `max_jobs` on existing nodes
- Check nodes are online: `curl http://<control-plane-ip>:8000/api/nodes`

### SRT Connection Issues

**Symptoms:** Encoding workers can't connect to SRT mezzanine

**Solutions:**
- Verify SRT ports are open on control plane
- Check firewall rules
- Verify source is running: `curl http://<control-plane-ip>:8000/api/sources | jq '.[] | {name, status, srt_port}'`

### High CPU Usage

**Cause:** Too many CPU-based encoders running

**Solutions:**
- Add more Netint or QSV hardware
- Reduce concurrent streams
- Increase `max_jobs` conservatively based on actual CPU capacity

## Production Checklist

Before going live:

- [ ] Change `DB_PASSWORD` from default
- [ ] Configure firewall rules
- [ ] Set up database backups
- [ ] Configure log rotation
- [ ] Set up monitoring/alerting
- [ ] Test failover scenarios
- [ ] Document your specific stream configurations
- [ ] Create runbooks for common operations
- [ ] Set up centralized logging (optional)
- [ ] Configure HTTPS for API (reverse proxy)

## Getting Help

For issues:
1. Check logs: `docker-compose logs -f`
2. Verify configuration: `cat .env`
3. Test API: `curl http://localhost:8000/docs`
4. Check database: `docker exec -it streamforge-postgres-1 psql -U streamforge`

API Documentation: http://localhost:8000/docs
