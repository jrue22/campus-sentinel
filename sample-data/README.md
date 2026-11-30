# Sample import files

One made-up file for every kind of data Campus Sentinel can import, so you can try (or demo) each import screen and see the result on the dashboard. Everything here is synthetic.

**Dates:** the files are dated around the day they were made. For a later demo, make fresh ones: `py make_samples.py` in this folder (needs only Python).

**First:** load the demo patients (footer → **Refresh demo data**, or just use the Lab page in demo mode). The lab files use demo patient codes P-1009 to P-1021.

| File | Where to import it | What you should see |
|---|---|---|
| `wastewater/wastewater_samples.csv` | `wastewater-import.html` → first box (sign in as an uploader) | RSV rising about 3× at the Polytechnic campus sewer: the Polytechnic tile turns to Watch, a new marker on its campus map, and the next AI briefing covers it |
| `wastewater/lineages.csv` | `wastewater-import.html` → second box | XFG appearing for the first time at Polytechnic (Data page → Genomics, site: Polytechnic) |
| `wastewater/flu_clades.csv` | `wastewater-import.html` → second box (it has the optional `pathogen` column) | Influenza A(H3N2) subclade K jumping to about a third of flu A at Polytechnic (Data page → Genomics → Influenza A, site: Polytechnic). After the worker's next briefing, the Polytechnic campus page mentions it |
| `lab/pcr_panels.csv` | Lab → Import results → **PCR panel (CSV)** | 4 results: RSV for two Polytechnic patients, norovirus for P-1021 (joins the Hassayampa outbreak), and flu A + B for P-1009, which **needs review** (two targets, one at Ct 36.4) |
| `lab/cultures.csv` | Lab → Import results → **Culture + susceptibility (CSV)** | Salmonella for P-1019; a **multidrug-resistant, possible ESBL** Klebsiella for P-1012 |
| `lab/viral_genome/nextclade.tsv` | Lab → Import results → **Viral genome**, virus SARS-CoV-2 | Two sequences in one file, as Nextclade makes them. Pick `P-1012_resequenced` for P-1012: good coverage, ready to sign. Pick `ASU-0412_failed` for any patient to see a QC failure that **needs review** |
| `lab/bacterial_genome/P-1019_salmonella/` | Lab → Import results → **Bacterial genome**, patient P-1019, species *Salmonella enterica*: `amrfinder.tsv`, `mlst.tsv`, `results_alleles.tsv` | ST11 with the outbreak's resistance genes; **likely the same strain** as P-1013 (2 allele differences). The outbreak cluster grows to 3, now including the Tempe campus |
| `lab/bacterial_genome/P-1012_klebsiella/` | Lab → Import results → **Bacterial genome**, patient P-1012, species *Klebsiella pneumoniae*: `amrfinder.tsv`, `mlst.tsv` | ST307 with the ESBL gene blaCTX-M-15, matching the culture |
| `nlp/posts.csv` | Worker: `py sentinel_worker.py ingest ../sample-data/nlp/posts.csv` (from the `worker` folder) | 8 posts from Reddit, X, TikTok, YouTube and a school notice. Most are about coughs at Polytechnic. Tricky ones: "this new album is sick" (not illness), "no fever but my throat is killing me" (negation), "a cold" without symptom words |
| `nlp/news_feed.xml` | Worker: `py sentinel_worker.py rss ../sample-data/nlp/news_feed.xml` | 4 stories: RSV at Polytechnic and a third Salmonella case (signals), a vaccine reminder (health, not a signal), and a football story (skipped) |

Add `--dry-run` to the worker commands to see the results without saving them.

**Symptom reports** have no import: they come from the survey (Report symptoms) or the demo-data page.

**Formats:** the genome files are the real output formats of Nextclade, AMRFinderPlus (version 3 column names), mlst and chewBBACA. The PCR and culture CSVs are this project's simple templates; a real clinic would send results as HL7 or FHIR messages with LOINC codes.
