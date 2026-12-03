"""
Extended 120-Case Automated Verification Suite for DocuMind AI.

Covers organizational hierarchies, definite/indefinite roles, colon-delimited
framing with attribution guards, compound conjunction splitting without subject
leakage, reporting Q&A grammar, copular/comparative/connectivity rules,
negation/uncertainty preservation, and cross-format TXT/DOCX/PDF parity.
"""

import io
from pathlib import Path
import pytest
import docx
import fitz
from werkzeug.datastructures import FileStorage

from modules.app_service import DocuMindService
from modules.knowledge_base.fact_extractor import FactExtractor


def _build_doc_bytes(fmt: str, text: str) -> bytes:
    if fmt == "txt":
        return text.encode("utf-8")
    if fmt == "docx":
        buf = io.BytesIO()
        d = docx.Document()
        for line in text.split("\n"):
            if line.strip():
                d.add_paragraph(line.strip())
        d.save(buf)
        return buf.getvalue()
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((48, 56), text, fontsize=10, fontname="helv")
        return pdf.tobytes()


# ==============================================================================
# Group A: 30 Cross-Format Organizational Dossier Tests (10 Companies x 3 Formats)
# ==============================================================================

_COMPANIES = [
    ("TechCorp", "Alice", "Bob", "Charlie", "Diana", "Eve", "Frank"),
    ("NovaSoft", "Arjun", "Bhavna", "Chirag", "Deepa", "Eshan", "Farah"),
    ("HeliosBio", "Elena", "Marcus", "Nadia", "Oscar", "Priya", "Quinn"),
    ("AeroGrid", "Rachel", "Simon", "Tara", "Umar", "Vera", "Walter"),
    ("QuantumLab", "Liam", "Maya", "Noah", "Olivia", "Peter", "Ruby"),
    ("GreenPeak", "Hannah", "Isaac", "Julia", "Kevin", "Laura", "Mason"),
    ("VortexSys", "Daniel", "Chloe", "Ethan", "Fiona", "George", "hazel"),
    ("AtlasPay", "Victor", "Wendy", "Xavier", "Yara", "Zane", "Claire"),
    ("MeridianAI", "Nikhil", "Pooja", "Rohan", "Sanya", "Tarun", "Uma"),
    ("CoreMed", "Arthur", "Beatrice", "Caleb", "Daphne", "Edward", "Flora"),
]

_GROUP_A_PARAMS = [
    (comp, fmt)
    for comp in _COMPANIES
    for fmt in ("txt", "docx", "pdf")
]


@pytest.mark.parametrize("company_tuple,fmt", _GROUP_A_PARAMS)
def test_group_a_org_hierarchy_cross_format(tmp_path: Path, company_tuple, fmt: str):
    """Verify full 11-fact extraction and multi-pattern Q&A across TXT, DOCX, and PDF."""
    org, ceo, cto, lead, sen, jun, hr = company_tuple
    text = (
        f"At {org}, the organizational structure is as follows: {ceo} is the CEO.\n"
        f"{cto} reports to {ceo} and is the CTO.\n"
        f"{lead} reports to {cto} and is the Lead Developer.\n"
        f"{sen} reports to {lead} and is a Senior Engineer.\n"
        f"{jun} also reports to {lead} but is a Junior Engineer.\n"
        f"{hr} reports to {cto} as well and is the Head of HR."
    )
    if fmt == "txt":
        raw_bytes = text.replace("\n", " ").encode("utf-8")
    else:
        raw_bytes = _build_doc_bytes(fmt, text)

    svc = DocuMindService(db_path=str(tmp_path / "db.sqlite"), upload_folder=str(tmp_path / "up"))
    up = svc.process_uploaded_file(FileStorage(stream=io.BytesIO(raw_bytes), filename=f"{org}.{fmt}"))
    assert up["status"] == "success"
    assert up["facts_extracted"] == 11

    triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in svc.repo.get_all_facts(limit=None)}
    assert (ceo.lower(), "is a", "ceo") in triples
    assert (cto.lower(), "reports to", ceo.lower()) in triples
    assert (cto.lower(), "is a", "cto") in triples
    assert (lead.lower(), "reports to", cto.lower()) in triples
    assert (lead.lower(), "is a", "lead developer") in triples
    assert (sen.lower(), "reports to", lead.lower()) in triples
    assert (sen.lower(), "is a", "senior engineer") in triples
    assert (jun.lower(), "reports to", lead.lower()) in triples
    assert (jun.lower(), "is a", "junior engineer") in triples
    assert (hr.lower(), "reports to", cto.lower()) in triples
    assert (hr.lower(), "is a", "head of hr") in triples

    q_ceo = svc.answer_question("Who is the CEO?")
    assert q_ceo["answer_status"] == "answered" and ceo.lower() in q_ceo["answer_text"].lower()

    q_mgr = svc.answer_question(f"Who does {sen} report to?")
    assert q_mgr["answer_status"] == "answered" and lead.lower() in q_mgr["answer_text"].lower()

    q_subs = svc.answer_question(f"Who reports to {cto}?")
    assert q_subs["answer_status"] == "answered"
    assert lead.lower() in q_subs["answer_text"].lower()
    assert hr.lower() in q_subs["answer_text"].lower()

    q_bool = svc.answer_question(f"Does {jun} report to {lead}?")
    assert q_bool["answer_status"] == "answered" and q_bool["answer_text"].startswith("Yes")


