"""
Campus Sentinel: sample import files
====================================
Writes one sample file for every kind of data the app can import, with dates
set around today, so each import shows something interesting on the dashboard.

    py make_samples.py          (run inside the sample-data folder)

All patients, places and results are MADE UP. The lab files use the demo patients
(P-1001 to P-1021), so load the demo patients first: Refresh demo data, or the
Lab page in demo mode.

The story these files tell (a new week of data):
  - RSV rising at the Polytechnic campus: wastewater, a lab result, posts and news
  - The Salmonella outbreak grows: a third matching isolate, now on the Tempe campus
  - A drug-resistant Klebsiella urinary infection (ESBL, ST307)
  - A SARS-CoV-2 sample re-sequenced with good coverage, and one that fails QC
"""
import datetime as dt
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
TODAY = dt.date.today()
day = lambda n: (TODAY - dt.timedelta(days=n)).isoformat()                      # n days ago, YYYY-MM-DD
stamp = lambda hours: (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
rand = random.Random(461)


def write(path, text):
    full = os.path.join(HERE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("wrote", path)


# ---------------------------------------------------------------------------
# 1. Wastewater samples  ->  wastewater-import.html, first box
#    RSV at the Polytechnic campus sewer: steady for a month, then rising ~5x over the last 9 days.
# ---------------------------------------------------------------------------
rows = ["date,site,target,copies_per_l,pmmov_copies_per_l"]
for ago in range(36, -1, -3):
    rise = 1 + 4 * max(0, (9 - ago) / 9)                 # 1x until 9 days ago, 5x today
    rows.append(f"{day(ago)},poly-campus,rsv,{round(1800 * rise * rand.uniform(0.8, 1.2))},{round(1_000_000 * rand.uniform(0.75, 1.25))}")
write("wastewater/wastewater_samples.csv", "\n".join(rows) + "\n")

# ---------------------------------------------------------------------------
# 2. SARS-CoV-2 lineages from wastewater sequencing (Freyja)  ->  wastewater-import.html, second box
#    XFG shows up at Polytechnic for the first time (it had a different, stable mix before).
# ---------------------------------------------------------------------------
write("wastewater/lineages.csv", "\n".join([
    "date,site,lineage,abundance",
    f"{day(2)},poly-campus,NB.1.8.1,0.48",
    f"{day(2)},poly-campus,LP.8.1,0.22",
    f"{day(2)},poly-campus,XFG,0.18",
    f"{day(2)},poly-campus,XEC,0.06",
    f"{day(2)},poly-campus,BA.2.86,0.03",
]) + "\n")

# 2b. Influenza A(H3N2) clades from flu sequencing  ->  wastewater-import.html, second box (pathogen column)
#     The drifted subclade K reaches Polytechnic: from about 2% of flu A to about a third.
write("wastewater/flu_clades.csv", "\n".join([
    "date,site,lineage,abundance,pathogen",
    f"{day(2)},poly-campus,K,0.34,fluA",
    f"{day(2)},poly-campus,J.2,0.36,fluA",
    f"{day(2)},poly-campus,J.2.3,0.20,fluA",
    f"{day(2)},poly-campus,J.2.2,0.10,fluA",
]) + "\n")

# ---------------------------------------------------------------------------
# 3. Lab: PCR panels  ->  Lab > Import results > PCR panel (CSV)
#    One row per target tested. Rows with the same patient, date and panel become one result.
# ---------------------------------------------------------------------------
RESP = ["flu_a", "flu_b", "sars_cov_2", "rsv", "rhino_entero", "hmpv", "adenovirus", "mycoplasma", "pertussis", "strep_a"]
GI = ["noro_gi", "noro_gii", "rotavirus", "sapovirus", "salmonella", "campylobacter", "shigella", "stec", "giardia", "crypto"]
def panel(code, date, specimen, name, targets, hits):
    out = []
    for t in targets:
        ct = hits.get(t)
        out.append(f"{code},{date},{specimen},{name},{t},{'detected' if ct else 'not detected'},{ct or ''}")
    return out
rows = ["patient_code,collected_date,specimen,panel,target,result,ct"]
rows += panel("P-1016", day(1), "nasopharyngeal swab", "respiratory", RESP, {"rsv": 22.4})               # RSV at Polytechnic
rows += panel("P-1020", day(1), "nasopharyngeal swab", "respiratory", RESP, {"rsv": 25.1})               # RSV at Polytechnic
rows += panel("P-1009", day(2), "nasopharyngeal swab", "respiratory", RESP, {"flu_a": 31.8, "flu_b": 36.4})  # needs review: co-detection + late Ct
rows += panel("P-1021", day(1), "stool", "gi", GI, {"noro_gii": 23.9})                                    # joins the Hassayampa norovirus outbreak
write("lab/pcr_panels.csv", "\n".join(rows) + "\n")

# ---------------------------------------------------------------------------
# 4. Lab: cultures with susceptibility  ->  Lab > Import results > Culture + susceptibility (CSV)
#    S/I/R as the lab reports it (one row per antibiotic).
# ---------------------------------------------------------------------------
rows = ["patient_code,collected_date,specimen,organism,antibiotic,mic,interpretation"]
for drug, mic, sir in [("ampicillin", ">32", "R"), ("ceftriaxone", "<=0.25", "S"), ("ciprofloxacin", "0.25", "I"),
                       ("trimethoprim-sulfamethoxazole", "<=0.5", "S"), ("azithromycin", "4", "S")]:
    rows.append(f"P-1019,{day(4)},stool,Salmonella enterica,{drug},{mic},{sir}")             # a third Salmonella case
for drug, mic, sir in [("ampicillin", ">32", "R"), ("ceftriaxone", ">64", "R"), ("cefepime", "16", "R"), ("meropenem", "<=0.25", "S"),
                       ("ciprofloxacin", "<=0.25", "S"), ("trimethoprim-sulfamethoxazole", ">320", "R"), ("gentamicin", "<=1", "S"),
                       ("nitrofurantoin", "64", "I")]:
    rows.append(f"P-1012,{day(3)},urine,Klebsiella pneumoniae,{drug},{mic},{sir}")           # ESBL, multidrug resistant
write("lab/cultures.csv", "\n".join(rows) + "\n")

# ---------------------------------------------------------------------------
# 5. Lab: viral genome (Nextclade --output-tsv)  ->  Lab > Import results > Viral genome
#    Two sequences in one file, as Nextclade produces: pick one per patient on import.
# ---------------------------------------------------------------------------
NC_HEAD = ["index", "seqName", "clade", "Nextclade_pango", "qc.overallScore", "qc.overallStatus", "totalSubstitutions",
           "totalDeletions", "totalInsertions", "totalFrameShifts", "totalMissing", "totalNonACGTNs", "coverage",
           "substitutions", "aaSubstitutions", "errors"]
nc = ["\t".join(NC_HEAD),
      "\t".join(["0", "P-1012_resequenced", "", "LP.8.1", "8.4", "good", "91", "31", "0", "0", "420", "0", "0.986",
                 "C241T,C3037T,C14408T,A23403G", "S:F456L,S:K478T,S:D614G,ORF1b:P314L", ""]),
      "\t".join(["1", "ASU-0412_failed", "", "XFG", "212.0", "bad", "70", "12", "0", "3", "11800", "40", "0.604",
                 "C241T", "S:D614G", ""])]
write("lab/viral_genome/nextclade.tsv", "\n".join(nc) + "\n")

# ---------------------------------------------------------------------------
# 6. Lab: bacterial genomes  ->  Lab > Import results > Bacterial genome
#    AMRFinderPlus output (required), mlst output and chewBBACA allele calls (optional).
# ---------------------------------------------------------------------------
AMR_HEAD = ["Protein identifier", "Contig id", "Start", "Stop", "Strand", "Gene symbol", "Sequence name", "Scope",
            "Element type", "Element subtype", "Class", "Subclass", "Method", "Target length", "Reference sequence length",
            "% Coverage of reference sequence", "% Identity to reference sequence", "Alignment length",
            "Accession of closest sequence", "Name of closest sequence", "HMM id", "HMM description"]
def amr(hits):
    lines = ["\t".join(AMR_HEAD)]
    for i, (gene, name, etype, cls, sub, cov, ident) in enumerate(hits, 1):
        lines.append("\t".join(["NA", f"contig_{i}", str(1000 * i), str(1000 * i + 860), "+", gene, name, "core", "AMR", etype,
                                cls, sub, "EXACTX" if ident == 100 else "BLASTX", "287", "287", f"{cov:.2f}", f"{ident:.2f}", "287", "NA", name, "NA", "NA"]))
    return "\n".join(lines) + "\n"

# Salmonella from P-1019: same resistance genes and almost the same allele profile as the West Valley outbreak isolates.
write("lab/bacterial_genome/P-1019_salmonella/amrfinder.tsv", amr([
    ("blaTEM-1", "class A broad-spectrum beta-lactamase TEM-1", "AMR", "BETA-LACTAM", "BETA-LACTAM", 100, 100),
    ("gyrA_D87Y", "Salmonella enterica quinolone resistant GyrA", "POINT", "QUINOLONE", "QUINOLONE", 100, 100)]))
write("lab/bacterial_genome/P-1019_salmonella/mlst.tsv", "P-1019_assembly.fasta\tsenterica\t11\taroC(5)\tdnaN(2)\themD(3)\thisD(7)\tpurE(6)\tsucA(6)\tthrA(11)\n")
# cgMLST profile (50 loci in the demo scheme): the demo outbreak isolate from P-1013 with 2 loci changed.
outbreak = [17,4,19,30,26,13,3,40,2,3,39,18,38,27,11,16,13,13,2,19,5,1,16,13,6,38,11,10,32,29,10,62,19,37,8,1,20,5,7,5,37,9,23,16,20,31,5,19,25,31]
p1019 = list(outbreak); p1019[6] = 74; p1019[40] = "INF-91"; p1019[17] = "LNF"      # 2 new alleles, 1 locus not found
write("lab/bacterial_genome/P-1019_salmonella/results_alleles.tsv",
      "FILE\t" + "\t".join(f"locus_{i:03d}.fasta" for i in range(1, 51)) + "\nP-1019_assembly.fasta\t" + "\t".join(map(str, p1019)) + "\n")

# Klebsiella from P-1012: ESBL clone ST307 with CTX-M-15.
write("lab/bacterial_genome/P-1012_klebsiella/amrfinder.tsv", amr([
    ("blaCTX-M-15", "class A extended-spectrum beta-lactamase CTX-M-15", "AMR", "BETA-LACTAM", "CEPHALOSPORIN", 100, 100),
    ("blaSHV-28", "class A beta-lactamase SHV-28", "AMR", "BETA-LACTAM", "BETA-LACTAM", 100, 99.9),
    ("sul2", "sulfonamide-resistant dihydropteroate synthase Sul2", "AMR", "SULFONAMIDE", "SULFONAMIDE", 100, 100),
    ("dfrA14", "trimethoprim-resistant dihydrofolate reductase DfrA14", "AMR", "TRIMETHOPRIM", "TRIMETHOPRIM", 100, 100)]))
write("lab/bacterial_genome/P-1012_klebsiella/mlst.tsv", "P-1012_assembly.fasta\tklebsiella\t307\tgapA(4)\tinfB(1)\tmdh(2)\tpgi(52)\tphoE(1)\trpoB(1)\ttonB(7)\n")

# ---------------------------------------------------------------------------
# 7. Social posts and other text for the NLP worker  ->  py sentinel_worker.py ingest ../sample-data/nlp/posts.csv
#    Columns: source, posted_at, text, demo (true = example data, removable from the demo-data page).
# ---------------------------------------------------------------------------
posts = [
    ("reddit", 3, "whole floor at century hall is coughing nonstop, i can barely breathe at night lol"),
    ("x", 5, "poly campus is a germ factory rn. runny nose, cough, my roommate has it too"),
    ("tiktok", 8, "day 3 of this cold at asu poly, voice is gone and my chest is tight"),
    ("school", 20, "Polytechnic campus health notice: several students have reported cough and fever this week. Wash hands and stay home if sick."),
    ("reddit", 26, "anyone else at sonora get food poisoning? diarrhea and fever since monday"),
    ("x", 30, "this new album is sick, on repeat all week"),
    ("reddit", 40, "no fever but my throat is killing me, downtown campus"),
    ("youtube", 50, "Vlog: finals week at the MU, everyone looks exhausted but nobody is sick yet"),
]
rows = ["source,posted_at,text,demo"] + [f'{s},{stamp(h)},"{t}",true' for s, h, t in posts]
write("nlp/posts.csv", "\n".join(rows) + "\n")

# ---------------------------------------------------------------------------
# 8. A news feed (RSS)  ->  py sentinel_worker.py rss ../sample-data/nlp/news_feed.xml
#    A practice feed: the worker marks it as example data and moves its dates up to today.
# ---------------------------------------------------------------------------
def item(i, hours, title, desc):
    when = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    return f"""    <item>
      <title>{title}</title>
      <link>https://example.com/sample-news/{i}</link>
      <guid isPermaLink="false">sample-{i}</guid>
      <pubDate>{when}</pubDate>
      <description>{desc}</description>
    </item>"""
items = [
    item(1, 4, "RSV cases climbing among ASU Polytechnic students", "Campus health staff at the Polytechnic campus in Mesa say more students are coming in with cough, congestion and fever. Several tested positive for RSV."),
    item(2, 30, "Third Salmonella case linked to West Valley food truck, now on the Tempe campus", "County investigators say the new case, a Tempe student, ate at the same truck. All three had diarrhea, fever and stomach cramps."),
    item(3, 52, "County urges fall vaccines as respiratory season begins", "Flu and COVID-19 shots are available at pharmacies and campus clinics."),
    item(4, 70, "Sun Devils clinch bowl eligibility with late field goal", "The kick capped a 12-play drive in the final minute."),
]
write("nlp/news_feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- PRACTICE FEED for testing Campus Sentinel. Every story is made up; links point to example.com. -->
<rss version="2.0">
  <channel>
    <title>Sample Campus News (practice feed)</title>
    <link>https://example.com/sample-news</link>
    <description>Made-up stories for testing Campus Sentinel. Not a real news outlet.</description>
{chr(10).join(items)}
  </channel>
</rss>
""")
print("\nDone. See README.md in this folder for where each file goes.")
