# StreamForge - Installation Guide

## Package Contents

You have downloaded `streamforge.tar.gz` which contains:
- Complete control plane API (FastAPI + PostgreSQL)
- Database models and migrations
- Docker Compose configuration
- nginx for stream delivery
- Comprehensive documentation

## Installation

### Step 1: Extract

```bash
# Extract to your desired location
cd /opt  # or wherever you want to install
tar -xzf streamforge.tar.gz
cd streamforge
```

### Step 2: Configure

```bash
# Copy environment template
cp .env.example .env

# Edit configuration (use your preferred editor)
nano .env
```

**Key settings to review:**
- `DB_PASSWORD` - Change from default
- `SRT_BASE_PORT` - Starting port for SRT (default 9000 is usually fine)
- `STREAM_OUTPUT_PATH` - Where stream files will be stored
- DRM settings - Use defaults for testing, or add your own keys

### Step 3: Deploy

```bash
# Make setup script executable
chmod +x setup.sh

# Run setup (starts all services)
./setup.sh
```

This will:
1. Start PostgreSQL database
2. Start Redis
3. Run database migrations
4. Start the control plane API
5. Start nginx

### Step 4: Verify

```bash
# Check health
curl http://localhost:8000/health
# Should return: {"status":"healthy"}

# View API documentation
open http://localhost:8000/docs
# Or visit in browser: http://localhost:8000/docs
```

## Post-Installation

### 1. Seed Default Profiles

```bash
curl -X POST http://localhost:8000/api/profiles/seed-defaults
```

### 2. Register Your Encoder Nodes

For each machine that will do encoding:

```bash
# Example: Netint node
curl -X POST http://localhost:8000/api/nodes \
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
```

### 3. Add Your Sources

```bash
curl -X POST http://localhost:8000/api/sources \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "channel_1",
    "udp_url": "udp://239.23.1.36:8000",
    "local_interface": "10.200.3.53",
    "is_interlaced": true,
    "srt_latency": 200
  }'
```

### 4. Create Your First Stream

```bash
# List available profiles
curl http://localhost:8000/api/profiles | jq '.[] | {id, name}'

# Create a 3-ladder ABR stream
curl -X POST http://localhost:8000/api/streams \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "my_first_stream",
    "source_id": 1,
    "drm_type": "none",
    "profiles": [1, 2, 3]
  }'

# Start the stream
curl -X POST http://localhost:8000/api/streams/1/start
```

## Accessing Your Streams

Once a stream is running:

**DASH:**
```
http://localhost:8080/streams/1/output.mpd
```

**HLS:**
```
http://localhost:8080/streams/1/master.m3u8
```

**Test with ffplay:**
```bash
ffplay http://localhost:8080/streams/1/output.mpd
```

## Documentation

Inside the extracted folder:

- `README.md` - Full project documentation
- `DEPLOYMENT.md` - Production deployment guide
- `PROJECT_SUMMARY.md` - Architecture overview
- `QUICK_REFERENCE.md` - Command cheat sheet

## Troubleshooting

### Services Won't Start

```bash
# Check Docker is running
docker ps

# Check logs
docker-compose logs -f
```

### Can't Access API

```bash
# Check if control plane is running
docker-compose ps

# Check port 8000 is not in use
netstat -tuln | grep 8000

# Check firewall
sudo ufw status
```

### Database Issues

```bash
# Check PostgreSQL
docker exec streamforge-postgres-1 pg_isready -U streamforge

# View logs
docker-compose logs postgres
```

## Next Steps

1. **Read the documentation** - Start with README.md
2. **Configure your sources** - Add all your UDP multicast streams
3. **Create encoding profiles** - Match your quality requirements
4. **Register encoder nodes** - Add all your hardware
5. **Create streams** - Start generating ABR outputs
6. **Monitor** - Use the API to check status

## Getting Help

- API Documentation: http://localhost:8000/docs
- Check logs: `docker-compose logs -f`
- Verify setup: `docker-compose ps`

## Uninstallation

```bash
# Stop and remove containers
docker-compose down

# Remove volumes (THIS DELETES DATA)
docker-compose down -v

# Remove files
cd .. && rm -rf streamforge/
```

## Upgrading

When a new version is released:

```bash
# Stop services
docker-compose down

# Backup database
docker exec streamforge-postgres-1 pg_dump -U streamforge streamforge > backup.sql

# Extract new version
tar -xzf streamforge-new.tar.gz

# Copy your .env
cp streamforge-old/.env streamforge/.env

# Start new version
cd streamforge && ./setup.sh
```

---

**You're all set!** The control plane is now ready to manage your ABR streams.

For detailed production deployment, see `DEPLOYMENT.md`.
For quick commands, see `QUICK_REFERENCE.md`.
