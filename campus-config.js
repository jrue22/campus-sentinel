// Campus Sentinel: campuses, residences and map coordinates.
// Shared by index.html (home tiles, campus pages, maps, ArcGIS export) and by the
// Python worker (worker/situation.py reads this file to name places in the AI briefings).
//
// EDIT THIS FILE to change campuses or residence halls. Keep everything after the "=" as
// strict JSON (double quotes, no comments, no trailing commas), because the worker reads it with json.loads.
//
// Coordinates are APPROXIMATE (centers of campuses and buildings, WGS84 lat/lng). They are good
// enough for a campus map and for ArcGIS, but check them against your campus GIS before real use.
// "Other …" and off-campus places get their campus center, flagged "approx": true, so exports say so.
window.CAMPUS_CONFIG = {
  "campuses": [
    { "id": "tempe",    "name": "Tempe",            "lat": 33.4205, "lng": -111.9330, "zoom": 15,
      "blurb": "The main campus: most residence halls, dining centers and the Sun Devil Fitness Complex." },
    { "id": "downtown", "name": "Downtown Phoenix", "lat": 33.4535, "lng": -112.0735, "zoom": 16,
      "blurb": "Health, journalism and law, with one large residence hall and light-rail commuters." },
    { "id": "poly",     "name": "Polytechnic",      "lat": 33.3060, "lng": -111.6790, "zoom": 16,
      "blurb": "Engineering, aviation and agribusiness in Mesa, with a small residential community." },
    { "id": "west",     "name": "West Valley",      "lat": 33.6077, "lng": -112.1606, "zoom": 16,
      "blurb": "A smaller campus in Glendale; many students commute." }
  ],
  "residences": [
    { "id": "tempe-barrett",     "name": "Barrett Honors complex",                 "campus": "tempe",    "lat": 33.4163, "lng": -111.9262 },
    { "id": "tempe-hassayampa",  "name": "Hassayampa Academic Village",            "campus": "tempe",    "lat": 33.4157, "lng": -111.9296 },
    { "id": "tempe-manzanita",   "name": "Manzanita Hall",                         "campus": "tempe",    "lat": 33.4187, "lng": -111.9356 },
    { "id": "tempe-tooker",      "name": "Tooker House",                           "campus": "tempe",    "lat": 33.4216, "lng": -111.9345 },
    { "id": "tempe-vds",         "name": "Vista del Sol",                          "campus": "tempe",    "lat": 33.4127, "lng": -111.9303 },
    { "id": "tempe-sonora",      "name": "Sonora Center",                          "campus": "tempe",    "lat": 33.4146, "lng": -111.9316 },
    { "id": "tempe-other",       "name": "Other Tempe residence hall",             "campus": "tempe",    "lat": 33.4205, "lng": -111.9330, "approx": true },
    { "id": "dtphx-taylor",      "name": "Gordon Commons (formerly Taylor Place)", "campus": "downtown", "lat": 33.4527, "lng": -112.0727 },
    { "id": "dtphx-other",       "name": "Other Downtown housing",                 "campus": "downtown", "lat": 33.4535, "lng": -112.0735, "approx": true },
    { "id": "poly-century",      "name": "Century Hall",                           "campus": "poly",     "lat": 33.3071, "lng": -111.6771 },
    { "id": "poly-other",        "name": "Other Polytechnic housing",              "campus": "poly",     "lat": 33.3060, "lng": -111.6790, "approx": true },
    { "id": "west-casadeoro",    "name": "Casa de Oro",                            "campus": "west",     "lat": 33.6092, "lng": -112.1592 },
    { "id": "west-other",        "name": "Other West Valley housing",              "campus": "west",     "lat": 33.6077, "lng": -112.1606, "approx": true },
    { "id": "off-tempe",         "name": "Off campus near Tempe",                  "campus": "tempe",    "lat": 33.4205, "lng": -111.9330, "approx": true, "offCampus": true },
    { "id": "off-dtphx",         "name": "Off campus near Downtown",               "campus": "downtown", "lat": 33.4535, "lng": -112.0735, "approx": true, "offCampus": true },
    { "id": "off-poly",          "name": "Off campus near Polytechnic",            "campus": "poly",     "lat": 33.3060, "lng": -111.6790, "approx": true, "offCampus": true },
    { "id": "off-west",          "name": "Off campus near West Valley",            "campus": "west",     "lat": 33.6077, "lng": -112.1606, "approx": true, "offCampus": true },
    { "id": "off-home",          "name": "At home / long commute",                 "campus": null,       "lat": null,    "lng": null,      "approx": true, "offCampus": true }
  ],
  "activities": [
    { "id": "dining",  "name": "Dining halls and shared kitchens" },
    { "id": "classes", "name": "Classes and lecture halls" },
    { "id": "gym",     "name": "Gym, rec center or team sports" },
    { "id": "events",  "name": "Parties, games and big events" },
    { "id": "transit", "name": "Light rail, shuttles or buses" },
    { "id": "clinical","name": "Clinical rotations or care work" }
  ],
  "people": [
    { "id": "resident", "name": "I live in a residence hall" },
    { "id": "student",  "name": "Student living off campus" },
    { "id": "faculty",  "name": "Faculty or staff" },
    { "id": "ra",       "name": "Resident assistant" }
  ]
};
