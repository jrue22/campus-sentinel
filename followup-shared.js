// Campus Sentinel: shared by followup.html (the person) and followups.html (staff).
// Diagnoses people can report, and the syndrome each one should fall under, so staff can
// compare them with the label the symptom rules gave the report.
window.FollowupShared = {
  DEMO_KEY: "sentinel-followups",
  DX: {
    flu:        { name: "Influenza (flu)",                        syndrome: "ili" },
    covid:      { name: "COVID-19",                               syndrome: "ili" },
    rsv:        { name: "RSV",                                    syndrome: "resp" },
    cold:       { name: "Common cold or other virus",             syndrome: "resp" },
    strep:      { name: "Strep throat",                           syndrome: "ili" },
    mono:       { name: "Mono",                                   syndrome: "ili" },
    noro:       { name: "Norovirus or stomach virus",             syndrome: "gi" },
    foodpoison: { name: "Food poisoning (Salmonella, E. coli...)", syndrome: "gi" },
    allergy:    { name: "Allergies",                              syndrome: "resp" },
    skin:       { name: "Skin infection or rash illness",         syndrome: "skin" },
    other:      { name: "Something else",                         syndrome: null },
    none:       { name: "No diagnosis",                           syndrome: null },
  },
};
