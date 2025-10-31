"""Initial schema

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE streamstatus AS ENUM ('stopped', 'starting', 'running', 'error', 'stopping')")
    op.execute("CREATE TYPE encodertype AS ENUM ('netint', 'qsv', 'cpu', 'auto')")
    op.execute("CREATE TYPE videocodec AS ENUM ('h264', 'hevc')")
    op.execute("CREATE TYPE drmtype AS ENUM ('none', 'widevine', 'playready', 'both')")
    
    # Create sources table
    op.create_table(
        'sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('udp_url', sa.String(), nullable=False),
        sa.Column('local_interface', sa.String(), nullable=True),
        sa.Column('is_interlaced', sa.Boolean(), nullable=True),
        sa.Column('srt_port', sa.Integer(), nullable=True),
        sa.Column('srt_latency', sa.Integer(), nullable=True),
        sa.Column('status', sa.Enum('stopped', 'starting', 'running', 'error', 'stopping', name='streamstatus'), nullable=True),
        sa.Column('ingest_worker_id', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_sources_id'), 'sources', ['id'], unique=False)
    op.create_index(op.f('ix_sources_name'), 'sources', ['name'], unique=True)
    
    # Create encoding_profiles table
    op.create_table(
        'encoding_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.Column('framerate', sa.String(), nullable=True),
        sa.Column('video_bitrate', sa.Integer(), nullable=False),
        sa.Column('video_codec', sa.Enum('h264', 'hevc', name='videocodec'), nullable=True),
        sa.Column('audio_codec', sa.String(), nullable=True),
        sa.Column('audio_bitrate', sa.Integer(), nullable=True),
        sa.Column('audio_channels', sa.Integer(), nullable=True),
        sa.Column('encoder_type', sa.Enum('netint', 'qsv', 'cpu', 'auto', name='encodertype'), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_encoding_profiles_id'), 'encoding_profiles', ['id'], unique=False)
    op.create_index(op.f('ix_encoding_profiles_name'), 'encoding_profiles', ['name'], unique=True)
    
    # Create encoder_nodes table
    op.create_table(
        'encoder_nodes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('hostname', sa.String(), nullable=False),
        sa.Column('ip_address', sa.String(), nullable=False),
        sa.Column('has_netint', sa.Boolean(), nullable=True),
        sa.Column('netint_device_count', sa.Integer(), nullable=True),
        sa.Column('has_qsv', sa.Boolean(), nullable=True),
        sa.Column('cpu_cores', sa.Integer(), nullable=True),
        sa.Column('active_jobs', sa.Integer(), nullable=True),
        sa.Column('max_jobs', sa.Integer(), nullable=True),
        sa.Column('is_online', sa.Boolean(), nullable=True),
        sa.Column('last_heartbeat', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_encoder_nodes_id'), 'encoder_nodes', ['id'], unique=False)
    op.create_index(op.f('ix_encoder_nodes_hostname'), 'encoder_nodes', ['hostname'], unique=True)
    
    # Create streams table
    op.create_table(
        'streams',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('source_id', sa.Integer(), nullable=False),
        sa.Column('drm_type', sa.Enum('none', 'widevine', 'playready', 'both', name='drmtype'), nullable=True),
        sa.Column('output_path', sa.String(), nullable=True),
        sa.Column('dash_manifest_url', sa.String(), nullable=True),
        sa.Column('hls_manifest_url', sa.String(), nullable=True),
        sa.Column('status', sa.Enum('stopped', 'starting', 'running', 'error', 'stopping', name='streamstatus'), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('packaging_worker_id', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_streams_id'), 'streams', ['id'], unique=False)
    op.create_index(op.f('ix_streams_name'), 'streams', ['name'], unique=True)
    
    # Create representations table
    op.create_table(
        'representations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('stream_id', sa.Integer(), nullable=False),
        sa.Column('profile_id', sa.Integer(), nullable=False),
        sa.Column('encoder_worker_id', sa.String(), nullable=True),
        sa.Column('encoder_type_used', sa.Enum('netint', 'qsv', 'cpu', 'auto', name='encodertype'), nullable=True),
        sa.Column('output_path', sa.String(), nullable=True),
        sa.Column('status', sa.Enum('stopped', 'starting', 'running', 'error', 'stopping', name='streamstatus'), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('current_bitrate', sa.Float(), nullable=True),
        sa.Column('dropped_frames', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['profile_id'], ['encoding_profiles.id'], ),
        sa.ForeignKeyConstraint(['stream_id'], ['streams.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_representations_id'), 'representations', ['id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_representations_id'), table_name='representations')
    op.drop_table('representations')
    op.drop_index(op.f('ix_streams_name'), table_name='streams')
    op.drop_index(op.f('ix_streams_id'), table_name='streams')
    op.drop_table('streams')
    op.drop_index(op.f('ix_encoder_nodes_hostname'), table_name='encoder_nodes')
    op.drop_index(op.f('ix_encoder_nodes_id'), table_name='encoder_nodes')
    op.drop_table('encoder_nodes')
    op.drop_index(op.f('ix_encoding_profiles_name'), table_name='encoding_profiles')
    op.drop_index(op.f('ix_encoding_profiles_id'), table_name='encoding_profiles')
    op.drop_table('encoding_profiles')
    op.drop_index(op.f('ix_sources_name'), table_name='sources')
    op.drop_index(op.f('ix_sources_id'), table_name='sources')
    op.drop_table('sources')
    
    op.execute("DROP TYPE IF EXISTS drmtype")
    op.execute("DROP TYPE IF EXISTS videocodec")
    op.execute("DROP TYPE IF EXISTS encodertype")
    op.execute("DROP TYPE IF EXISTS streamstatus")