# ==============================================================================
# Group B: 24 Definite Roles, Colon Framing & Negative Framing Guard Cases
# ==============================================================================

_GROUP_B_PARAMS = [
    ("Alice is the CEO.", ("alice", "is a", "ceo")),
    ("Bob is the CTO.", ("bob", "is a", "cto")),
    ("Clara is the CFO.", ("clara", "is a", "cfo")),
    ("David is the COO.", ("david", "is a", "coo")),
    ("Priya is the CIO.", ("priya", "is a", "cio")),
    ("Nolan is the Director of Engineering.", ("nolan", "is a", "director of engineering")),
    ("Frank is the Head of HR.", ("frank", "is a", "head of hr")),
    ("Grace is the Chief Architect.", ("grace", "is a", "chief architect")),
    ("Henry is the Lead Developer.", ("henry", "is a", "lead developer")),
    ("Isabel was the Founder of Acme.", ("isabel", "is a", "founder of acme")),
    ("Dr. Sen is the Dean of Science.", ("dr. sen", "is a", "dean of science")),
    ("Karthik is the Principal Engineer.", ("karthik", "is a", "principal engineer")),
    ("Hierarchy Overview: Mira is the Managing Director.", ("mira", "is a", "managing director")),
    ("Leadership Roster: Owen is the Technical Lead.", ("owen", "is a", "technical lead")),
    ("Board Summary: Tess was the Co-Founder.", ("tess", "is a", "co-founder")),
    ("Under the revised charter, Bern is the capital of Helvetia.", ("bern", "capital of", "helvetia")),
    # Must NOT extract spurious facts (expected_triple = None):
    ("According to rumor: Bob is the CTO.", None),
    ("In a simulation: Alice is the CEO.", None),
    ("Bob said: Charlie is the Lead Developer.", None),
    ("Hypothetical scenario: Frank is the Head of HR.", None),
    ("Alice is not the CEO.", None),
    ("No evidence: Maya is the Director.", None),
    ("The Nile is the longest river.", None),
    ("Who is the CEO?", None),
]


@pytest.mark.parametrize("sentence,expected", _GROUP_B_PARAMS)
def test_group_b_definite_roles_and_colon_guards(sentence: str, expected):
    """Verify definite roles extract cleanly while rumors/simulations/superlatives abstain."""
    fe = FactExtractor()
    facts = fe.extract_facts(sentence, document_id=1)
    triples = {(f.subject.lower(), f.predicate.lower(), f.object.lower()) for f in facts}
    if expected is None:
        assert triples == set(), f"Unexpected extraction for {sentence!r}: {triples}"
    else:
        assert expected in triples, f"Missing {expected} for {sentence!r}: {triples}"


# ==============================================================================
# Group C: 24 Organizational Reporting Q&A Variations
# ==============================================================================

