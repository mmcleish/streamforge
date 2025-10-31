#!/bin/bash

# StreamForge - Getting Started Script
# This script helps you get StreamForge up and running quickly

set -e

echo "=================================="
echo "StreamForge Setup"
echo "=================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "✓ .env created. Please review and update it with your settings."
    echo ""
fi

echo "Starting StreamForge services..."
docker-compose up -d postgres redis

echo ""
echo "Waiting for PostgreSQL to be ready..."
sleep 5

echo "Starting control plane..."
docker-compose up -d control-plane

echo ""
echo "Waiting for control plane to be ready..."
sleep 5

echo "Starting nginx..."
docker-compose up -d nginx

echo ""
echo "=================================="
echo "StreamForge is ready!"
echo "=================================="
echo ""
echo "Services:"
echo "  - Control Plane API: http://localhost:8000"
echo "  - API Documentation: http://localhost:8000/docs"
echo "  - Stream Output: http://localhost:8080/streams/"
echo ""
echo "Quick start commands:"
echo ""
echo "1. Seed default encoding profiles:"
echo "   curl -X POST http://localhost:8000/api/profiles/seed-defaults"
echo ""
echo "2. Register an encoder node:"
echo "   curl -X POST http://localhost:8000/api/nodes \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"hostname\":\"encoder-01\",\"ip_address\":\"10.200.3.10\",\"has_netint\":true,\"netint_device_count\":4,\"cpu_cores\":32,\"max_jobs\":20}'"
echo ""
echo "3. Add a source:"
echo "   curl -X POST http://localhost:8000/api/sources \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"name\":\"ch1_1080i\",\"udp_url\":\"udp://239.23.1.36:8000\",\"local_interface\":\"10.200.3.53\",\"is_interlaced\":true}'"
echo ""
echo "4. Create a stream:"
echo "   curl -X POST http://localhost:8000/api/streams \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"name\":\"test_stream\",\"source_id\":1,\"drm_type\":\"none\",\"profiles\":[1,2,3]}'"
echo ""
echo "5. Start the stream:"
echo "   curl -X POST http://localhost:8000/api/streams/1/start"
echo ""
echo "To view logs:"
echo "  docker-compose logs -f control-plane"
echo ""
echo "To stop all services:"
echo "  docker-compose down"
echo ""
