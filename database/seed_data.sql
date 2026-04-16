-- RTNAi Seed Data
-- ================
-- Sample data for development and testing

-- ============================================
-- Sample Users
-- ============================================

INSERT INTO users (uuid, email, display_name, is_active, preferences) VALUES
    ('a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'demo@rtnai.app', 'Demo User', TRUE, 
     '{"theme": "auto", "units": "metric", "voice_guidance": true}'::jsonb),
    ('b2c3d4e5-f6a7-8901-bcde-f12345678901', 'test@rtnai.app', 'Test User', TRUE,
     '{"theme": "dark", "units": "metric", "voice_guidance": true}'::jsonb)
ON CONFLICT (email) DO NOTHING;

-- ============================================
-- Sample User Preferences
-- ============================================

INSERT INTO user_preferences (user_id, preference_key, preference_value) VALUES
    (1, 'route_preferences', '{"avoid_tolls": false, "avoid_highways": false, "prefer_scenic": false}'::jsonb),
    (1, 'notification_settings', '{"traffic_alerts": true, "arrival_alerts": true, "speed_alerts": false}'::jsonb),
    (1, 'map_settings', '{"default_zoom": 15, "show_traffic": true, "show_satellite": false}'::jsonb)
ON CONFLICT (user_id, preference_key) DO NOTHING;

-- ============================================
-- Sample Saved Places
-- ============================================

-- Jalgaon, Maharashtra sample locations
INSERT INTO saved_places (user_id, name, place_type, point, address, is_frequent) VALUES
    (1, 'Home', 'home', 
     ST_SetSRID(ST_MakePoint(75.5626, 21.0077), 4326),
     'Sample Home Address, Jalgaon, Maharashtra', TRUE),
    (1, 'Work', 'work',
     ST_SetSRID(ST_MakePoint(75.5700, 21.0100), 4326),
     'Sample Office, MG Road, Jalgaon, Maharashtra', TRUE),
    (1, 'Jalgaon Railway Station', 'favorite',
     ST_SetSRID(ST_MakePoint(75.5548, 21.0089), 4326),
     'Jalgaon Junction Railway Station, Jalgaon', FALSE),
    (1, 'KKW College', 'favorite',
     ST_SetSRID(ST_MakePoint(75.5675, 21.0050), 4326),
     'KKW College of Engineering, Jalgaon', FALSE)
ON CONFLICT DO NOTHING;

-- ============================================
-- Sample Navigation Sessions
-- ============================================

INSERT INTO navigation_sessions (
    uuid, user_id, 
    origin_point, origin_name, 
    destination_point, destination_name,
    route_distance_m, route_duration_s,
    status, route_type
) VALUES
    (
        'c3d4e5f6-a7b8-9012-cdef-123456789012',
        1,
        ST_SetSRID(ST_MakePoint(75.5626, 21.0077), 4326),
        'Home',
        ST_SetSRID(ST_MakePoint(75.5700, 21.0100), 4326),
        'Work',
        2500.0,
        600.0,
        'completed',
        'balanced'
    ),
    (
        'd4e5f6a7-b8c9-0123-def0-234567890123',
        1,
        ST_SetSRID(ST_MakePoint(75.5626, 21.0077), 4326),
        'Home',
        ST_SetSRID(ST_MakePoint(75.5548, 21.0089), 4326),
        'Jalgaon Railway Station',
        3200.0,
        720.0,
        'completed',
        'fastest'
    )
ON CONFLICT DO NOTHING;

-- ============================================
-- Sample Road Metadata
-- ============================================

