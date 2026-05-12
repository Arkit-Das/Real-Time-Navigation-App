import os
import json

# load .env
env_path = r'd:\FInal\.env'
if os.path.exists(env_path):
    with open(env_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            os.environ[k.strip()] = v.strip()

from app.services.mobile_assistant_service import MobileAssistantService
from app.services.geocoding_service import GeocodingService

assistant = MobileAssistantService()
geocoder = GeocodingService()

text = 'go to railway station via ATM'
parsed = assistant._parse(text)
print('Parsed intent:')
print(json.dumps(parsed, indent=2))

# Also show fallback parser result for comparison
fb = assistant._fallback_parse(text)
print('\nFallback parsed intent:')
print(json.dumps(fb, indent=2))

# resolve destination
s_dest = parsed.get('destination')
dest_coords = None
if s_dest:
    resolved = geocoder.geocode(s_dest, city='Jalgaon')
    dest_coords = resolved
print('\nResolved destination:')
print(json.dumps(dest_coords, indent=2))

# resolve waypoints
wps = parsed.get('waypoints', [])
resolved_wps = []
for wp in wps:
    wp_text = wp.get('text') if isinstance(wp, dict) else wp
    if wp_text and geocoder.is_place_category(wp_text):
        nearby = geocoder.search_nearby(21.0047, 75.5619, wp_text, radius_m=1500)
        resolved_wps.append(nearby[0] if nearby else {'name': wp_text})
    else:
        resolved = geocoder.geocode(wp_text, city='Jalgaon') if wp_text else None
        resolved_wps.append(resolved or {'name': wp_text})

print('\nResolved waypoints:')
print(json.dumps(resolved_wps, indent=2))

# Construct final assistant-like response without routing
intent_via = ''
if wps:
    via_list = [w.get('text') if isinstance(w, dict) else w for w in wps]
    intent_via = ' via ' + ', '.join(via_list) + '.'
else:
    intent_via = '.'

response = {
    'module': 'navigation_assistant',
    'intent_summary': 'Route from current location to ' + str(parsed.get('destination')) + intent_via,
    'origin': '21.0047,75.5619',
    'destination': dest_coords or parsed.get('destination'),
    'waypoints': resolved_wps,
    'route': {'options': [], 'ordered_stops': []},
    'ui_action': {
        'screen': 'map_screen',
        'draw_route': True,
        'show_eta': True,
        'highlight_stops': True,
        'enable_navigation_mode': True,
    },
}

print('\nSimulated assistant response:')
print(json.dumps(response, indent=2))

# Now construct using fallback parse (preferred when agent output is generic)
fb_dest = fb.get('destination')
fb_dest_coords = None
if fb_dest:
    fb_dest_coords = geocoder.geocode(fb_dest, city='Jalgaon')

fb_wps = fb.get('waypoints', [])
fb_resolved_wps = []
for wp in fb_wps:
    if geocoder.is_place_category(wp):
        nearby = geocoder.search_nearby(21.0047, 75.5619, wp, radius_m=1500)
        fb_resolved_wps.append(nearby[0] if nearby else {'name': wp})
    else:
        fb_resolved_wps.append(geocoder.geocode(wp, city='Jalgaon') or {'name': wp})

fb_intent_via = ''
if fb_wps:
    fb_intent_via = ' via ' + ', '.join(fb_wps) + '.'
else:
    fb_intent_via = '.'

final_fb = {
    'module': 'navigation_assistant',
    'intent_summary': 'Route from current location to ' + str(fb.get('destination')) + fb_intent_via,
    'origin': '21.0047,75.5619',
    'destination': fb_dest_coords or fb.get('destination'),
    'waypoints': fb_resolved_wps,
    'route': {'options': [], 'ordered_stops': fb_wps},
    'ui_action': response['ui_action'],
}

print('\nFinal assistant response (using fallback parser):')
print(json.dumps(final_fb, indent=2))
