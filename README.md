# Campus Sentinel

Campus health surveillance in one app: anonymous symptom reports, wastewater testing, news and social posts, and clinic lab results. Class project, not an official ASU service.

**How it's organized.** No sign-in and no roles: everyone sees the same, simple pages.

- **Home:** one tile per campus (Tempe, Downtown Phoenix, Polytechnic, West Valley), each showing Calm, Watch or Outbreak signal and the one thing that matters most there.
- **Campus page** (tap a tile, or `…/#campus/tempe`):
  - **AI briefing:** what's happening on that campus and what to do in each setting (residence halls, dining, classes, gym, events, commuting, clinical work). Every statement cites the numbered facts it's based on.
  - **Campus map:** residence halls colored by their status, plus wastewater sampling sites.
  - **Guidance for your day:** pick who you are, where you live and what your day includes. The AI answers within seconds.
  - **Signals:** a live list from every data stream: symptom reports, wastewater, SARS-CoV-2 and flu sequencing, social posts, news, and clinic lab counts.
- **Report symptoms:** anonymous. Afterwards, people can choose to leave an email for a health-services follow-up.
- **Footer links:**
  - **Data and research:** the detailed tabs and the export, including ArcGIS-ready coordinates and GeoJSON.
  - **How it works.**
  - **Staff pages:** the Lab portal, Follow-ups, wastewater upload, and the demo-data refresh.

**AI guidance.** The Python worker (`worker/`) reads all the data streams. Every 30 minutes it asks the ASU AI gateway for a briefing per campus, and it answers personal guidance requests from the website. It is grounded in a playbook of CDC and health-department advice (`playbook.json`), and a checker drops anything unsupported. The API key stays on the computer running the worker; it is never in the browser or on GitHub. When the worker isn't running, the pages build the same guidance by rules from the same playbook and say so.

Built with plain HTML, CSS and JavaScript. Reports are stored in Firebase Cloud Firestore and the site is hosted free on GitHub Pages.

This project and associated documentation was generated with Anthropic’s Claude LLM.

## Files