_GROUP_C_PARAMS = [
    ("Bob reports to Alice.", "Who does Bob report to?", "answered", "Alice"),
    ("Bob reported to Alice.", "Who did Bob report to?", "answered", "Alice"),
    ("Charlie reports to Bob.", "Who reports to Bob?", "answered", "Charlie"),
    ("Charlie reported to Bob.", "Who reported to Bob?", "answered", "Charlie"),
    ("Diana reports to Charlie. Eve reports to Charlie.", "Who reports to Charlie?", "answered", "Diana"),
    ("Diana reports to Charlie. Eve reports to Charlie.", "Who reports to Charlie?", "answered", "Eve"),
    ("Diana reports to Charlie.", "Does Diana report to Charlie?", "answered", "Yes"),
    ("Diana reports to Charlie.", "Does Eve report to Charlie?", "unknown", "could not find"),
    ("Bob reports to Alice. Charlie reports to Bob.", "Does Charlie report to Alice?", "unknown", "could not find"),
    ("Dr. Elena Vance reports to Prof. Alan Grant.", "Who does Dr. Elena Vance report to?", "answered", "Prof. Alan Grant"),
    ("Mia Lin also reports to Sam Patel.", "Who does Mia Lin report to?", "answered", "Sam Patel"),
    ("Samir reports to Kavya as well.", "Who reports to Kavya?", "answered", "Samir"),
    ("Bob reports to Alice and is the CTO.", "Who does Bob report to?", "answered", "Alice"),
    ("Bob reports to Alice and is the CTO.", "Who is the CTO?", "answered", "Bob"),
    ("Frank reports to Bob as well and is the Head of HR.", "What is Frank?", "answered", "Head of HR"),
    ("Frank reports to Bob as well and is the Head of HR.", "Who is the Head of HR?", "answered", "Frank"),
    ("Eve also reports to Charlie but is a Junior Engineer.", "What is Eve?", "answered", "Junior Engineer"),
    ("Eve also reports to Charlie but is a Junior Engineer.", "Who does Eve report to?", "answered", "Charlie"),
    ("Alice works at TechCorp. She is the CEO.", "Who is the CEO?", "answered", "Alice"),
    ("Bob works at TechCorp. He reports to Alice.", "Who reports to Alice?", "answered", "Bob"),
    ("Rhea is the CFO. She lives in Geneva.", "Where does Rhea live?", "answered", "Geneva"),
    ("Arun is the Director of Operations. He works at FinGrid.", "Where does Arun work?", "answered", "FinGrid"),
    ("Bob does not report to Eve.", "Who does Bob report to?", "unknown", "could not find"),
    ("Perhaps Carol reports to Alice.", "Who does Carol report to?", "unknown", "could not find"),
]


@pytest.mark.parametrize("doc_text,question,exp_status,exp_sub", _GROUP_C_PARAMS)
def test_group_c_reporting_and_role_qa(tmp_path: Path, doc_text: str, question: str, exp_status: str, exp_sub: str):
    """Verify reporting and role Q&A status, substring, and OWA abstention."""
    svc = DocuMindService(db_path=str(tmp_path / "db.sqlite"), upload_folder=str(tmp_path / "up"))
    svc.process_uploaded_file(FileStorage(stream=io.BytesIO(doc_text.encode("utf-8")), filename="q.txt"))
    ans = svc.answer_question(question)
    assert ans["answer_status"] == exp_status
    assert exp_sub.lower() in ans["answer_text"].lower()


# ==============================================================================
# Group D: 22 Subject-Leakage Prevention & Complex Clause Guards
# ==============================================================================

_GROUP_D_PARAMS = [
    ("Diana manages Team Alpha and is a Senior Engineer.", lambda s: "and" not in s and "manages" not in s),
    ("Eve collaborates with Team Beta but is a Junior Engineer.", lambda s: "but" not in s and "collaborates" not in s),
    ("John reviewed reports and is a Lead Auditor.", lambda s: "and" not in s),
    ("Maya supervises QA and is the Director of Quality.", lambda s: "and" not in s),
    ("Neil designs chips and works at SiliconCore.", lambda s: "designs" not in s and "and" not in s),
    ("Rohan leads AI and", lambda s: False),
    ("Sara leads backend but", lambda s: False),
    ("Tom oversees cloud or", lambda s: False),
    ("Because server crashed, router connects port A and port B.", lambda s: False),
    ("If Alice reports to Bob, Bob is the CTO.", lambda s: False),
    ("Whether Eve reports to Charlie is uncertain.", lambda s: False),
    ("Diana is a Senior Engineer.", lambda s: s.lower() == "diana"),
    ("Morrow Press produces ink and paper.", lambda s: s.lower() == "morrow press"),
    ("Alan Turing was a mathematician and computer scientist.", lambda s: s.lower() == "alan turing"),
    ("Aurelia is a capital city and major administrative hub.", lambda s: s.lower() == "aurelia"),
    ("Northland borders Westland and produces copper.", lambda s: s.lower() == "northland"),
    ("France borders Spain and Germany.", lambda s: s.lower() == "france"),
    ("I am an AI and ML engineering student.", lambda s: "speaker" in s.lower() or "i" == s.lower()),
    ("Dr. A. P. J. Abdul Kalam lived in New Delhi.", lambda s: s.lower() == "dr. a. p. j. abdul kalam"),
    ("St. Jude Hospital was founded in 1962.", lambda s: s.lower() == "st. jude hospital"),
    ("Could Diana be the CTO?", lambda s: False),
    ("Why did Bob report to Alice?", lambda s: False),
]


