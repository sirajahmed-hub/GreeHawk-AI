# GreenHawk

**Drone-based trash detection, recyclability guidance and cleanup mission planning.**

Final-year project, BS Computer Science, FAST-NUCES Karachi (2025–2026).
A three-person team project by **Siraj Ahmed**, **Hamza Rashid** and **[third teammate's name]**.

---

## How it works

1. **Capture.** The team flies a drone over the area and records aerial footage.
2. **Annotate.** Images were labelled in Roboflow to train the detector (1,200+ aerial images).
3. **Detect.** `detect.py` runs a YOLOv8 model on the drone video, keeping detections above 0.4 confidence and skipping blurry frames.
4. **Store.** Frames are uploaded to Cloudinary and detections to Firebase Realtime Database, with a local fallback (`offline_data/`) that syncs when the connection returns.
5. **Recyclability.** For each detected class, the Gemini API says whether it's recyclable and what it could become.
6. **Plan and track.** The Streamlit dashboard (`dashboard.py`) plans cleanup missions and tracks them. Admins and Field Managers see different tabs.

## Who built what

**My parts (Siraj Ahmed)**

- **Mission Planner tab** in `dashboard.py` (details below)
- **Admin panel:** the Admin Map, which shows every saved cleanup mission and its status
- **Dataset annotation** in Roboflow
- **Route benchmark** in [`route-benchmark/`](route-benchmark/)

**Teammates:** the detection pipeline (`detect.py`), the Cloudinary and Firebase storage, the Gemini recyclability guide, and the rest of the dashboard.

## Mission Planner

A Leaflet map inside the dashboard where an operator picks the spots that need cleaning and gets an ordered route for the drone and the ground crew.

- **Pick stops:** click the map or upload a CSV (`name,lat,lon`). A satellite layer helps place points precisely.
- **Check range:** warns when a stop is beyond the selected drone range.
- **Order the stops:** a greedy nearest-neighbour pass from the drone's live GPS position (or the map centre), using haversine distance. In the code this is `dijkstraOptimize()`; despite the name, it's nearest-neighbour, not Dijkstra's algorithm.
- **Draw the route:** road routes between consecutive stops from the OSRM routing service, with a straight-line fallback.
- **Estimate time:** total distance, drone flight time at the chosen speed, and collection time.
- **Save and track:** each mission is saved to Firebase and moves through Pending → Drone flight → Drone completed → Trash collection → Completed.

### How good is the route ordering?

I benchmarked the ordering against visiting stops in click order and against the best possible order (exact Held-Karp search). The test used 200 random sets of stops within 2 km of central Karachi, measured with straight-line distance.

| Stops | Click order | Nearest-neighbour | Shorter than click order | Gap to optimal |
|---:|---:|---:|---:|---:|
| 5 | 8.68 km | 6.37 km | 25.2% | 7.1% |
| 10 | 17.57 km | 9.30 km | 46.0% | 7.5% |
| 20 | 36.06 km | 13.44 km | 62.4% | not computed |

On 10 stops, routes were 46% shorter than click order and within 7.5% of optimal. A 2-opt pass would recover about 5% more. Details and how to rerun it are in [`route-benchmark/README.md`](route-benchmark/README.md). The benchmark uses only the Python standard library:

```
python route-benchmark/route_benchmark.py
```

## Running the dashboard

1. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Create `.streamlit/secrets.toml` with your own Firebase and Gemini settings:

   ```toml
   FIREBASE_API_KEY = ""
   FIREBASE_AUTH_DOMAIN = ""
   FIREBASE_DATABASE_URL = ""
   FIREBASE_STORAGE_BUCKET = ""
   GEMINI_API_KEY = ""

   [firebase]
   # the fields of your Firebase service-account key (type, project_id, private_key, client_email, ...)
   ```

3. Create `.env` with your Cloudinary settings:

   ```
   CLOUDINARY_CLOUD_NAME=
   CLOUDINARY_API_KEY=
   CLOUDINARY_API_SECRET=
   ```

4. Start it:

   ```
   streamlit run dashboard.py
   ```

## Running the detector

`detect.py` also needs `ultralytics` and `opencv-python`, which are not in `requirements.txt`:

```
pip install ultralytics opencv-python
```

The trained model weights (`best.pt`) and the drone video are not included in this repository. Before running, set `MODEL_PATH` and `VIDEO_PATH` in `detect.py` to your own files. Put your Firebase service-account key in `firebase_key.json` next to the script, then run:

```
python detect.py
```

## Keep these out of Git

`.env`, `firebase_key.json` and `.streamlit/secrets.toml` hold real keys. They are listed in `.gitignore`. Never upload them.

## Tech stack

Python · YOLOv8 (Ultralytics) · PyTorch · OpenCV · Streamlit · Firebase (Auth, Realtime Database) · Cloudinary · Gemini API · Leaflet.js · OSRM · Plotly · Roboflow

The pictures in `images/` are the dashboard's background images, not dataset samples.