INSERT INTO road_metadata (osm_way_id, name, highway_type, surface, max_speed, lanes, oneway, geometry, length_m) VALUES
    (100001, 'MG Road', 'primary', 'asphalt', 50, 2, FALSE,
     ST_SetSRID(ST_MakeLine(ARRAY[
         ST_MakePoint(75.5600, 21.0070),
         ST_MakePoint(75.5700, 21.0100)
     ]), 4326),
     1200.0),
    (100002, 'Station Road', 'secondary', 'asphalt', 40, 2, FALSE,
     ST_SetSRID(ST_MakeLine(ARRAY[
         ST_MakePoint(75.5548, 21.0089),
         ST_MakePoint(75.5600, 21.0080)
     ]), 4326),
     800.0),
    (100003, 'Ring Road', 'trunk', 'asphalt', 60, 4, FALSE,
     ST_SetSRID(ST_MakeLine(ARRAY[
         ST_MakePoint(75.5500, 21.0000),
         ST_MakePoint(75.5800, 21.0000),
         ST_MakePoint(75.5800, 21.0200),
         ST_MakePoint(75.5500, 21.0200)
     ]), 4326),
     5000.0)
ON CONFLICT (osm_way_id) DO NOTHING;

-- ============================================
-- Sample Traffic Penalties
-- ============================================

INSERT INTO traffic_penalties (osm_way_id, penalty_multiplier, congestion_level, speed_ratio, source, valid_until) VALUES
    (100001, 1.3, 'moderate', 0.7, 'calculated', CURRENT_TIMESTAMP + INTERVAL '1 hour'),
    (100002, 1.0, 'free', 1.0, 'calculated', CURRENT_TIMESTAMP + INTERVAL '1 hour'),
    (100003, 1.1, 'light', 0.85, 'calculated', CURRENT_TIMESTAMP + INTERVAL '1 hour')
ON CONFLICT DO NOTHING;

-- ============================================
-- Sample Traffic Incidents
-- ============================================

INSERT INTO traffic_incidents (point, incident_type, severity, description, start_time, is_active, source) VALUES
    (ST_SetSRID(ST_MakePoint(75.5650, 21.0085), 4326),
     'construction', 'minor',
     'Road construction - lane closure',
     CURRENT_TIMESTAMP - INTERVAL '2 days',
     TRUE,
     'municipal'),
    (ST_SetSRID(ST_MakePoint(75.5750, 21.0120), 4326),
     'event', 'moderate',
     'Local market - increased congestion',
     CURRENT_TIMESTAMP,
     TRUE,
     'system')
ON CONFLICT DO NOTHING;

-- ============================================
-- Sample Recent Searches
-- ============================================

INSERT INTO recent_searches (user_id, search_query, result_point, result_name, result_address) VALUES
    (1, 'Jalgaon Railway Station', 
     ST_SetSRID(ST_MakePoint(75.5548, 21.0089), 4326),
     'Jalgaon Junction Railway Station',
     'Station Area, Jalgaon, Maharashtra 425001'),
    (1, 'KKW College',
     ST_SetSRID(ST_MakePoint(75.5675, 21.0050), 4326),
     'KKW College of Engineering',
     'Nashik Road, Jalgaon, Maharashtra'),
    (1, 'ST Bus Stand',
     ST_SetSRID(ST_MakePoint(75.5580, 21.0095), 4326),
     'Jalgaon ST Bus Stand',
     'Near Railway Station, Jalgaon')
ON CONFLICT DO NOTHING;

-- ============================================
-- Verification Queries
-- ============================================

-- Uncomment to verify seed data

-- SELECT 'Users' as table_name, COUNT(*) as count FROM users
-- UNION ALL SELECT 'Saved Places', COUNT(*) FROM saved_places
-- UNION ALL SELECT 'Navigation Sessions', COUNT(*) FROM navigation_sessions
-- UNION ALL SELECT 'Road Metadata', COUNT(*) FROM road_metadata
-- UNION ALL SELECT 'Traffic Penalties', COUNT(*) FROM traffic_penalties
-- UNION ALL SELECT 'Traffic Incidents', COUNT(*) FROM traffic_incidents
-- UNION ALL SELECT 'Recent Searches', COUNT(*) FROM recent_searches;