@pytest.mark.parametrize("sentence,subject_pred", _GROUP_D_PARAMS)
def test_group_d_no_subject_leakage_or_dangling_conjunctions(sentence: str, subject_pred):
    """Ensure unsupported preceding clauses or dangling conjunctions never pollute subjects."""
    facts = FactExtractor().extract_facts(sentence, document_id=1)
    for f in facts:
        assert not f.subject.lower().endswith((" and", " but", " or", " yet"))
        assert len(f.object.split()) <= 10
        assert subject_pred(f.subject), f"Bad subject {f.subject!r} extracted from {sentence!r}"


# ==============================================================================
# Group E: 20 Technical, Comparative, Copular, Negation & Determinism Checks
# ==============================================================================

_GROUP_E_PARAMS = [
    ("An edge is finite length.", "What is an edge?", "answered", "finite length"),
    ("A point is zero dimension quantity.", "What is a point?", "answered", "zero dimension"),
    ("The weather in Seattle is very rainy today.", "What is the weather in Seattle?", "unknown", "could not find"),
    ("Deep networks are more expensive to train.", "What is more expensive to train?", "answered", "Deep networks"),
    ("Sparse vectors are faster to query.", "What is faster to query?", "answered", "Sparse vectors"),
    ("Residual links connect input layers and output layers.", "What do residual links connect?", "answered", "input layers"),
    ("Across the river, Granite Mill produces wool.", "What does Granite Mill produce?", "answered", "wool"),
    ("Near the quay, Cedar Depot is located in Hull.", "Where is Cedar Depot located?", "answered", "Hull"),
    ("Under the ratified treaty, Valen is the capital of Morland.", "What is the capital of Morland?", "answered", "Valen"),
    ("At the moment, no evidence confirms Bern is the capital of X.", "What is the capital of X?", "unknown", "could not find"),
    ("Kishore has no watch.", "What does Kishore have?", "unknown", "could not find"),
    ("Salt is not produced by Pine Bay.", "What does Pine Bay produce?", "unknown", "could not find"),
    ("Suppose Mars is the capital of Venus.", "What is the capital of Venus?", "unknown", "could not find"),
    ("Talon is the capital of Vortex. Boreas is the capital of Vortex.", "What is the capital of Vortex?", "answered", "Conflicting information"),
    ("CapCity is the capital of StateY. StateY is a state in CountryZ. CountryZ is located in ContinentW.", "Is CapCity located in ContinentW?", "answered", "Yes"),
    ("Alpha borders Beta.", "Does Beta border Alpha?", "answered", "Yes"),
    ("Rotor is part of Hub. Hub is part of Generator.", "Is Rotor part of Generator?", "answered", "Yes"),
    ("Ada has badge. badge has chip.", "Does Ada have chip?", "answered", "Yes"),
    ("Alex studies at MSRUAS. Alex is a computer science student.", "Where does Alex study?", "answered", "MSRUAS"),
    ("Python was developed by Guido van Rossum in 1991.", "Who developed Python?", "answered", "Guido van Rossum"),
]


@pytest.mark.parametrize("doc_text,question,exp_status,exp_sub", _GROUP_E_PARAMS)
def test_group_e_technical_comparative_inference_and_determinism(tmp_path: Path, doc_text: str, question: str, exp_status: str, exp_sub: str):
    """Verify repeated technical/comparative/reasoning/abstention execution is deterministic."""
    svc = DocuMindService(db_path=str(tmp_path / "db.sqlite"), upload_folder=str(tmp_path / "up"))
    svc.process_uploaded_file(FileStorage(stream=io.BytesIO(doc_text.encode("utf-8")), filename="e.txt"))
    a1 = svc.answer_question(question)
    a2 = svc.answer_question(question)
    assert a1["answer_status"] == a2["answer_status"] == exp_status
    assert a1["answer_text"] == a2["answer_text"]
    assert exp_sub.lower() in a1["answer_text"].lower()
