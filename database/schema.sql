-- RTNAi Database Schema
-- ======================
-- PostgreSQL + PostGIS database schema for RTNAi navigation app

-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- For text search

-- ============================================
-- User Management Tables
-- ============================================

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE,
    phone VARCHAR(20) UNIQUE,
    display_name VARCHAR(100),
    avatar_url VARCHAR(500),
    auth_provider VARCHAR(50) DEFAULT 'email',  -- email, google, phone
    is_active BOOLEAN DEFAULT TRUE,
    is_premium BOOLEAN DEFAULT FALSE,
    preferences JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_login_at TIMESTAMP WITH TIME ZONE
);

-- User sessions
CREATE TABLE IF NOT EXISTS user_sessions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_token VARCHAR(500) NOT NULL,
    device_info JSONB DEFAULT '{}',
    ip_address INET,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- User preferences
CREATE TABLE IF NOT EXISTS user_preferences (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    preference_key VARCHAR(100) NOT NULL,
    preference_value JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, preference_key)
);

-- ============================================
-- Navigation Session Tables
-- ============================================

-- Navigation sessions
CREATE TABLE IF NOT EXISTS navigation_sessions (
    id SERIAL PRIMARY KEY,
    uuid UUID DEFAULT gen_random_uuid() UNIQUE NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    
    -- Origin/Destination as PostGIS points
    origin_point GEOMETRY(Point, 4326) NOT NULL,
    origin_name VARCHAR(500),
    origin_address TEXT,
    
    destination_point GEOMETRY(Point, 4326) NOT NULL,
    destination_name VARCHAR(500),
    destination_address TEXT,
    
    -- Waypoints stored as array
    waypoints JSONB DEFAULT '[]',
    
    -- Route data
    route_polyline TEXT,  -- Encoded polyline
    route_geometry GEOMETRY(LineString, 4326),
    route_distance_m FLOAT,
    route_duration_s FLOAT,
    
    -- Session state
    status VARCHAR(50) DEFAULT 'planned',  -- planned, active, completed, cancelled
    route_type VARCHAR(50) DEFAULT 'balanced',  -- fastest, shortest, balanced
    preferences JSONB DEFAULT '{}',
    
    -- Timestamps
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Route history
CREATE TABLE IF NOT EXISTS route_history (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES navigation_sessions(id) ON DELETE CASCADE,
    version INTEGER NOT NULL DEFAULT 1,
    
    -- Route data snapshot
    route_polyline TEXT,
    route_geometry GEOMETRY(LineString, 4326),
    route_distance_m FLOAT,
    route_duration_s FLOAT,
    
    -- Metadata
    recalculation_reason VARCHAR(100),  -- initial, deviation, user_request, traffic
    computed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(session_id, version)
);

-- Location tracking (breadcrumbs)
CREATE TABLE IF NOT EXISTS location_breadcrumbs (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES navigation_sessions(id) ON DELETE CASCADE,
    
    point GEOMETRY(Point, 4326) NOT NULL,
    altitude_m FLOAT,
    speed_mps FLOAT,
    heading FLOAT,
    accuracy_m FLOAT,
    
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- Saved Places Tables
-- ============================================

-- Saved places / favorites
CREATE TABLE IF NOT EXISTS saved_places (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    name VARCHAR(200) NOT NULL,
    place_type VARCHAR(50) DEFAULT 'custom',  -- home, work, favorite, custom
    point GEOMETRY(Point, 4326) NOT NULL,
    address TEXT,
    
    -- Additional metadata
    notes TEXT,
    icon VARCHAR(50),
    is_frequent BOOLEAN DEFAULT FALSE,
    visit_count INTEGER DEFAULT 0,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Recent searches
CREATE TABLE IF NOT EXISTS recent_searches (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    device_id VARCHAR(200),  -- For anonymous users
    
    search_query TEXT NOT NULL,
    result_point GEOMETRY(Point, 4326),
    result_name VARCHAR(500),
    result_address TEXT,
    
    searched_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- Traffic and Road Data Tables
-- ============================================

-- Traffic penalties (real-time weights)
CREATE TABLE IF NOT EXISTS traffic_penalties (
    id SERIAL PRIMARY KEY,
    
    -- Road segment identification
    osm_way_id BIGINT,
    edge_from_node BIGINT,
    edge_to_node BIGINT,
    segment_geometry GEOMETRY(LineString, 4326),
    
    -- Penalty data
    penalty_multiplier FLOAT DEFAULT 1.0,
    congestion_level VARCHAR(20),  -- free, light, moderate, heavy, severe
    speed_ratio FLOAT,  -- actual/max speed
    
    -- Source and validity
    source VARCHAR(50) DEFAULT 'calculated',  -- calculated, external, user_report
    valid_from TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    valid_until TIMESTAMP WITH TIME ZONE,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Road metadata (enhanced OSM data)
CREATE TABLE IF NOT EXISTS road_metadata (
    id SERIAL PRIMARY KEY,
    osm_way_id BIGINT UNIQUE NOT NULL,
    
    -- Road properties
    name VARCHAR(500),
    name_local VARCHAR(500),
    highway_type VARCHAR(50),
    surface VARCHAR(50),
    max_speed INTEGER,  -- km/h
    lanes INTEGER,
    oneway BOOLEAN DEFAULT FALSE,
    
    -- Geometry
    geometry GEOMETRY(LineString, 4326),
    length_m FLOAT,
    
    -- Additional attributes
    toll BOOLEAN DEFAULT FALSE,
    tunnel BOOLEAN DEFAULT FALSE,
    bridge BOOLEAN DEFAULT FALSE,
    
    -- Metadata
    tags JSONB DEFAULT '{}',
    last_updated TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Traffic incidents
CREATE TABLE IF NOT EXISTS traffic_incidents (
    id SERIAL PRIMARY KEY,
    
    -- Location
    point GEOMETRY(Point, 4326) NOT NULL,
    affected_area GEOMETRY(Polygon, 4326),
    affected_roads JSONB DEFAULT '[]',  -- Array of OSM way IDs
    
    -- Incident details
    incident_type VARCHAR(50) NOT NULL,  -- accident, construction, closure, event
    severity VARCHAR(20) DEFAULT 'moderate',  -- minor, moderate, major, severe
    description TEXT,
    
    -- Timing
    start_time TIMESTAMP WITH TIME ZONE NOT NULL,
    end_time TIMESTAMP WITH TIME ZONE,
    is_active BOOLEAN DEFAULT TRUE,
    
    -- Source
    source VARCHAR(50) DEFAULT 'user_report',
    source_id VARCHAR(200),
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- Analytics Tables
-- ============================================

-- Route analytics
CREATE TABLE IF NOT EXISTS route_analytics (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES navigation_sessions(id) ON DELETE CASCADE,
    
    -- Route metrics
    estimated_distance_m FLOAT,
    actual_distance_m FLOAT,
    estimated_duration_s FLOAT,
    actual_duration_s FLOAT,
    
    -- Accuracy metrics
    deviation_count INTEGER DEFAULT 0,
    reroute_count INTEGER DEFAULT 0,
    
    -- Time breakdown
    time_in_traffic_s FLOAT,
    idle_time_s FLOAT,
    
    -- Completion
    completion_percentage FLOAT,
    completed_successfully BOOLEAN,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- API usage tracking
CREATE TABLE IF NOT EXISTS api_usage (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    
    endpoint VARCHAR(200) NOT NULL,
    method VARCHAR(10) NOT NULL,
    response_code INTEGER,
    response_time_ms INTEGER,
    
    request_metadata JSONB DEFAULT '{}',
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- Indexes
-- ============================================

-- Spatial indexes
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_origin ON navigation_sessions USING GIST(origin_point);
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_destination ON navigation_sessions USING GIST(destination_point);
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_route ON navigation_sessions USING GIST(route_geometry);
CREATE INDEX IF NOT EXISTS idx_location_breadcrumbs_point ON location_breadcrumbs USING GIST(point);
CREATE INDEX IF NOT EXISTS idx_saved_places_point ON saved_places USING GIST(point);
CREATE INDEX IF NOT EXISTS idx_traffic_penalties_segment ON traffic_penalties USING GIST(segment_geometry);
CREATE INDEX IF NOT EXISTS idx_road_metadata_geometry ON road_metadata USING GIST(geometry);
CREATE INDEX IF NOT EXISTS idx_traffic_incidents_point ON traffic_incidents USING GIST(point);

-- B-tree indexes
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_uuid ON users(uuid);
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_user ON navigation_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_status ON navigation_sessions(status);
CREATE INDEX IF NOT EXISTS idx_navigation_sessions_created ON navigation_sessions(created_at);
CREATE INDEX IF NOT EXISTS idx_route_history_session ON route_history(session_id);
CREATE INDEX IF NOT EXISTS idx_location_breadcrumbs_session ON location_breadcrumbs(session_id);
CREATE INDEX IF NOT EXISTS idx_saved_places_user ON saved_places(user_id);
CREATE INDEX IF NOT EXISTS idx_recent_searches_user ON recent_searches(user_id);
CREATE INDEX IF NOT EXISTS idx_traffic_penalties_osm ON traffic_penalties(osm_way_id);
CREATE INDEX IF NOT EXISTS idx_traffic_incidents_active ON traffic_incidents(is_active, start_time);
CREATE INDEX IF NOT EXISTS idx_api_usage_created ON api_usage(created_at);

-- Text search indexes
CREATE INDEX IF NOT EXISTS idx_saved_places_name_trgm ON saved_places USING GIN(name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_road_metadata_name_trgm ON road_metadata USING GIN(name gin_trgm_ops);

-- ============================================
-- Functions
-- ============================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_navigation_sessions_updated_at BEFORE UPDATE ON navigation_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_saved_places_updated_at BEFORE UPDATE ON saved_places
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_traffic_penalties_updated_at BEFORE UPDATE ON traffic_penalties
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Function to find routes near a point
CREATE OR REPLACE FUNCTION find_routes_near_point(
    p_lat FLOAT,
    p_lon FLOAT,
    p_radius_m FLOAT DEFAULT 1000
)
RETURNS TABLE(
    session_id INTEGER,
    distance_m FLOAT,
    origin_name VARCHAR,
    destination_name VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ns.id as session_id,
        ST_Distance(
            ns.route_geometry::geography,
            ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326)::geography
        ) as distance_m,
        ns.origin_name,
        ns.destination_name
    FROM navigation_sessions ns
    WHERE ST_DWithin(
        ns.route_geometry::geography,
        ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326)::geography,
        p_radius_m
    )
    ORDER BY distance_m;
END;
$$ LANGUAGE plpgsql;

-- Function to get active traffic penalties for a bounding box
CREATE OR REPLACE FUNCTION get_traffic_penalties_in_bbox(
    p_min_lat FLOAT,
    p_min_lon FLOAT,
    p_max_lat FLOAT,
    p_max_lon FLOAT
)
RETURNS TABLE(
    osm_way_id BIGINT,
    penalty_multiplier FLOAT,
    congestion_level VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        tp.osm_way_id,
        tp.penalty_multiplier,
        tp.congestion_level
    FROM traffic_penalties tp
    WHERE tp.segment_geometry && ST_MakeEnvelope(p_min_lon, p_min_lat, p_max_lon, p_max_lat, 4326)
      AND (tp.valid_until IS NULL OR tp.valid_until > CURRENT_TIMESTAMP);
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- Comments
-- ============================================

COMMENT ON TABLE users IS 'User accounts for the RTNAi navigation app';
COMMENT ON TABLE navigation_sessions IS 'Active and completed navigation sessions';
COMMENT ON TABLE route_history IS 'Historical route calculations for each session';
COMMENT ON TABLE location_breadcrumbs IS 'GPS breadcrumbs during active navigation';
COMMENT ON TABLE saved_places IS 'User-saved locations (home, work, favorites)';
COMMENT ON TABLE traffic_penalties IS 'Real-time traffic-based routing penalties';
COMMENT ON TABLE road_metadata IS 'Enhanced road data from OSM with navigation attributes';
COMMENT ON TABLE traffic_incidents IS 'Active traffic incidents affecting routing';
