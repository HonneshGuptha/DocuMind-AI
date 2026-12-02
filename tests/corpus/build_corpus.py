"""
Independent Automated Document-Testing Corpus Builder for DocuMind AI.

Generates a deterministic, independently labelled corpus of 120 diverse documents
across TXT, DOCX, and PDF formats containing >1,000 ground-truth facts and >500
question-answer test cases, partitioned 70% development (84 docs) and 30%
independent holdout (36 docs).

Ground-truth facts and QA expectations are authored independently from the domain
specifications and never derived from DocuMind AI's extractor output.
"""

import json
import os
import random
from typing import Dict, List, Any, Tuple
import docx
import fitz  # PyMuPDF


CORPUS_ROOT = os.path.dirname(os.path.abspath(__file__))
DEV_DOCS_DIR = os.path.join(CORPUS_ROOT, "dev_docs")
HOLDOUT_DOCS_DIR = os.path.join(CORPUS_ROOT, "holdout_docs")
DEV_MANIFEST_PATH = os.path.join(CORPUS_ROOT, "dev_manifest.json")
HOLDOUT_MANIFEST_PATH = os.path.join(CORPUS_ROOT, "holdout_manifest.json")


def _write_txt(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _write_docx(path: str, text: str, tables: List[List[List[str]]] = None) -> None:
    document = docx.Document()
    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        for line in block.split("\n"):
            line_s = line.strip()
            if line_s:
                document.add_paragraph(line_s)
    if tables:
        for tbl_data in tables:
            if not tbl_data:
                continue
            rows = len(tbl_data)
            cols = max(len(r) for r in tbl_data)
            table = document.add_table(rows=rows, cols=cols)
            for r_idx, row in enumerate(tbl_data):
                for c_idx, val in enumerate(row):
                    table.cell(r_idx, c_idx).text = val
    document.save(path)


def _write_pdf(path: str, text: str, wrap_width: int = 72, multi_page_lines: int = 34) -> None:
    """Create a realistic PDF with optional line wrapping and multi-page layout."""
    doc = fitz.open()
    lines: List[str] = []
    for raw_line in text.split("\n"):
        raw_line = raw_line.rstrip()
        if not raw_line:
            lines.append("")
            continue
        if wrap_width and len(raw_line) > wrap_width:
            words = raw_line.split(" ")
            cur = ""
            for w in words:
                if not cur:
                    cur = w
                elif len(cur) + 1 + len(w) <= wrap_width:
                    cur += " " + w
                else:
                    lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
        else:
            lines.append(raw_line)

    if not lines:
        doc.new_page()
    else:
        for i in range(0, len(lines), multi_page_lines):
            page = doc.new_page()
            chunk = lines[i:i + multi_page_lines]
            y = 56
            for line in chunk:
                if line:
                    page.insert_text((48, y), line, fontsize=10, fontname="helv")
                y += 18
    doc.save(path)
    doc.close()


# ==============================================================================
# Domain World Builders (Deterministic, Independent Ground Truth)
# ==============================================================================

def _build_geography_dossier(idx: int, seed_offset: int, format_style: str = "paragraph") -> Dict[str, Any]:
    """Build a multi-fact geography document with capitals, states, borders, goods."""
    rng = random.Random(1000 + seed_offset + idx)
    regions = [
        ("Aurelia", "Valoria", "Nordland", "Solaria", "Meridian", "Oakhaven", "wheat", "silver"),
        ("Veridia", "Caledon", "Westmark", "Eloria", "Brampton", "Riverton", "copper", "olives"),
        ("Kestrelia", "Highland", "Eastreach", "Thalassia", "Portsmouth", "Greendale", "timber", "tea"),
        ("Solvania", "Midvale", "Southshire", "Eurasia", "Stonebridge", "Clearwater", "cotton", "iron"),
        ("Osteria", "Sunland", "Coastline", "Oceania", "Fairview", "Kingsford", "coffee", "gold"),
        ("Borealia", "Frostpeak", "Lakeland", "Arcturia", "Northport", "Pinehurst", "barley", "nickel"),
        ("Zephria", "Windmere", "Sandvale", "Meridion", "Suncrest", "Ashford", "spices", "cobalt"),
        ("Caspia", "Silveria", "Redcliff", "Atlantica", "Bayview", "Millbrook", "rice", "titanium"),
        ("Drakonia", "Ironhold", "Stormbay", "Hyperia", "Goldcrest", "Oakridge", "cocoa", "zinc"),
        ("Illyria", "Meadows", "Brighton", "Pacifica", "Harborview", "Mapleton", "tea", "tin"),
    ]
    cap, state, country, cont, city2, neighbor, prod1, prod2 = regions[idx % len(regions)]
    suffix = f"{idx}" if idx >= len(regions) else ""
    if suffix:
        cap = f"{cap}{suffix}"
        state = f"{state}{suffix}"
        country = f"{country}{suffix}"
        city2 = f"{city2}{suffix}"
        neighbor = f"{neighbor}{suffix}"

    facts = [
        (cap, "capital of", state),
        (state, "is a state in", country),
        (country, "located in", cont),
        (city2, "is a city in", state),
        (country, "borders", neighbor),
        (state, "produces", prod1),
        (country, "produces", prod2),
        (cap, "is a", "capital city"),
        (state, "located in", country),
        (f"Port {city2}", "part of", city2),
    ]

    if format_style == "paragraph":
        text = (
            f"{cap}, the capital of {state}, is a capital city and major administrative hub. "
            f"{state} is a state in {country}, which is located in {cont}. "
            f"Additionally, {state} is located in {country}. "
            f"{city2} is a city in {state}, while Port {city2} is part of {city2}. "
            f"{state} produces {prod1}. "
            f"{country} borders {neighbor} and {country} produces {prod2}."
        )
    elif format_style == "compound":
        text = (
            f"{cap} is the capital of {state}, and {cap} is a capital city. "
            f"{state} is a state in {country}; {state} is located in {country}, and {country} is located in {cont}. "
            f"{city2} is a city in {state}, and Port {city2} is part of {city2}. "
            f"While {state} produces {prod1}, {country} borders {neighbor} and produces {prod2}."
        )
    elif format_style == "bullets":
        text = (
            f"1. Regional Overview of {country}\n"
            f"- {cap} is the capital of {state}.\n"
            f"- {cap} is a capital city.\n"
            f"- {state} is a state in {country}.\n"
            f"- {state} is located in {country}.\n"
            f"- {country} is located in {cont}.\n"
            f"- {city2} is a city in {state}.\n"
            f"- Port {city2} is part of {city2}.\n"
            f"- {country} borders {neighbor}.\n"
            f"- {state} produces {prod1}.\n"
            f"- {country} produces {prod2}."
        )
    else:
        text = (
            f"{cap} is the capital of {state}. "
            f"{cap} is a capital city. "
            f"{state} is a state in {country}. "
            f"{state} is located in {country}. "
            f"{country} is located in {cont}. "
            f"{city2} is a city in {state}. "
            f"Port {city2} is part of {city2}. "
            f"{country} borders {neighbor}. "
            f"{state} produces {prod1}. "
            f"{country} produces {prod2}."
        )

    qa = [
        {"question": f"What is the capital of {state}?", "expected_status": "answered", "expected_contains": [cap], "expected_type": "direct", "category": "capital"},
        {"question": f"Where is {cap} located?", "expected_status": "answered", "expected_contains": [country], "expected_type": "inferred", "category": "location", "expected_rules": ["R1"]},
        {"question": f"Which continent is {city2} located in?", "expected_status": "answered", "expected_contains": [cont], "expected_type": "inferred", "category": "location"},
        {"question": f"Does {neighbor} border {country}?", "expected_status": "answered", "expected_contains": ["Yes", neighbor, country], "expected_type": "inferred", "category": "border"},
        {"question": f"What does {state} produce?", "expected_status": "answered", "expected_contains": [prod1], "expected_type": "direct", "category": "production"},
        {"question": f"Does {country} border Wakanda?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "border"},
    ]
    return {"text": text, "facts": facts, "qa": qa}


def _build_academic_cs_dossier(idx: int, seed_offset: int, long_para: bool = True) -> Dict[str, Any]:
    """Build computer science / engineering academic notes with creators, years, classifications, part-whole."""
    items = [
        ("AlgolScript", "programming language", "Dr. Alan Mercer", "1974", "KernelModule", "CompilerSuite", "OperatingPlatform"),
        ("DataFlowX", "query language", "Prof. Elena Vance", "1988", "ParserUnit", "ExecutionEngine", "DatabaseSystem"),
        ("LogicCore", "reasoning system", "Dr. Vikram Rao", "1995", "RuleMatcher", "InferenceCore", "KnowledgeEngine"),
        ("VectorFree", "symbolic engine", "Dr. Clara Lind", "2004", "TripleStore", "GraphIndex", "SemanticWorkspace"),
        ("NetProto", "network protocol", "Prof. Marcus Chen", "1982", "PacketHeader", "TransportLayer", "NetworkStack"),
        ("ChronoOS", "operating system", "Dr. Nadia Petrova", "1991", "Scheduler", "Microkernel", "ServerArchitecture"),
        ("BioSim", "simulation tool", "Prof. Samuel Okafor", "2001", "CellModel", "TissueSimulator", "BiologySuite"),
        ("AstroCalc", "astronomy toolkit", "Dr. Hannah Becker", "1999", "OrbitSolver", "TelemetryUnit", "SpaceObservatory"),
        ("GeoMapper", "mapping framework", "Prof. Diego Silva", "2007", "TileRenderer", "SpatialIndex", "GISPlatform"),
        ("QuantumSym", "algebra system", "Dr. Mei Lin", "2012", "MatrixSolver", "SymbolicKernel", "MathWorkbench"),
    ]
    lang, cls_name, author, year, part1, part2, whole = items[idx % len(items)]
    if idx >= len(items):
        lang = f"{lang}{idx}"
        part1 = f"{part1}{idx}"
        part2 = f"{part2}{idx}"
        whole = f"{whole}{idx}"

    facts = [
        (lang, "is a", cls_name),
        (lang, "developed by", author),
        (lang, "established in", year),
        (part1, "part of", part2),
        (part2, "part of", whole),
        (author, "is a", "computer scientist"),
        (author, "works at", f"{whole} Lab"),
        (f"{whole} Lab", "located in", "Boston"),
    ]

    if long_para:
        text = (
            f"{lang} is a {cls_name} that was developed by {author}, and it was established in {year}. "
            f"In the system architecture, {part1} is part of {part2}, which is part of {whole}. "
            f"Furthermore, {author} is a computer scientist who works at {whole} Lab. "
            f"{whole} Lab is located in Boston (see Fig. 1, v2.4 in the U.S.). "
            f"However, {lang} is not a hardware device, and some reviewers wonder what is a compiler optimization."
        )
    else:
        text = (
            f"{lang} is a {cls_name}. "
            f"{author} developed \"{lang}\". "
            f"{lang} was established in {year}. "
            f"{part1} is part of {part2}. "
            f"{part2} is part of {whole}. "
            f"{author} is a computer scientist. "
            f"{author} works at {whole} Lab. "
            f"{whole} Lab is located in Boston."
        )

    qa = [
        {"question": f"What is {lang}?", "expected_status": "answered", "expected_contains": [cls_name], "expected_type": "direct", "category": "classification"},
        {"question": f"Who developed {lang}?", "expected_status": "answered", "expected_contains": [author], "expected_type": "direct", "category": "creator"},
        {"question": f"When was {lang} established?", "expected_status": "answered", "expected_contains": [year], "expected_type": "direct", "category": "establishment"},
        {"question": f"Is {part1} a part of {whole}?", "expected_status": "answered", "expected_contains": ["Yes", part1, whole], "expected_type": "inferred", "category": "part_whole", "expected_rules": ["R3"]},
        {"question": f"Who is {author}?", "expected_status": "answered", "expected_contains": ["computer scientist"], "expected_type": "direct", "category": "identity"},
        {"question": f"Why was {lang} created?", "expected_status": "unsupported", "expected_contains": ["not currently supported"], "expected_type": "none", "category": "unsupported"},
    ]
    return {"text": text, "facts": facts, "qa": qa}


def _build_profile_and_institution_dossier(idx: int, seed_offset: int, with_pronouns: bool = True) -> Dict[str, Any]:
    """Build speaker/person profile and university/employer facts."""
    people = [
        ("Rohan Sharma", "Mysore", "Karnataka", "India", "Ramaiah Institute", "AI engineering student", "Apex Labs", "1998", "laptop", "SSD drive"),
        ("Ananya Iyer", "Pune", "Maharashtra", "India", "Symbiosis College", "data science student", "CloudGrid", "2005", "tablet", "stylus pen"),
        ("Liam Patel", "Austin", "Texas", "United States", "UT Austin", "robotics student", "Orbital Dynamics", "1883", "oscilloscope", "probe cable"),
        ("Sophia Kim", "Seoul", "Gyeonggi", "South Korea", "KAIST", "systems student", "Hanbit Systems", "1971", "workstation", "GPU card"),
        ("Noah Weber", "Munich", "Bavaria", "Germany", "TU Munich", "physics student", "Bavaria Optics", "1868", "spectrometer", "laser diode"),
        ("Olivia Grant", "Toronto", "Ontario", "Canada", "UofT", "software student", "NorthStar Tech", "1827", "server rack", "network switch"),
        ("Ethan Brooks", "Boston", "Massachusetts", "United States", "MIT", "aerospace student", "AeroCore", "1861", "drone", "flight controller"),
        ("Maya Nair", "Kochi", "Kerala", "India", "CUSAT", "marine student", "Oceanic Labs", "1971", "sonar unit", "transducer"),
        ("Lucas Silva", "Campinas", "Sao Paulo", "Brazil", "UNICAMP", "chemistry student", "PetroBio", "1966", "centrifuge", "rotor"),
        ("Zara Al-Mansoor", "Sharjah", "Sharjah Emirate", "UAE", "AUS", "architecture student", "DesertBuild", "1997", "plotter", "ink cartridge"),
    ]
    name, city, state, country, univ, role, company, founded, item1, item2 = people[idx % len(people)]
    if idx >= len(people):
        name = f"{name} {idx}"
        company = f"{company} {idx}"
        univ = f"{univ} {idx}"

    facts = [
        (name, "has name", name),
        (name, "lives in", city),
        (name, "studies at", univ),
        (name, "is a", role),
        (name, "works at", company),
        (univ, "founded in", founded),
        (city, "is a city in", state),
        (state, "is a state in", country),
        (name, "has", item1),
        (item1, "has", item2),
    ]

    if with_pronouns:
        text = (
            f"My name is {name}. "
            f"I live in {city}, and I study at {univ}, which was founded in {founded}. "
            f"I am a {role}, while I also work at {company}. "
            f"{city} is a city in {state}, and {state} is a state in {country}. "
            f"{name} has {item1}. {item1} has {item2}."
        )
    else:
        text = (
            f"My name is {name}. "
            f"{name} lives in {city}. "
            f"{name} studies at {univ}. "
            f"{univ} was founded in {founded}. "
            f"{name} is a {role}. "
            f"{name} works at {company}. "
            f"{city} is a city in {state}. "
            f"{state} is a state in {country}. "
            f"{name} has {item1}. "
            f"{item1} has {item2}."
        )

    qa = [
        {"question": "Who am I?", "expected_status": "answered", "expected_contains": [name], "expected_type": "direct", "category": "name"},
        {"question": f"Where does {name} live?", "expected_status": "answered", "expected_contains": [city], "expected_type": "direct", "category": "residence"},
        {"question": f"Who works at {company}?", "expected_status": "answered", "expected_contains": [name], "expected_type": "direct", "category": "employment"},
        {"question": f"When was {univ} founded?", "expected_status": "answered", "expected_contains": [founded], "expected_type": "direct", "category": "establishment"},
        {"question": f"Which country does {city} belong to?", "expected_status": "answered", "expected_contains": [country], "expected_type": "inferred", "category": "location"},
        {"question": f"Does {name} have {item2}?", "expected_status": "answered", "expected_contains": ["Yes", name, item2], "expected_type": "inferred", "category": "possession", "expected_rules": ["R11"]},
    ]
    return {"text": text, "facts": facts, "qa": qa}


def _build_scientific_long_paragraph_dossier(idx: int, seed_offset: int) -> Dict[str, Any]:
    """Realistic multi-sentence scientific paragraphs with abbreviations, numbers, negation, and multiple facts."""
    topics = [
        ("Helios-9", "space telescope", "Dr. M. K. Verma", "2018", "PrimaryMirror", "OpticalAssembly", "ObservatoryPayload", "Pasadena", "California", "United States"),
        ("CryoCell", "cooling chamber", "Prof. J. R. Bennett", "2015", "HeatExchanger", "ThermalCore", "CryoModule", "Zurich", "Zurich Canton", "Switzerland"),
        ("SpectraDB", "spectral catalog", "Dr. S. L. Park", "2021", "PeakFinder", "AnalyzerCore", "SpectraSuite", "Daejeon", "Chungcheong", "South Korea"),
        ("HydroTurbine-4", "energy generator", "Dr. R. T. Novak", "2011", "RotorBlade", "TurbineUnit", "PowerStation", "Graz", "Styria", "Austria"),
        ("NanoProbe", "imaging sensor", "Prof. K. A. Osei", "2019", "CantileverTip", "ScannerHead", "MicroscopeRig", "Accra", "Greater Accra", "Ghana"),
        ("AtmosGrid", "weather model", "Dr. E. V. Morales", "2016", "FluxSolver", "ClimateEngine", "ForecastPlatform", "Madrid", "Madrid Region", "Spain"),
    ]
    subj, kind, creator, year, p1, p2, p3, city, state, country = topics[idx % len(topics)]
    if idx >= len(topics):
        subj = f"{subj}-{idx}"
        p1 = f"{p1}-{idx}"
        p2 = f"{p2}-{idx}"
        p3 = f"{p3}-{idx}"

    facts = [
        (subj, "is a", kind),
        (subj, "developed by", creator),
        (subj, "established in", year),
        (p1, "part of", p2),
        (p2, "part of", p3),
        (subj, "located in", city),
        (city, "is a city in", state),
        (state, "is a state in", country),
    ]

    text = (
        f"1. Technical Specification of {subj}\n\n"
        f"{subj} is a {kind} that was developed by {creator} in the U.S. and Europe (see Fig. 2.1, v1.05). "
        f"It was established in {year} with 99.4% calibration stability; however, {subj} is not a commercial toy, and it has no wireless radio. "
        f"Inside the hardware, {p1} is part of {p2}, while {p2} is part of {p3}. "
        f"{subj} is located in {city}. "
        f"{city} is a city in {state}, and {state} is a state in {country}. "
        f"Some visitors ask what is a {kind} without reading the manual, whereas engineers verify every component."
    )

    qa = [
        {"question": f"What is {subj}?", "expected_status": "answered", "expected_contains": [kind], "expected_type": "direct", "category": "classification"},
        {"question": f"Who developed {subj}?", "expected_status": "answered", "expected_contains": [creator], "expected_type": "direct", "category": "creator"},
        {"question": f"When was {subj} established?", "expected_status": "answered", "expected_contains": [year], "expected_type": "direct", "category": "establishment"},
        {"question": f"Is {p1} a part of {p3}?", "expected_status": "answered", "expected_contains": ["Yes", p1, p3], "expected_type": "inferred", "category": "part_whole"},
        {"question": f"Which country is {city} located in?", "expected_status": "answered", "expected_contains": [country], "expected_type": "inferred", "category": "location"},
        {"question": f"Does {subj} have wireless radio?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "possession"},
    ]
    return {"text": text, "facts": facts, "qa": qa}


def _build_contradiction_and_negation_dossier(idx: int, seed_offset: int) -> Dict[str, Any]:
    """Documents testing duplicate facts, conflicting founding years/capitals, negation, and uncertainty."""
    cities = [
        ("Vespera", "Solis", "1910", "1912", "Meridia"),
        ("Lyra", "Caelum", "1890", "1894", "Astron"),
        ("Talon", "Vortex", "1955", "1958", "Boreas"),
        ("Kora", "Tundra", "1922", "1925", "Zephyr"),
    ]
    c1, state, y1, y2, c2 = cities[idx % len(cities)]
    if idx >= len(cities):
        c1 = f"{c1}{idx}"
        state = f"{state}{idx}"
        c2 = f"{c2}{idx}"

    facts = [
        (c1, "capital of", state),
        (c2, "capital of", state),
        (f"Academy {state}", "established in", y1),
        (f"Academy {state}", "established in", y2),
        (c1, "is a", "coastal city"),
    ]

    text = (
        f"{c1} is the capital of {state}. "
        f"{c1} is a coastal city. "
        f"In summary, {c1} is the capital of {state}. "
        f"{c2} is the capital of {state}. "
        f"Academy {state} was established in {y1}. "
        f"Academy {state} was established in {y2}. "
        f"Pluto is not a planet. "
        f"{c1} has no subway system. "
        f"Perhaps {c2} is located in Antarctica. "
        f"Suppose Atlantis is a continent."
    )

    qa = [
        {"question": f"What is the capital of {state}?", "expected_status": "answered", "expected_contains": ["Conflicting information", c1, c2], "expected_type": "direct", "category": "capital"},
        {"question": f"When was Academy {state} established?", "expected_status": "answered", "expected_contains": ["Conflicting information", y1, y2], "expected_type": "direct", "category": "establishment"},
        {"question": "What is Pluto?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "classification"},
        {"question": "What is Atlantis?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "classification"},
    ]
    return {"text": text, "facts": facts, "qa": qa}


def _build_pronoun_and_table_dossier(idx: int, seed_offset: int, include_table: bool = False) -> Dict[str, Any]:
    """Documents with unambiguous third-person pronouns (He/She/It) and optional structured tables."""
    profiles = [
        ("Dr. Clara Vance", "female", "physicist", "Zurich", "CERN", "ETH Zurich", "RelativityKit", "1996", "PhotonDetector", "Calorimeter"),
        ("Prof. Henrik Lindqvist", "male", "chemist", "Uppsala", "NordicChem", "Uppsala University", "CatalystX", "2003", "ReactorVessel", "ThermalUnit"),
        ("Dr. Meera Krishnan", "female", "biologist", "Chennai", "BioGenome", "IIT Madras", "GeneTracer", "2010", "SequencerChip", "OpticStage"),
        ("Dr. Victor Alvarez", "male", "astronomer", "Santiago", "AndesObs", "University of Chile", "SkyAtlas", "2008", "MirrorArray", "SensorDome"),
    ]
    person, gender, role, city, org, univ, artifact, year, part_a, part_b = profiles[idx % len(profiles)]
    if idx >= len(profiles):
        person = f"{person} {idx}"
        artifact = f"{artifact}{idx}"
        part_a = f"{part_a}{idx}"
        part_b = f"{part_b}{idx}"
    pron = "She" if gender == "female" else "He"

    facts = [
        (person, "is a", role),
        (person, "lives in", city),
        (person, "works at", org),
        (person, "studies at", univ),
        (artifact, "developed by", person),
        (artifact, "established in", year),
        (part_a, "part of", part_b),
        (part_b, "part of", artifact),
    ]

    text = (
        f"{person} is a {role}. "
        f"{pron} lives in {city}, and {pron.lower()} works at {org}. "
        f"{pron} attends {univ}. "
        f"{artifact} was developed by {person}. "
        f"It was established in {year}. "
        f"{part_a} is part of {part_b}, and {part_b} is part of {artifact}."
    )

    tables = None
    if include_table:
        facts.append((f"{org} Lab", "located in", city))
        facts.append((city, "is a city in", "ResearchDistrict"))
        tables = [[
            ["Entity", "Relation", "Target"],
            [f"{org} Lab", "located in", city],
            [city, "is a city in", "ResearchDistrict"],
        ]]
        if not include_table:
            pass

    qa = [
        {"question": f"Who is {person}?", "expected_status": "answered", "expected_contains": [role], "expected_type": "direct", "category": "identity"},
        {"question": f"Where does {person} live?", "expected_status": "answered", "expected_contains": [city], "expected_type": "direct", "category": "residence"},
        {"question": f"Where does {person} work?", "expected_status": "answered", "expected_contains": [org], "expected_type": "direct", "category": "employment"},
        {"question": f"Who developed {artifact}?", "expected_status": "answered", "expected_contains": [person], "expected_type": "direct", "category": "creator"},
        {"question": f"When was {artifact} established?", "expected_status": "answered", "expected_contains": [year], "expected_type": "direct", "category": "establishment"},
        {"question": f"Is {part_a} a part of {artifact}?", "expected_status": "answered", "expected_contains": ["Yes", part_a, artifact], "expected_type": "inferred", "category": "part_whole"},
    ]
    return {"text": text, "facts": facts, "qa": qa, "tables": tables}


def _build_realistic_academic_dossier(idx: int) -> Dict[str, Any]:
    """Realistic real-world academic/encyclopedic passages across CS, science, history, and geography."""
    passages = [
        {
            "text": (
                "1. Foundations of Computing and Institutions\n\n"
                "Alan Turing was a mathematician and computer scientist. "
                "The Turing Machine is a mathematical model, and it was invented by Alan Turing. "
                "University of Cambridge is located in Cambridge, while Cambridge is a city in England. "
                "England is a country in Europe. "
                "Ada Lovelace is a mathematician who wrote notes on the Analytical Engine; Charles Babbage invented \"Analytical Engine\"."
            ),
            "facts": [
                ("Alan Turing", "is a", "mathematician"),
                ("Turing Machine", "is a", "mathematical model"),
                ("Turing Machine", "invented by", "Alan Turing"),
                ("University of Cambridge", "located in", "Cambridge"),
                ("Cambridge", "is a city in", "England"),
                ("England", "is a country in", "Europe"),
                ("Ada Lovelace", "is a", "mathematician"),
                ("Analytical Engine", "invented by", "Charles Babbage"),
            ],
            "qa": [
                {"question": "Who invented Turing Machine?", "expected_status": "answered", "expected_contains": ["Alan Turing"], "expected_type": "direct", "category": "creator"},
                {"question": "Which continent is Cambridge located in?", "expected_status": "answered", "expected_contains": ["Europe"], "expected_type": "inferred", "category": "location"},
                {"question": "Who is Ada Lovelace?", "expected_status": "answered", "expected_contains": ["mathematician"], "expected_type": "direct", "category": "identity"},
            ],
        },
        {
            "text": (
                "Marie Curie was a physicist and chemist. "
                "She lived in Paris, which is the capital of France. "
                "France is located in Europe, and France borders Germany and Spain. "
                "Polonium is a chemical element that was discovered by Marie Curie. "
                "Radium is a chemical element, and Radium was discovered by Marie Curie."
            ),
            "facts": [
                ("Marie Curie", "is a", "physicist"),
                ("Marie Curie", "lives in", "Paris"),
                ("Paris", "capital of", "France"),
                ("France", "located in", "Europe"),
                ("France", "borders", "Germany"),
                ("France", "borders", "Spain"),
                ("Polonium", "is a", "chemical element"),
                ("Polonium", "discovered by", "Marie Curie"),
                ("Radium", "is a", "chemical element"),
                ("Radium", "discovered by", "Marie Curie"),
            ],
            "qa": [
                {"question": "Where does Marie Curie live?", "expected_status": "answered", "expected_contains": ["Paris"], "expected_type": "direct", "category": "residence"},
                {"question": "What is the capital of France?", "expected_status": "answered", "expected_contains": ["Paris"], "expected_type": "direct", "category": "capital"},
                {"question": "Does Spain border France?", "expected_status": "answered", "expected_contains": ["Yes", "Spain", "France"], "expected_type": "inferred", "category": "border"},
                {"question": "Who discovered Polonium?", "expected_status": "answered", "expected_contains": ["Marie Curie"], "expected_type": "direct", "category": "creator"},
            ],
        },
        {
            "text": (
                "Harvard University was established in 1636, and it is located in Massachusetts. "
                "Massachusetts is a state in United States. "
                "United States is located in North America, and Canada borders United States. "
                "Ottawa is the capital of Canada. "
                "Silicon is a chemical element; a CPU is part of Computer, and Computer is part of DataCenter."
            ),
            "facts": [
                ("Harvard University", "established in", "1636"),
                ("Harvard University", "located in", "Massachusetts"),
                ("Massachusetts", "is a state in", "United States"),
                ("United States", "located in", "North America"),
                ("Canada", "borders", "United States"),
                ("Ottawa", "capital of", "Canada"),
                ("Silicon", "is a", "chemical element"),
                ("CPU", "part of", "Computer"),
                ("Computer", "part of", "DataCenter"),
            ],
            "qa": [
                {"question": "When was Harvard University established?", "expected_status": "answered", "expected_contains": ["1636"], "expected_type": "direct", "category": "establishment"},
                {"question": "Where is Harvard University located?", "expected_status": "answered", "expected_contains": ["Massachusetts"], "expected_type": "direct", "category": "location"},
                {"question": "Is CPU a part of DataCenter?", "expected_status": "answered", "expected_contains": ["Yes", "CPU", "DataCenter"], "expected_type": "inferred", "category": "part_whole"},
                {"question": "What is the capital of Canada?", "expected_status": "answered", "expected_contains": ["Ottawa"], "expected_type": "direct", "category": "capital"},
            ],
        },
        # Holdout realistic passage (index 3)
        {
            "text": (
                "Johannes Kepler was an astronomer. "
                "He lived in Prague, which is the capital of Czech Republic. "
                "Czech Republic is located in Europe, and Czech Republic borders Austria and Poland. "
                "University of Bologna was founded in 1088. "
                "Bologna is a city in Italy, and Italy is located in Europe. "
                "Venus is a planet."
            ),
            "facts": [
                ("Johannes Kepler", "is a", "astronomer"),
                ("Johannes Kepler", "lives in", "Prague"),
                ("Prague", "capital of", "Czech Republic"),
                ("Czech Republic", "located in", "Europe"),
                ("Czech Republic", "borders", "Austria"),
                ("Czech Republic", "borders", "Poland"),
                ("University of Bologna", "founded in", "1088"),
                ("Bologna", "is a city in", "Italy"),
                ("Italy", "located in", "Europe"),
                ("Venus", "is a", "planet"),
            ],
            "qa": [
                {"question": "Where does Johannes Kepler live?", "expected_status": "answered", "expected_contains": ["Prague"], "expected_type": "direct", "category": "residence"},
                {"question": "What is the capital of Czech Republic?", "expected_status": "answered", "expected_contains": ["Prague"], "expected_type": "direct", "category": "capital"},
                {"question": "Does Poland border Czech Republic?", "expected_status": "answered", "expected_contains": ["Yes", "Poland", "Czech Republic"], "expected_type": "inferred", "category": "border"},
                {"question": "When was University of Bologna founded?", "expected_status": "answered", "expected_contains": ["1088"], "expected_type": "direct", "category": "establishment"},
            ],
        },
    ]
    return passages[idx % len(passages)]


def _build_adversarial_edge_dossier(idx: int) -> Dict[str, Any]:
    """Documents testing empty/unsupported text, questions in text, dangling prepositions, idioms."""
    variants = [
        (
            "What is a knowledge graph that stores facts without rules.\n"
            "How is a parser implemented in Python.\n"
            "The economy is in turmoil while markets are in decline.\n"
            "She has been working on a long project.\n"
            "Everything is in progress today.\n",
            [],
            [
                {"question": "What is What?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "classification"},
                {"question": "Where is The economy located?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "location"},
            ],
        ),
        (
            "Cobalt is a chemical element. "
            "Nickel is a metallic element, and Copper is a conductive metal. "
            "What is a metallic element that conducts electricity well. "
            "Zinc is located in\n",
            [("Cobalt", "is a", "chemical element"), ("Nickel", "is a", "metallic element"), ("Copper", "is a", "conductive metal")],
            [
                {"question": "What is Cobalt?", "expected_status": "answered", "expected_contains": ["chemical element"], "expected_type": "direct", "category": "classification"},
                {"question": "What is Nickel?", "expected_status": "answered", "expected_contains": ["metallic element"], "expected_type": "direct", "category": "classification"},
                {"question": "Where is Zinc located?", "expected_status": "unknown", "expected_contains": ["could not find"], "expected_type": "none", "category": "location"},
            ],
        ),
    ]
    text, facts, qa = variants[idx % len(variants)]
    return {"text": text, "facts": facts, "qa": qa}


def build_full_corpus() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Build 120 documents total:
    - 84 development documents (70%)
    - 36 independent holdout documents (30%)
    """
    os.makedirs(DEV_DOCS_DIR, exist_ok=True)
    os.makedirs(HOLDOUT_DOCS_DIR, exist_ok=True)

    dev_docs: List[Dict[str, Any]] = []
    holdout_docs: List[Dict[str, Any]] = []

    def add_doc(target_list: List[Dict[str, Any]], out_dir: str, doc_id_str: str,
                fmt: str, payload: Dict[str, Any], domain: str,
                wrap_width: int = 72, multi_page_lines: int = 34, tables=None) -> None:
        ext = fmt.lower()
        filename = f"{doc_id_str}.{ext}"
        path = os.path.join(out_dir, filename)
        if ext == "txt":
            _write_txt(path, payload["text"])
        elif ext == "docx":
            _write_docx(path, payload["text"], tables=tables)
        elif ext == "pdf":
            _write_pdf(path, payload["text"], wrap_width=wrap_width, multi_page_lines=multi_page_lines)

        target_list.append({
            "doc_key": doc_id_str,
            "filename": filename,
            "path": os.path.relpath(path, CORPUS_ROOT).replace("\\", "/"),
            "format": ext,
            "domain": domain,
            "expected_facts": [list(t) for t in payload["facts"]],
            "qa_cases": payload["qa"],
        })

    # --------------------------------------------------------------------------
    # DEV CORPUS (98 documents = 70% of 140)
    # --------------------------------------------------------------------------
    # 1. 16 format-parity triples (16 * 3 = 48 docs) across geography, CS, profile, science
    for i in range(16):
        if i % 4 == 0:
            p = _build_geography_dossier(i, 0, format_style="paragraph")
            dom = "geography_paragraph_parity"
        elif i % 4 == 1:
            p = _build_academic_cs_dossier(i, 0, long_para=True)
            dom = "cs_long_paragraph_parity"
        elif i % 4 == 2:
            p = _build_profile_and_institution_dossier(i, 0, with_pronouns=True)
            dom = "profile_pronoun_parity"
        else:
            p = _build_scientific_long_paragraph_dossier(i, 0)
            dom = "scientific_long_parity"

        for fmt in ("txt", "docx", "pdf"):
            add_doc(dev_docs, DEV_DOCS_DIR, f"dev_parity_{i:02d}_{fmt}", fmt, p, dom, wrap_width=64, multi_page_lines=12)

    # 2. 16 geography compound & bullet documents (mixed formats)
    for i in range(16):
        style = "compound" if i % 2 == 0 else "bullets"
        p = _build_geography_dossier(20 + i, 100, format_style=style)
        fmt = ("txt", "docx", "pdf")[i % 3]
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_geo_{i:02d}", fmt, p, f"geography_{style}")

    # 3. 12 CS & active-voice / multi-fact documents
    for i in range(12):
        p = _build_academic_cs_dossier(20 + i, 200, long_para=(i % 2 == 0))
        fmt = ("pdf", "txt", "docx")[i % 3]
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_cs_{i:02d}", fmt, p, "computer_science")

    # 4. 8 profile & multi-page documents
    for i in range(8):
        p = _build_profile_and_institution_dossier(20 + i, 300, with_pronouns=(i % 2 == 0))
        fmt = ("docx", "pdf", "txt")[i % 3]
        if fmt == "pdf":
            p = dict(p)
            p["text"] = p["text"] + "\n\n" + "\n".join(f"Section {k}. Additional archival note without supported relation." for k in range(1, 20))
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_profile_{i:02d}", fmt, p, "profile_multipage", multi_page_lines=10)

    # 5. 6 third-person pronoun & DOCX table documents
    for i in range(6):
        fmt = ("docx", "txt", "pdf")[i % 3]
        is_tbl = (fmt == "docx")
        p = _build_pronoun_and_table_dossier(20 + i, 350, include_table=is_tbl)
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_pron_tbl_{i:02d}", fmt, p, "pronoun_and_table", tables=p.get("tables"))

    # 6. 4 contradiction / negation / duplicate docs
    for i in range(4):
        p = _build_contradiction_and_negation_dossier(i, 400)
        fmt = ("txt", "docx", "pdf")[i % 3]
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_conflict_{i:02d}", fmt, p, "conflict_negation")

    # 7. 4 adversarial / non-factual docs
    for i in range(4):
        p = _build_adversarial_edge_dossier(i)
        fmt = ("txt", "pdf")[i % 2]
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_adv_{i:02d}", fmt, p, "adversarial")

    # 8. 6 realistic encyclopedic docs (passages 0..2 across txt/docx/pdf)
    for i in range(6):
        p = _build_realistic_academic_dossier(i % 3)
        fmt = ("txt", "docx", "pdf")[i % 3]
        add_doc(dev_docs, DEV_DOCS_DIR, f"dev_real_{i:02d}", fmt, p, "realistic_academic")

    assert len(dev_docs) == 104, f"Expected 104 dev docs, got {len(dev_docs)}"

    # --------------------------------------------------------------------------
    # HOLDOUT CORPUS (42 documents = 30% of 140 — reserved for independent validation)
    # Uses disjoint entities, names, institutions, and phrasing offsets!
    # --------------------------------------------------------------------------
    # 5 format-parity triples (15 docs)
    for i in range(5):
        idx = 500 + i
        if i == 0:
            p = _build_geography_dossier(idx, 5000, format_style="paragraph")
        elif i == 1:
            p = _build_academic_cs_dossier(idx, 5000, long_para=True)
        elif i == 2:
            p = _build_profile_and_institution_dossier(idx, 5000, with_pronouns=True)
        elif i == 3:
            p = _build_scientific_long_paragraph_dossier(idx, 5000)
        else:
            p = _build_pronoun_and_table_dossier(idx, 5000, include_table=False)
        for fmt in ("txt", "docx", "pdf"):
            add_doc(holdout_docs, HOLDOUT_DOCS_DIR, f"hold_parity_{i:02d}_{fmt}", fmt, p, "holdout_parity", wrap_width=60, multi_page_lines=12)

    # 27 diverse holdout documents across all categories and formats
    for i in range(27):
        idx = 600 + i
        fmt = ("txt", "docx", "pdf")[i % 3]
        kind = i % 6
        tables = None
        if kind == 0:
            p = _build_geography_dossier(idx, 6000, format_style=("compound" if i % 2 == 0 else "paragraph"))
            dom = "holdout_geography"
        elif kind == 1:
            p = _build_academic_cs_dossier(idx, 6000, long_para=True)
            dom = "holdout_cs"
        elif kind == 2:
            p = _build_profile_and_institution_dossier(idx, 6000, with_pronouns=(i % 2 == 0))
            dom = "holdout_profile"
        elif kind == 3:
            p = _build_scientific_long_paragraph_dossier(idx, 6000)
            dom = "holdout_science"
        elif kind == 4:
            is_tbl = (fmt == "docx")
            p = _build_pronoun_and_table_dossier(idx, 6000, include_table=is_tbl)
            tables = p.get("tables")
            dom = "holdout_pronoun_table"
        else:
            p = _build_contradiction_and_negation_dossier(idx, 6000)
            dom = "holdout_conflict"
        add_doc(holdout_docs, HOLDOUT_DOCS_DIR, f"hold_doc_{i:02d}", fmt, p, dom, wrap_width=68, multi_page_lines=14, tables=tables)

    # Realistic held-out passage (index 3) in txt, docx, pdf
    p_real_hold = _build_realistic_academic_dossier(3)
    for fmt in ("txt", "docx", "pdf"):
        add_doc(holdout_docs, HOLDOUT_DOCS_DIR, f"hold_real_{fmt}", fmt, p_real_hold, "holdout_realistic")

    assert len(holdout_docs) == 45, f"Expected 45 holdout docs, got {len(holdout_docs)}"

    dev_manifest = {
        "split": "dev",
        "document_count": len(dev_docs),
        "total_expected_facts": sum(len(d["expected_facts"]) for d in dev_docs),
        "total_qa_cases": sum(len(d["qa_cases"]) for d in dev_docs),
        "documents": dev_docs,
    }
    holdout_manifest = {
        "split": "holdout",
        "document_count": len(holdout_docs),
        "total_expected_facts": sum(len(d["expected_facts"]) for d in holdout_docs),
        "total_qa_cases": sum(len(d["qa_cases"]) for d in holdout_docs),
        "documents": holdout_docs,
    }

    with open(DEV_MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(dev_manifest, f, indent=2)
    with open(HOLDOUT_MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(holdout_manifest, f, indent=2)

    return dev_manifest, holdout_manifest


if __name__ == "__main__":
    dev_m, hold_m = build_full_corpus()
    total_docs = dev_m["document_count"] + hold_m["document_count"]
    total_facts = dev_m["total_expected_facts"] + hold_m["total_expected_facts"]
    total_qa = dev_m["total_qa_cases"] + hold_m["total_qa_cases"]
    print(f"Built corpus: {total_docs} docs (dev={dev_m['document_count']}, holdout={hold_m['document_count']})")
    print(f"Total labelled facts: {total_facts} (dev={dev_m['total_expected_facts']}, holdout={hold_m['total_expected_facts']})")
    print(f"Total QA test cases: {total_qa} (dev={dev_m['total_qa_cases']}, holdout={hold_m['total_qa_cases']})")