| File | What it does |
|---|---|
| `index.html` | Home (campus tiles), campus pages (AI briefing, map, personal guidance, signals), symptom report and follow-up email, Data page (tabs and export), how it works, live-demo QR codes |
| `campus-config.js` | Campuses, residence halls, their map coordinates, and the people and activity choices for personal guidance. Shared with the worker |
| `playbook.json` | The advice the AI may give, each entry written from a cited CDC or health-department page (first written in the Sprint 6 Guidance tab). Shared with the worker |
| `followups.html` | **Staff:** follow-up emails people left after reporting, a one-click email with their private link, and the diagnoses they sent back compared with the app's labels |
| `followup.html` | The private link in that email: the person adds what they were diagnosed with (once) |
| `followup-shared.js` | The diagnosis list used by both follow-up pages |
| `app.css` | Shared look for every page (colors, header, footer, panels, tables, forms) |
| `session.js` | Database connection for every page; Google sign-in and demo roles for the staff pages |
| `demo-data.html` | **One page to refresh all example data** (reports, wastewater, lineages, posts, news, lab) with dates around today |
| `demo-data.js` | Builds the example data; also used for an offline demo when the database can't be reached |
| `firebase-config.js` | Your Firebase project settings (you fill this in) |
| `firestore.rules` | Database security rules (paste into the Firebase console) |
| `feed.html` | Demo social feed classmates post to during the live demo |
| `worker/` | Python worker: NLP of posts and news, and the AI guidance (see `worker/README.md`) |
| `wastewater-config.js` | Wastewater targets (viruses, bacteria) and sampling sites with map coordinates. Edit to match your facility |
| `wastewater-import.html` | Signed-in uploaders add real wastewater results, and SARS-CoV-2 lineage or influenza clade results (CSV) |
| `lab.html` | **Staff lab portal**: clinic lab results (clinician, researcher and patient views, with its own sign-in) |
| `lab-app.js` | Lab page logic: data store, file readers, views, printed reports |
| `lab-core.js` | Lab interpretation rules, with no screen code (shared by the lab page, the campus pages' offline demo and the demo-data page) |
| `lab-config.js` | Roles and lab settings: clinician and researcher emails, PCR targets, antibiotics, thresholds |
| `lab-demo.js` | 21 synthetic demo patients and their results |
| `manifest.webmanifest`, `icon-*.png` | Make "Add to Home Screen" work like an app |

## Setup (about 15 minutes)

### 1. Create the database (Firebase)

1. Go to <https://console.firebase.google.com> and sign in with a Google account.
2. Click **Create a project**. Name it `campus-sentinel`. You can turn off Google Analytics.
3. In the left menu, open **Build → Firestore Database** and click **Create database**.
   - Pick a location close to Arizona, such as `us-west2 (Los Angeles)`. You can't change this later.
   - Choose **Start in production mode**.
4. Open the **Rules** tab. Delete what's there, paste everything from `firestore.rules`, and click **Publish**.
5. Click the gear icon → **Project settings**. Under **Your apps**, click the web icon `</>`. Name it `sentinel` and skip Firebase Hosting.
6. Firebase shows a `firebaseConfig` block. Copy its values into `firebase-config.js`, replacing each `PASTE_...` value.

Firebase's menus change now and then, so the labels may differ slightly.

### 2. Put the site online (GitHub Pages)

1. Create a free account at <https://github.com> if you don't have one.
2. Click **New repository**. Name it `campus-sentinel`, set it to **Public**, and create it.
3. Click **uploading an existing file** and drag in every file from this folder, including your edited `firebase-config.js`. Click **Commit changes**.
4. Go to **Settings → Pages**. Under **Branch**, choose `main` and `/ (root)`, then **Save**.
5. After a minute or two your site is live at `https://YOUR-USERNAME.github.io/campus-sentinel/`.

### 3. Try it

1. Open `https://YOUR-USERNAME.github.io/campus-sentinel/demo-data.html`, sign in (your email must be in `isLabUploader()` and `isClinician()` in the rules), and click **Refresh example data**.
2. Open the main address and tap a campus. The Data page (footer) shows "Live" next to the example-data switch when the database is connected.
3. Start the AI worker on your computer (see `worker/README.md`): `py sentinel_worker.py guide --every 30`. Within a minute each campus page's briefing changes from "Rule-based briefing" to "AI briefing", and "Get my guidance" is answered by the AI.
4. On an iPhone: open the site in **Safari** → **Share** → **Add to Home Screen**. It opens full screen with its own icon.

## Wastewater surveillance

The dashboard has a **Wastewater signals** panel with a map. For each sampling site and target, it compares the geometric mean of the last 7 days with the 28 days before. A 2x rise is *elevated* and 4x is *high*; a first detection after only non-detects is *elevated*. When a signal has the same syndrome and place as a symptom cluster, the cluster card shows **+ wastewater**. A signal with no matching cluster is a possible early warning.

The map (Leaflet + OpenStreetMap) shows one circle per sampling site, colored by its strongest signal. Tap a circle for details. Site locations are the `lat` and `lng` values in `wastewater-config.js`.

### More wastewater features

- **Sparklines:** each row of the wastewater table shows the last 5 weeks of samples (log scale), with the baseline as a dashed line.
- **Lead time ("Did wastewater see it first?"):** for each symptom cluster with a matching wastewater signal, the days from the wastewater rise (first sample at 2x baseline or more) to the first symptom onset, with a mini timeline. Rising signals with no matching cluster are listed as possible early warnings.
- **SARS-CoV-2 genomics** (collapsible panel): lineage shares per sample from sequencing (Freyja), as stacked bars per site, plus genetic diversity: the effective number of lineages, e^H, where H is the Shannon index.
- **At a glance:** a short plain-language summary at the bottom of the dashboard, built by rules from the numbers above it.

Lineage names shown in color are listed in `WW_LINEAGES` in `wastewater-config.js` (up to 5, in color order); others count as "Other". To load lineage data, use the second section of `wastewater-import.html`: a CSV with `date,site,lineage,abundance` (one row per lineage, abundance as a fraction). Example lineages come from `demo-data.html`. The example lineage names are real 2025 Pango lineages used for illustration only; they are not current results.

### One-time setup: who can upload lab data

Anyone can submit a symptom report, but only listed accounts can add wastewater samples. One fake sample would show a "high" alert on every dashboard.

1. Firebase console → **Build → Authentication → Get started**.
2. **Sign-in method** tab → **Google** → **Enable** → choose a support email → **Save**.
3. **Settings** tab → **Authorized domains** → **Add domain** → your GitHub Pages domain, e.g. `yourname.github.io` (no `https://`, no folder).
4. In **Firestore Database → Rules**, paste `firestore.rules` (it now covers `reports`, `wastewater` and `lineages`), replace `YOUR-EMAIL@asu.edu` in `isLabUploader()` with the uploader's Google or ASU email (add teammates comma-separated, each in quotes), and click **Publish**. You can leave the placeholder in the GitHub copy so your email isn't public; the console copy is the one that counts.

### Loading data

1. Edit `wastewater-config.js` so the sites, coordinates and targets match your facility. The included sites and coordinates are placeholders.
2. Open `.../wastewater-import.html` and **Sign in with Google**.
3. Paste or upload a CSV with `date,site,target,copies_per_l,pmmov_copies_per_l`. (Example data comes from `demo-data.html`; it lines up with the example Hassayampa and Gordon Commons clusters, plus one wastewater-only Salmonella signal at West Valley.)
4. Samples already stored (same site, target and date) are skipped, so uploading twice is safe.
5. Each site and target needs at least 2 samples this week and 2 in the prior four weeks before it shows up.

Wastewater data is public to read: do not upload anything confidential.

## Social & media signals (NLP)

The Data page's **Social & news** tab shows illness posts found by natural language processing in a demo social feed (`feed.html`), news, school notices and other sources. A Python worker in the `worker/` folder reads each post with OpenAI (or a keyword method as a fallback), extracts symptoms, place, timing and any named disease, and writes only those fields to Firestore (`media_extracted`). The dashboard labels them with the same syndrome and pathogen rules as survey reports, and marks when symptom reports and wastewater agree. Setup and commands: `worker/README.md`.

## Research data export

The Data page's **Export** tab lets someone studying specific illnesses and places pull everything the system holds on them.

1. **Pick syndromes** (all six are selected by default) and **places** (grouped by campus; tick a whole group or single halls).
2. **Pick a date range** (presets for 30 days to a year, or any dates) and the **sources**: symptom reports, wastewater samples, lineages and flu clades, social posts, news stories.
3. Click **Pull data**. The page reads every matching record straight from Firestore, so it is not limited to the last 70 or 14 days the live dashboard keeps.
4. Preview the first rows, then download CSV files one at a time, or **Download everything (.zip)**.

What you get:

| File | One row per | Notes |
|---|---|---|
| `symptom_reports.csv` | survey report | onset date and MMWR week, residence, campuses, syndrome, pathogen category and confidence, symptoms, severity, exposures |
| `wastewater_samples.csv` | site, target and date | copies per L, PMMoV and the PMMoV-normalized value, site location and scope |
| `sars2_lineages.csv` | sample and lineage | reported and rescaled share, diversity of the sample |
| `social_posts.csv` | illness post | extracted fields only (the post text is never stored) |
| `news_stories.csv` | illness story | outlet, headline, link, region, case count |
| `daily_summary.csv` | date and syndrome | counts from reports, social posts and news |
| `data_dictionary.csv`, `query.json` | (ZIP only) | what every column means, and the exact filters used, so the pull can be repeated and cited |

How the filters work:

- **Syndrome:** reports, posts and stories use their assigned syndrome. A wastewater target is included when it is linked to a selected syndrome in `wastewater-config.js` (for example norovirus, rotavirus, Salmonella and Cryptosporidium for Gastrointestinal). Lineage and clade data is included when its virus's linked syndromes are selected.
- **ArcGIS:** every file has `latitude` and `longitude` columns (WGS84) for the residence, place or sampling site, and `coord_approx` says when a point is only a campus center. **Map points for ArcGIS (.geojson)** puts every row with a location in one GeoJSON layer (field `layer` says which file it came from). In ArcGIS Online: Content → New item (or Map Viewer → Add → Add layer from file), then choose the CSV (use the latitude/longitude columns) or the GeoJSON. Coordinates come from `campus-config.js` and are approximate building centers: check them against your campus GIS.
- **Place:** reports match the residence chosen. Posts and stories match the place their text names; one that names only a campus counts when you pick an on-campus residence there, and `place_level` says which it was. A wastewater site is included when its sewer line covers a selected residence, or its whole campus when the site is campus-wide.
- **Example data** is left out unless you tick the box. If every syndrome and place is selected, nothing is filtered on them, so posts with no named place are kept.
- Only illness-related posts and stories have a syndrome, so only those are exported.

Notes:

- No Firestore rule changes are needed: the tab only reads collections that are already public.
- Each pull reads every matching document (the free plan allows 50,000 reads a day), so keep ranges as narrow as the question allows.
- Text cells that start with `=`, `+`, `-` or `@` get a leading apostrophe so spreadsheets can't run them as formulas.
- Reports are anonymous, but a count of 1 to 4 in one residence can point to real people. Combine places or weeks, or suppress small counts, before publishing.
- The ZIP uses JSZip from cdnjs. If it doesn't load, the individual CSV buttons still work.

## Lab page (lab.html)

A staff page linked in the footer, with its own sign-in. Patients can see their own reviewed results, **clinicians** work with clinic lab results, and **researchers** see de-identified totals. It is modeled on the KDI system in Servant et al., *Bioinformatics for precision medicine in oncology: principles and application to the SHIVA clinical trial* (Front. Genet. 2014), scaled to a campus clinic.

**Use synthetic data only.** This is a class project. Real patient data would need institutional approval (privacy office, IRB) and a HIPAA-covered setup.

| KDI (paper) | Lab page |
|---|---|
| Integrates clinical, IHC, microarray and NGS data in one system | PCR panels, cultures with susceptibility, viral genomes and bacterial genomes in one record per patient |
| Pipelines (alignment, variant calling, copy number) produce results | Standard tools run elsewhere (Nextclade, AMRFinderPlus, mlst, chewBBACA); the portal imports their output files |
| Filters on frequency, coverage and strand ratio; "need discussion" list | Rules flag late PCR detections, low genome coverage, partial gene matches, co-detections and genome/culture disagreements as **Needs review** |
| Report for the Molecular Biology Board (patient info, color-coded summary, details) | Printable **technical report** for clinicians and a plain-language **patient summary** |
| Bioinfo-Board tracks each patient's progress | **Worklist**: every result's status (needs review, ready to sign, signed) |
| Controlled access, anonymous identifiers, traceability | Role-based Firestore rules, patient codes, and a record of who imported and signed each result |

**Roles**

| Role | Who | Sees |
|---|---|---|
| Clinician | Emails in `isClinician()` (firestore.rules) and `LAB_CONFIG.clinicians` (lab-config.js) | Every patient; worklist; import; outbreak analysis; technical reports |
| Researcher | Emails in `isResearcher()` and `LAB_CONFIG.researchers` | De-identified results only (collection week, age band, campus; counts under 5 hidden) |
| Campus community (patient) | Anyone else who signs in | Only their own record, only signed results, in plain language, with a print button |

A clinician links a patient's record to their Google email on the patient page. Signing a result also writes a de-identified copy (`lab_deid`) for researchers.

**Importing results** (Import results tab; everything is checked and previewed before saving)

| Result | File | Notes |
|---|---|---|
| PCR panel | CSV: `patient_code,collected_date,specimen,panel,target,result,ct` | One row per target; target ids are listed in `lab-config.js` |
| Culture + susceptibility | CSV: `patient_code,collected_date,specimen,organism,antibiotic,mic,interpretation` | S/I/R as the lab reports it (breakpoints change yearly, so the app never converts MICs itself) |
| Viral genome | Nextclade `--output-tsv` file | Lineage, coverage, QC status, mutations. Compared with the campus wastewater lineages |
| Bacterial genome | AMRFinderPlus output, plus optional `mlst` output and chewBBACA `results_alleles.tsv` | Resistance genes, sequence type, and cgMLST allele profile for outbreak clusters |

**Rules** (thresholds are in `lab-config.js`)

- PCR detection with Ct above 35, or more than one target detected: needs review.
- Viral genome coverage under 90%, or Nextclade QC "bad": needs review.
- Resistance gene hit under 90% identity or 90% coverage: needs review (partial match).
- Genome predicts resistance but the culture says susceptible: needs review.
- Not susceptible in 3 or more drug categories: multidrug resistant (Magiorakos et al. 2012). Resistance to 3rd-generation cephalosporins in E. coli or Klebsiella: possible ESBL.
- Two isolates of the same species differing at 5 or fewer cgMLST loci: likely the same outbreak strain.
- A result that needs review can only be signed with a note explaining the decision.

**Setup**

1. Firebase console → Authentication → Sign-in method: Google is already on (wastewater uploads use it).
2. Put the clinician (and researcher) emails in `firestore.rules` **and** `lab-config.js`, then publish the rules.
3. Upload `lab.html`, `lab-app.js`, `lab-config.js` and `lab-demo.js` next to `index.html`.
4. Open `lab.html`, sign in as a clinician, Patients tab → **Add demo patients**. To show a patient login, type a classmate's Google email on one demo patient's page; when they sign in, they see that patient's signed results.

No account needed for the demo: open `lab.html` and pick Clinician, Researcher or Patient under "Or try the demo". Lab changes made in the demo (signing, imports) are kept for that browser tab. The public campus pages only get lab **counts per campus** (counts under 3 hidden), through the AI worker.

## Running the live demo

1. Put **Live demo QR codes** (footer link, or `…/#live`) on the projector. One code opens the survey, the other the demo social feed.
2. Classmates scan it and submit reports on their phones.
3. Each report appears on the campus pages within seconds. When three people pick the same residence and similar symptoms, a cluster alert appears.

Tip: to set off an alert on purpose, ask everyone to pick the same residence hall and tap vomiting and diarrhea.

## Before and after the presentation

- The example data uses dates relative to the day you load it, so click **Refresh example data** on `demo-data.html` on the day of the demo. Without a database connection, the demo builds the same data in the browser automatically.
- `demo-data.html` → **Remove example data only** deletes every example record (and, if ticked, the classmates' demo feed posts). Real reports are never touched. To clear everything, use the Firebase console → Firestore Database → a collection → **⋮ → Delete collection**.
- The free Firebase plan allows 50,000 reads and 20,000 writes a day, which is far more than a class demo needs.

## Security notes

- The values in `firebase-config.js` are meant to be public. They name your project; they don't grant access.
- Access is controlled by `firestore.rules`: anyone can read reports and add a well-formed report; only listed, signed-in accounts can add wastewater samples; only example data (`demo: true`) can be deleted from the website, by those accounts. Lab records are never public (see Lab page).
- The staff lists in `lab-config.js` only choose which screens to show on the staff pages; `firestore.rules` is what actually protects the data. Keep the two lists the same.
- Follow-up emails (`followups`) can be read only by clinicians. The person's link can add a diagnosis once but can't read anything. The anonymous report never stores the email.
- AI requests (`ai_requests`) hold only a campus, a residence and activity ids. Anyone can create one and read it back by its random id, but nobody can list them. Only the worker (Admin SDK) writes answers and briefings (`ai_guidance`).
- Never put the OpenAI/ASU API key in any website file. It belongs only in the environment of the computer that runs the worker.
- Anyone with the link could still submit fake reports. A real deployment would add sign-in (for example ASU single sign-on) and rate limits.

## How the code is organized

Shared: `app.css` (look), `campus-config.js` and `wastewater-config.js` (places), `playbook.json` (advice), `session.js` (database; sign-in on staff pages), `lab-config.js` and `lab-core.js` (lab rules), `demo-data.js` (example data).

`index.html` has a numbered script:

1. **Config**: campuses, residences, symptoms (edit these lists to change the survey)
2. **Classifier**: symptoms → syndrome, and point-based rules → pathogen category
3. **Cluster detection**: counts by residence and campus over a 7-day window
4. **Data storage**: Firebase `add()` to save and `onSnapshot()` for live updates
5. **Survey form**
6. **Dashboard rendering**, including a hand-drawn SVG epidemic curve; 6b is the research export (filtering, CSV, ZIP and GeoJSON files); 6c is the home tiles and campus pages: the facts per campus, the AI briefing and personal guidance (with the rule-based fallback), and the campus map; 6d is the follow-up email
7. **Startup**: which page to show for the address

Only section 4 talks to Firebase (including `fetchResearchData()` for the research export). Switching to another database means rewriting just that section.
