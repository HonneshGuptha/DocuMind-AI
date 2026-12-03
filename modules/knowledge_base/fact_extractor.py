"""
Deterministic Fact Extractor Module
Extracts Subject-Predicate-Object (SPO) triples from raw text using an extensible,
rule-based linguistic normalization, clause segmentation, and relationship registry.

ACADEMIC RESTRICTION COMPLIANCE:
Strictly rule-based and deterministic.
No NLP libraries (spaCy/NLTK), no pretrained language models, no transformers,
no embeddings, no semantic similarity, and no generative hallucination.
Unsupported, negated, or speculative sentences are strictly skipped without
generating fabricated facts.
"""

import re
from typing import List, Tuple, Optional, Dict, Any, Set
from .models import Fact
from .relationship_registry import GLOBAL_RELATIONSHIP_REGISTRY, RelationshipRegistry
from .entity_registry import GLOBAL_ENTITY_REGISTRY, EntityRegistry
from .context_resolver import (
    GLOBAL_CONTEXT_RESOLVER,
    ContextResolver,
    DocumentContext,
    infer_entity_category,
)


# Common English honorifics, titles, and scholarly abbreviations to protect during sentence splitting
ABBREVIATIONS = [
    (r'\bU\.S\.A\.', '___USA_DOT___', 'U.S.A.'),
    (r'\bU\.S\.', '___US_DOT___', 'U.S.'),
    (r'\bU\.K\.', '___UK_DOT___', 'U.K.'),
    (r'\bPh\.D\.', '___PHD_DOT___', 'Ph.D.'),
    (r'\bB\.Tech\.', '___BTECH_DOT___', 'B.Tech.'),
    (r'\bM\.Tech\.', '___MTECH_DOT___', 'M.Tech.'),
    (r'\bB\.Sc\.', '___BSC_DOT___', 'B.Sc.'),
    (r'\bM\.Sc\.', '___MSC_DOT___', 'M.Sc.'),
    (r'\bB\.A\.', '___BA_DOT___', 'B.A.'),
    (r'\bM\.A\.', '___MA_DOT___', 'M.A.'),
    (r'\bet\s+al\.', '___ETAL_DOT___', 'et al.'),
    (r'\bProf\.', '___PROF_DOT___', 'Prof.'),
    (r'\bMrs\.', '___MRS_DOT___', 'Mrs.'),
    (r'\bMr\.', '___MR_DOT___', 'Mr.'),
    (r'\bMs\.', '___MS_DOT___', 'Ms.'),
    (r'\bDr\.', '___DR_DOT___', 'Dr.'),
    (r'\bJr\.', '___JR_DOT___', 'Jr.'),
    (r'\bSr\.', '___SR_DOT___', 'Sr.'),
    (r'\bSt\.', '___ST_DOT___', 'St.'),
    (r'\bMt\.', '___MT_DOT___', 'Mt.'),
    (r'\bFig\.', '___FIG_DOT___', 'Fig.'),
    (r'\bEq\.', '___EQ_DOT___', 'Eq.'),
    (r'\bVol\.', '___VOL_DOT___', 'Vol.'),
    (r'\bNo\.', '___NO_DOT___', 'No.'),
    (r'\bInc\.', '___INC_DOT___', 'Inc.'),
    (r'\bLtd\.', '___LTD_DOT___', 'Ltd.'),
    (r'\bCorp\.', '___CORP_DOT___', 'Corp.'),
    (r'\bCo\.', '___CO_DOT___', 'Co.'),
    (r'\be\.g\.', '___EG_DOT___', 'e.g.'),
    (r'\bi\.e\.', '___IE_DOT___', 'i.e.'),
    (r'\betc\.', '___ETC_DOT___', 'etc.'),
    (r'\bvs\.', '___VS_DOT___', 'vs.'),
    (r'\bca\.', '___CA_DOT___', 'ca.'),
    (r'\bpp\.', '___PP_DOT___', 'pp.'),
    (r'\ba\.m\.', '___AM_DOT___', 'a.m.'),
    (r'\bp\.m\.', '___PM_DOT___', 'p.m.'),
    (r'\bJan\.', '___JAN_DOT___', 'Jan.'),
    (r'\bFeb\.', '___FEB_DOT___', 'Feb.'),
    (r'\bMar\.', '___MAR_DOT___', 'Mar.'),
    (r'\bApr\.', '___APR_DOT___', 'Apr.'),
    (r'\bAug\.', '___AUG_DOT___', 'Aug.'),
    (r'\bSept\.', '___SEPT_DOT___', 'Sept.'),
    (r'\bOct\.', '___OCT_DOT___', 'Oct.'),
    (r'\bNov\.', '___NOV_DOT___', 'Nov.'),
    (r'\bDec\.', '___DEC_DOT___', 'Dec.'),
]

# Connecting words that indicate intra-sentence line continuation in wrapped documents (e.g., PyMuPDF output)
CONNECTING_WORDS: Set[str] = {
    'in', 'at', 'on', 'of', 'to', 'for', 'with', 'by', 'from',
    'is', 'are', 'was', 'were', 'am', 'the', 'a', 'an', 'and', 'or', 'i',
    'that', 'which', 'who', 'while', 'whereas', 'but', 'as'
}

# Predicate verbs that require an object on the following line if wrapped mid-sentence
TRANSITIVE_LINE_END_VERBS: Set[str] = {
    'borders', 'neighbors', 'produces', 'manufactures', 'has', 'have', 'owns',
    'possesses', 'holds', 'wrote', 'authored', 'invented', 'discovered',
    'developed', 'created', 'attends', 'attended', 'founded', 'established',
    'located', 'situated', 'resides', 'lives', 'works', 'studies', 'belongs'
}

# Known initial words of multi-word named entities frequently split across lines
MULTIWORD_FIRST_TOKENS: Set[str] = {
    'tamil', 'new', 'national', 'tech', 'research', 'city', 'abc',
    'united', 'south', 'north', 'east', 'west', 'san', 'los', 'las',
    'dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'sir'
}

# Next-line entity suffix tokens indicating a wrapped proper name
NEXT_LINE_ENTITY_CONTINUATIONS: Tuple[str, ...] = (
    'University', 'Institute', 'College', 'School', 'City', 'State',
    'Country', 'Lab', 'Labs', 'System', 'Systems', 'Republic', 'Kingdom',
    'States', 'Emirate', 'Canton', 'Region', 'Observatory', 'Agency',
    'Nadu', 'Solutions', 'Rossum', 'Ritchie', 'Gosling', 'Curie', 'Turing'
)

# Forbidden subjects (interrogatives, expletives, unresolved demonstratives, auxiliaries)
FORBIDDEN_SUBJECTS: Set[str] = {
    'what', 'who', 'where', 'when', 'why', 'how', 'which', 'whose', 'whom',
    'there', 'here', 'this', 'that', 'these', 'those', 'is', 'are', 'was',
    'were', 'am', 'do', 'does', 'did', 'can', 'could', 'should', 'would', 'will',
    'someone', 'something', 'somebody', 'everyone', 'everything', 'anyone', 'anything',
    'nobody', 'nothing', 'none', 'it', 'they', 'them', 'their', 'he', 'him', 'his',
    'she', 'her', 'hers', 'we', 'us', 'our', 'you', 'your'
}

# Speculative, hypothetical, or conditional clause starters (must not produce asserted facts)
SPECULATIVE_PREFIX_RE = re.compile(
    r'^(?:if|whether|unless|suppose|assuming|assume|perhaps|maybe|possibly|probably|'
    r'reportedly|allegedly|supposedly|presumably|apparently|unlikely|'
    r'some\s+(?:people|reviewers|visitors|critics|scientists|historians)?\s*'
    r'(?:say|claim|believe|think|argue|wonder|ask|suggest)|'
    r'it\s+is\s+(?:uncertain|rumored|doubtful|false|untrue|not\s+true)\s+(?:that|whether)|'
    r'no\s+evidence(?:\s+shows)?)\b',
    re.IGNORECASE
)

# Explicit predicate negation markers
NEGATION_RE = re.compile(
    r'\b(?:is|are|was|were|am|does|do|did|can|could|will|would|should|has|have|had)\s+(?:not|never|no\s+longer)\b'
    r'|\b(?:cannot|can\'t|won\'t|doesn\'t|don\'t|didn\'t|isn\'t|aren\'t|wasn\'t|weren\'t|hasn\'t|haven\'t|hadn\'t)\b'
    r'|\b(?:has|have|had|owns?|possesses?|holds?)\s+(?:no|neither|nothing|none)\b',
    re.IGNORECASE
)

# Discourse connectives safely removable at the start of an extracted clause
DISCOURSE_PREFIX_RE = re.compile(
    r'^(?:however|furthermore|additionally|moreover|meanwhile|consequently|therefore|'
    r'nonetheless|nevertheless|instead|specifically|notably|similarly|likewise|'
    r'in\s+summary|in\s+addition|in\s+fact|in\s+general|on\s+the\s+other\s+hand|'
    r'for\s+example|for\s+instance|in\s+the\s+system\s+architecture|inside\s+the\s+hardware)\s*,?\s+',
    re.IGNORECASE
)

# Unicode-aware entity character classes (Latin + accented letters, digits, basic name punctuation)
_E_HEAD = r'[A-Za-z0-9\u00C0-\u024F]'
_E_BODY = r'[A-Za-z0-9\u00C0-\u024F\s\.\-\'’&]'


def normalize_document_linebreaks(text: str) -> str:
    """
    Normalizes intra-sentence visual line breaks produced by document extractors (such as PyMuPDF)
    while preserving genuine sentence boundaries, paragraph breaks, bullets, tables, and numbered section headers.
    """
    if not text:
        return ""

    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = normalized.split('\n')
    merged_lines: List[str] = []

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            merged_lines.append("")
            i += 1
            continue

        while i + 1 < len(lines):
            next_line = lines[i + 1].strip()
            if not next_line:
                break

            # Preserve explicit numbered section headers (1-3 digits), bullets, and pipe tables
            if re.match(r'^\d{1,3}[.)]\s+[A-Z\u00C0-\u024F]', next_line):
                break
            if re.match(r'^[-*•▪◦‣]\s+', next_line):
                break
            if '|' in next_line or '|' in line:
                break

            line_tokens = line.split()
            last_token_raw = line_tokens[-1] if line_tokens else ''
            last_token = last_token_raw.lower().rstrip('.,;:!?')
            first_next_char = next_line[0] if next_line else ''
            first_next_word = next_line.split()[0].rstrip('.,;:!?') if next_line.split() else ''

            # Case A: Current line ends with hyphen (word split across lines)
            if line.endswith('-') and not line.endswith('--'):
                if first_next_char.islower():
                    line = line[:-1] + next_line
                else:
                    line = line + next_line
                i += 1
                continue

            is_continuation = False

            # Abbreviations / initials at end of line end with '.', so check them before terminal punctuation check
            is_abbrev_or_initial_end = (
                last_token_raw.lower() in {'dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'st.', 'mt.', 'fig.', 'eq.', 'vol.', 'no.', 'u.s.', 'u.k.', 'u.s.a.'}
                or bool(re.match(r'^[A-Z]\.$', last_token_raw))
            )
            prev_token_raw = line_tokens[-2].lower() if len(line_tokens) >= 2 else ''
            has_honorific_before_last = prev_token_raw in {'dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'sir'} or bool(re.match(r'^[A-Z]\.$', line_tokens[-2] if len(line_tokens) >= 2 else ''))
            is_acronym_end = bool(re.match(r'^[A-Z]{2,5}$', last_token_raw))

            is_numbered_heading = bool(re.match(r'^\d{1,3}[.)]\s+', line.strip()))
            trailing_fragment = re.split(r'(?<!^\d)(?<!\b\d\d)[.!?]\s+', line)[-1].strip()
            has_finite_verb = bool(re.search(
                r'\b(?:is|are|was|were|am|has|have|had|live|lives|lived|reside|resides|resided|'
                r'work|works|worked|study|studies|studied|attend|attends|attended|belongs?|'
                r'borders?|neighbors?|produces?|manufactures?|wrote|authored|invented|'
                r'discovered|developed|created|founded|established|built|started)\b',
                trailing_fragment,
                re.IGNORECASE
            ))

            if is_abbrev_or_initial_end:
                is_continuation = True
            # Case B: Current line does NOT end with sentence terminal punctuation (. ! ? :)
            elif not line.endswith(('.', '!', '?', ':')):
                if line.endswith((',', ';')):
                    is_continuation = True
                elif first_next_char.islower():
                    is_continuation = True
                elif last_token in CONNECTING_WORDS:
                    is_continuation = True
                elif last_token in TRANSITIVE_LINE_END_VERBS:
                    is_continuation = True
                elif last_token in MULTIWORD_FIRST_TOKENS or last_token_raw.lower() in MULTIWORD_FIRST_TOKENS:
                    is_continuation = True
                elif has_honorific_before_last or is_acronym_end:
                    is_continuation = True
                elif first_next_word in NEXT_LINE_ENTITY_CONTINUATIONS:
                    is_continuation = True
                elif not has_finite_verb and not is_numbered_heading and len(trailing_fragment.split()) <= 6:
                    is_continuation = True
                elif next_line.split() and (next_line.split()[0].endswith((',', ';')) or re.match(r'^[A-Z][a-z]+,\s+(?:and|which|who|while)\b', next_line)):
                    is_continuation = True

            if is_continuation:
                line = line + " " + next_line
                i += 1
            else:
                break

        merged_lines.append(line)
        i += 1

    return '\n'.join(merged_lines)


def split_sentences(text: str) -> List[Tuple[int, str]]:
    """
    Deterministically split raw text into sentences while tracking sentence indices.
    Normalizes intra-sentence visual line breaks, protects abbreviations, chained initials,
    decimal numbers, and numbered section headings, and splits on genuine sentence terminals.

    Returns:
        List of tuples: (sentence_index, clean_sentence)
    """
    if not text or not text.strip():
        return []

    # 1. Normalize linebreaks from visual wrapping
    processed = normalize_document_linebreaks(text)

    # 2. Protect known abbreviations (longest/most specific first)
    for pattern, placeholder, _ in ABBREVIATIONS:
        processed = re.sub(pattern, placeholder, processed, flags=re.IGNORECASE)

    # 3. Protect chained initials such as "A. P. J. Abdul" or "Dr. R. T. Novak"
    processed = re.sub(r'\b([A-Z])\.(?=\s+[A-Z]\.)', r'\1___INIT_DOT___', processed)
    processed = re.sub(
        r'(___INIT_DOT___\s+)([A-Z])\.(?=\s+[A-Z][a-z\u00C0-\u024F])',
        r'\1\2___INIT_DOT___',
        processed
    )
    processed = re.sub(
        r'(___(?:DR|PROF|MR|MRS|MS)_DOT___\s+)([A-Z])\.(?=\s+[A-Z][a-z\u00C0-\u024F])',
        r'\1\2___INIT_DOT___',
        processed
    )

    # 4. Protect decimal/version numbers (e.g., 3.14, 2.1, 1.05)
    processed = re.sub(r'(\d)\.(\d)', r'\1___DEC_DOT___\2', processed)

    # 5. Protect numbered headers at start of lines e.g. "1. Personal and Academic Profile"
    processed = re.sub(r'(?m)^(\d{1,3})\.\s+', r'\1___DOT_NUM___ ', processed)

    # 6. Split on sentence terminal punctuation (. ? !) optionally followed by quotes/parens, then whitespace or linebreaks
    raw_sentences = re.split(r'(?:(?<=[.!?])|(?<=[.!?]["\'”’\)]))\s+|(?:\r?\n)+', processed)

    sentences = []
    sentence_idx = 0

    for s in raw_sentences:
        clean = s.strip()
        if not clean:
            continue
        for _, placeholder, original in ABBREVIATIONS:
            clean = clean.replace(placeholder, original)
        clean = clean.replace('___INIT_DOT___', '.')
        clean = clean.replace('___DEC_DOT___', '.')
        clean = clean.replace('___DOT_NUM___', '.')

        sentences.append((sentence_idx, clean))
        sentence_idx += 1

    return sentences


class FactPattern:
    """Represents a deterministic extraction rule with documentation, regex, and structural guards."""

    def __init__(self,
                 name: str,
                 regex: str,
                 default_predicate: Optional[str] = None,
                 description: str = "",
                 is_speaker_declaration: bool = False):
        self.name = name
        self.regex = re.compile(regex, re.IGNORECASE)
        self.default_predicate = default_predicate
        self.description = description
        self.is_speaker_declaration = is_speaker_declaration

    def match(self, sentence: str) -> Optional[Tuple[str, str, str]]:
        """
        Attempt to match a clause/sentence against this pattern.
        Returns (subject, predicate, object) or None if unsupported or invalid.
        """
        s_clean = sentence.strip()
        if not s_clean or s_clean.endswith('?'):
            return None

        m = self.regex.match(s_clean)
        if not m:
            return None

        groups = m.groupdict()
        raw_subject = (groups.get('subject') or '').strip().strip('"\'“”')
        obj = (groups.get('object') or '').strip().rstrip('.!,;:').strip('"\'“”')

        # Strip optional trailing geographic/temporal qualifiers from passive creator objects
        if self.name == "CREATED_BY" and obj:
            obj = re.sub(
                r'\s+in\s+(?:the\s+)?(?:U\.S\.(?:A\.)?|U\.K\.|Europe|Asia|Africa|North\s+America|South\s+America|Australia|\d{4})(?:\s+and\s+.*)?$',
                '',
                obj,
                flags=re.IGNORECASE
            ).strip().rstrip('.!,;:')

        # Clean leading articles from subject if present (except pronouns like 'I')
        if raw_subject and raw_subject.lower() != 'i':
            cleaned_subject = re.sub(r'^(?:The|A|An)\s+', '', raw_subject, flags=re.IGNORECASE).strip()
            if not cleaned_subject:
                cleaned_subject = raw_subject
        else:
            cleaned_subject = raw_subject

        cleaned_subject = cleaned_subject.rstrip('.!,;:"\'')

        # Determine predicate
        if self.default_predicate:
            predicate = self.default_predicate
        elif 'type' in groups:
            predicate = f"is a {groups['type'].strip().lower()} in"
        elif 'action' in groups:
            predicate = f"{groups['action'].strip().lower()} in"
        elif 'by_action' in groups:
            act = groups['by_action'].strip().lower()
            if act == 'wrote':
                predicate = "written by"
            else:
                predicate = f"{act} by"
        elif 'cverb' in groups:
            predicate = groups['cverb'].strip().lower()
        elif 'cop' in groups:
            predicate = groups['cop'].strip().lower()
        else:
            predicate = "related to"

        # Handle special speaker intro pattern without explicit subject group
        if self.is_speaker_declaration and not cleaned_subject and obj:
            cleaned_subject = obj

        if not cleaned_subject or not obj:
            return None

        # Guard against statistical percentages posing as entities
        if re.search(r'\b(?:percent|percentage)\b|%', cleaned_subject, re.IGNORECASE):
            return None

        # Guard against interrogatives, expletives, or sentence-initial auxiliary words as subjects
        subj_lower = cleaned_subject.lower()
        subj_first = subj_lower.split()[0] if subj_lower.split() else ''
        if not self.is_speaker_declaration:
            if subj_lower in FORBIDDEN_SUBJECTS and subj_lower not in ('i', 'he', 'she', 'it'):
                return None
            if subj_first in {'what', 'who', 'where', 'when', 'why', 'how', 'which', 'whose', 'whom',
                              'is', 'are', 'was', 'were', 'do', 'does', 'did', 'can', 'could', 'should', 'would', 'will',
                              'if', 'whether', 'unless', 'suppose', 'perhaps', 'maybe', 'allegedly', 'reportedly'}:
                return None

        # Guard against complex clauses or dangling conjunctions posing as noun phrases in subject
        if re.search(r'\b(?:and|but|or|yet)\s*$', cleaned_subject, re.IGNORECASE):
            return None

        subj_clause_markers = [
            r'\b(?:is|are|was|were|am)\b',
            r'\b(?:that|which|who|whose|whom)\b',
            r'\b(?:and|but)\s+(?:the|our|their|a|an)\b',
            r'\b(?:reports?|reported|produces?|manufactures?|borders?|neighbors?|lives?|works?|studies?|attends?|belongs?|connects?)\b',
        ]
        if any(re.search(marker, cleaned_subject, re.IGNORECASE) for marker in subj_clause_markers):
            return None

        # Guard against clause leakage / runaway paragraph objects
        obj_lower = obj.lower()
        obj_clause_markers = [
            r'\b(?:that|which|who|whose|whom|because|although|though|whereas|while|unless|since)\b',
            r'\b(?:is|are|was|were|am)\b',
        ]
        if any(re.search(marker, obj_lower) for marker in obj_clause_markers):
            return None

        # Guard against excessive object word count (prevents paragraph-sized objects)
        if len(obj.split()) > 10:
            return None

        # Guard against auxiliary verb constructions in possession (e.g., "has been", "has become")
        if predicate == 'has' and obj_lower.startswith(('been ', 'become ', 'done ', 'had ')):
            return None

        # Guard against negative/empty object phrases (e.g., "has no watch")
        if re.match(r'^(?:no|not|neither|nothing|none)\b', obj_lower):
            return None

        if self.name == "CONNECTS" and re.search(
            r"\b(?:because|whether|that|which|who|if|can|could|may|might|must|should|would|will)\b",
            cleaned_subject, re.IGNORECASE
        ):
            return None

        # Guard against subjective/temporal/opinion adjectives posing as bare copular definitions
        if self.name == "COPULAR_DEFINITION":
            if obj_lower.split()[-1] not in {
                'number', 'length', 'mass', 'distance', 'quantity', 'measure', 'unit',
                'area', 'volume', 'density', 'energy', 'force', 'rate', 'ratio'
            }:
                return None
            if re.search(r'\b(?:in|at|on|under|over)\b', cleaned_subject, re.IGNORECASE):
                return None
            if re.search(r'\b(?:very|quite|too|so|really|extremely|pleasant|good|bad|nice|great|today|yesterday|tomorrow|now)\b', obj_lower):
                return None

        # Guard against idiomatic state/condition in located in (e.g. "in turmoil", "in decline", "in doubt")
        if predicate == 'located in' and obj_lower.startswith(('turmoil', 'decline', 'doubt', 'progress', 'trouble', 'ruins')):
            return None

        # Guard against incomplete trailing preposition fragments (e.g., from unmerged visual line breaks)
        trailing_preps = {'in', 'at', 'on', 'of', 'to', 'for', 'with', 'by', 'from'}
        obj_tokens = obj_lower.split()
        if obj_tokens and obj_tokens[-1] in trailing_preps:
            return None

        return (cleaned_subject, predicate, obj)


# ==============================================================================
# Canonical Deterministic Factual Patterns Registry
# ==============================================================================
FACTUAL_PATTERNS = [
    # 1. Capital of: "X is the capital of Y."
    FactPattern(
        name="CAPITAL_OF",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+is\s+(?:the\s+)?capital(?:\s+city)?\s+of\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="capital of",
        description="Captures capital city relationships (e.g. Bangalore is the capital of Karnataka)"
    ),

    # 2. Located in / Situated in / Is in: "X is located in Y." or "X is in Y."
    FactPattern(
        name="LOCATED_IN",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:is|was)\s+(?:located\s+in|situated\s+in|in)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="located in",
        description="Captures geographic containment or presence (e.g. Tokyo is located in Japan)"
    ),

    # 3. State / City / Country in: "X is a state in Y."
    FactPattern(
        name="REGION_IN",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:is|was)\s+a\s+(?P<type>state|city|country|province|district|territory|continent)\s+in\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate=None,  # Dynamic: "is a {type} in"
        description="Captures administrative subdivisions (e.g. Karnataka is a state in India)"
    ),

    # 4. Established / Founded in: "X was established in YEAR [with ...]."
    FactPattern(
        name="ESTABLISHED_IN",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+was\s+(?P<action>established|founded|created|built|started)\s+in\s+(?P<object>\d{{1,4}}(?:\s*(?:BC|BCE|AD|CE))?)(?:\s+(?:with|at|by|under|for|as)\s+.*)?\.?$',
        default_predicate=None,  # Dynamic: "{action} in"
        description="Captures founding year with optional trailing qualifier (e.g. established in 2011 with 99.4% stability)"
    ),

    FactPattern(
        name="ESTABLISHED_IN_GENERAL",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+was\s+(?P<action>established|founded|created|built|started)\s+in\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate=None,
        description="Captures non-numeric founding/inception phrases"
    ),

    # 5. Invented / Discovered / Developed by: "X was invented by Y [in PLACE/YEAR]."
    FactPattern(
        name="CREATED_BY",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+was\s+(?P<by_action>invented|discovered|developed|authored|written|created)\s+by\s+(?P<object>{_E_HEAD}{_E_BODY}*?)(?:\s+in\s+(?:the\s+)?(?:U\.S\.(?:A\.)?|U\.K\.|Europe|Asia|Africa|North\s+America|South\s+America|Australia|\d{{4}}).*?)?\.?$',
        default_predicate=None,  # Dynamic: "{by_action} by"
        description="Captures creator or discoverer relationships (e.g. Python was developed by Guido van Rossum)"
    ),

    # 5b. Author / Creator (Active Voice with Quotes): "Sir John Glubb wrote a book called 'The Fate of Empires'"
    FactPattern(
        name="AUTHORED_ACTIVE_QUOTED",
        regex=r'^(?:The\s+(?:late\s+)?)?(?:(?:British|American|French|German|Indian|Russian|diplomat|scientist|physicist|author|writer|professor|dr)\s+)*(?P<object>(?:(?:Sir|Dr|Prof|Mr|Mrs|Ms)\.?\s+)?[A-Z\u00C0-\u024F][A-Za-z\u00C0-\u024F\.\-\s]+?)\s+(?P<by_action>wrote|authored|invented|discovered|developed|created)\s+(?:a\s+(?:book|paper|novel|work)\s+(?:called|titled|named)\s+)?["\'“](?P<subject>[^"\'”]+)["\'”]\.?$',
        default_predicate=None,
        description="Captures active voice quoted author/creator relationships"
    ),

    # 5c. Author / Creator (Active Voice Unquoted Proper Noun Object): "Dr. Alan Mercer developed AlgolScript."
    FactPattern(
        name="AUTHORED_ACTIVE",
        regex=rf'^(?:The\s+)?(?P<object>(?:(?:Dr|Prof|Mr|Mrs|Ms|Sir)\.?\s+)?(?-i:[A-Z\u00C0-\u024F])[A-Za-z0-9\u00C0-\u024F\.\-\'’\s]{{1,50}}?)\s+(?P<by_action>wrote|authored|invented|discovered|developed|created)\s+(?:the\s+)?(?P<subject>(?-i:[A-Z0-9\u00C0-\u024F]){_E_BODY}{{0,60}}?)\.?$',
        default_predicate=None,
        description="Captures active voice author/creator relationships (e.g. Guido van Rossum developed Python)"
    ),

    # 6. Part of / Component of: "X is part of Y."
    FactPattern(
        name="PART_OF",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:is|was)\s+(?:a\s+)?(?:part|component|member|element)\s+of\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="part of",
        description="Captures meronymic part-whole relations (e.g. Engine is part of Car)"
    ),

    # 7. Borders / Neighbors: "X borders Y."
    FactPattern(
        name="BORDERS",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:borders|neighbors)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="borders",
        description="Captures geographic adjacency (e.g. Canada borders United States)"
    ),

    # 8. Produces / Manufactures: "X produces Y."
    FactPattern(
        name="PRODUCES",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:produces|manufactures)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="produces",
        description="Captures production relationships (e.g. Brazil produces coffee)"
    ),

    # 8b. Passive Produces: "Y is produced by X."
    FactPattern(
        name="PRODUCED_BY",
        regex=rf'^(?:The\s+)?(?P<object>{_E_HEAD}{_E_BODY}*?)\s+(?:is|was)\s+(?:produced|manufactured)\s+by\s+(?P<subject>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="produces",
        description="Captures passive production relationships (e.g. Coffee is produced by Brazil)"
    ),

    # 9. Speaker Name Declaration: "My name is X."
    FactPattern(
        name="NAME_DECLARATION",
        regex=rf'^(?:My\s+name\s+is|I\s+am\s+called|I\s+go\s+by)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="has name",
        description="Captures speaker name declaration (e.g. My name is Honnesh)",
        is_speaker_declaration=True
    ),

    # 10. Living / Residence: "I live in X." or "X lives in Y."
    FactPattern(
        name="LIVES_IN",
        regex=rf'^(?:The\s+)?(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?:lives?|lived|resides?|resided|am\s+living|is\s+living|am\s+residing|is\s+residing)\s+in\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="lives in",
        description="Captures residence (e.g. I live in Bangalore / Marie Curie lived in Paris)"
    ),

    # 11. Employment / Work: "I work at X." or "X works at Y."
    FactPattern(
        name="WORKS_AT",
        regex=rf'^(?:The\s+)?(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?:works?|worked|is\s+employed|am\s+employed)\s+(?:at|for|in)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="works at",
        description="Captures workplace or employer (e.g. I work at KPMG / Honnesh works at KPMG)"
    ),

    # 12. Studies at / Education: "I study at X." or "X attends Y."
    FactPattern(
        name="STUDIES_AT",
        regex=rf'^(?:The\s+)?(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?:(?:stud(?:y|ies|ied)|attends?|attended)(?:\s+at)?|(?:is|am)\s+enrolled\s+at)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="studies at",
        description="Captures education institution (e.g. I study at RUAS / She attends ETH Zurich)"
    ),

    # 13. College / Institution specification: "My college is X."
    FactPattern(
        name="COLLEGE_IS",
        regex=rf'^(?:My|(?P<subject>{_E_HEAD}{_E_BODY}+?)[\'’]s)\s+(?:college|university|school|institution)\s+is\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="studies at",
        description="Captures college association (e.g. My college is RUAS)"
    ),

    # 14. Student / Occupational Role: "I am an AI and ML engineering student."
    FactPattern(
        name="STUDENT_ROLE",
        regex=rf'^(?:(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:am|is|was|are|\'m))\s+(?:an?|the)\s+(?P<object>{_E_HEAD}{_E_BODY}*?\s+student)\.?$',
        default_predicate="is a",
        description="Captures student classification (e.g. I am an AI and ML engineering student)"
    ),

    # 15. Belongs To: "X belongs to Y."
    FactPattern(
        name="BELONGS_TO",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+belongs?\s+to\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="belongs to",
        description="Captures geopolitical or organizational belonging (e.g. Bangalore belongs to Karnataka)"
    ),

    # 15b. Organizational Reporting: "Bob reports to Alice."
    FactPattern(
        name="REPORTS_TO",
        regex=rf'^(?:The\s+)?(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?:reports?|reported)\s+to\s+(?P<object>{_E_HEAD}{_E_BODY}*?)(?:\s+as\s+well)?\.?$',
        default_predicate="reports to",
        description="Captures organizational reporting hierarchy (e.g. Bob reports to Alice)"
    ),

    # 16. Generic Is a / Was a (Classification/Type): "X is a TYPE."
    FactPattern(
        name="IS_A",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:is|was)\s+(?:a|an)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="is a",
        description="Captures taxonomic / class membership (e.g. Python is a programming language)"
    ),

    # 16b. Definite Organizational / Leadership Role: "Alice is the CEO." / "Frank is the Head of HR."
    FactPattern(
        name="IS_A_DEFINITE_ROLE",
        regex=rf'^(?!The\s+capital\b)(?P<subject>{_E_HEAD}{_E_BODY}{{0,45}}?)\s+(?:is|was)\s+the\s+(?P<object>(?:(?:Chief|Executive|Managing|Senior|Junior|Lead|Principal|Assistant|Associate|Deputy|General|Technical|Acting|Vice)\s+)*(?:CEO|CTO|CFO|COO|CIO|CMO|CISO|CSO|Founder|Co-Founder|President|Director|Manager|Head|Lead|Leader|Supervisor|Coordinator|Architect|Engineer|Developer|Administrator|Officer|Chair(?:man|woman|person)?|Dean|Chancellor|Provost|Principal)(?:\s+(?:of|for)\s+[A-Za-z0-9&\-\s]{{1,30}})?)\.?$',
        default_predicate="is a",
        description="Captures definite organizational/leadership roles without overriding capital_of"
    ),

    # 17. Possession / Ownership: "X has Y."
    FactPattern(
        name="POSSESSION",
        regex=rf'^(?:The\s+)?(?P<subject>I|He|She|{_E_HEAD}{_E_BODY}*?)\s+(?:has|have|owns?|possesses?|holds?)\s+(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate="has",
        description="Captures possession or ownership (e.g. Kishore has rolex watch)"
    ),

    # 18. Structural Connectivity: "Models also connect encoder and decoder through an attention mechanism."
    FactPattern(
        name="CONNECTS",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?P<cverb>connects?|connect|bridges?|bridge)\s+(?:the\s+)?(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate=None,
        description="Captures structural connectivity in technical prose"
    ),

    # 18b. Link Connectivity Fallback (evaluated only when connect/bridge did not match):
    FactPattern(
        name="CONNECTS",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?:also\s+)?(?P<cverb>links?|link)\s+(?:the\s+)?(?P<object>{_E_HEAD}{_E_BODY}*?)\.?$',
        default_predicate=None,
        description="Captures structural link connectivity when unambiguous"
    ),

    # 19. Comparative Copular: "Deeper neural networks are more difficult to train."
    FactPattern(
        name="COPULAR_COMPARATIVE",
        regex=rf'^(?:The\s+)?(?P<subject>{_E_HEAD}{_E_BODY}*?)\s+(?P<cop>is|are|was|were)\s+(?P<object>(?:(?:more|less)\s+[A-Za-z\-]+|[A-Za-z]{{3,}}er)(?:\s+(?:to\s+[A-Za-z]+(?:\s+[A-Za-z0-9\-]+){{0,4}}|than\s+[A-Za-z0-9\-\s]+))?)\.?$',
        default_predicate=None,
        description="Captures comparative copular relationships"
    ),

    # 20. Articleless Copular Definition: "A line is breadthless length."
    FactPattern(
        name="COPULAR_DEFINITION",
        regex=rf'^(?:A|An)\s+(?P<subject>{_E_HEAD}[A-Za-z0-9\u00C0-\u024F\-\'\s]{{0,35}}?)\s+(?P<cop>is)\s+(?P<object>(?!a\b|an\b|the\b|in\b|at\b|on\b|of\b|from\b|by\b|with\b|under\b|over\b|located\b|situated\b|part\b|capital\b|not\b|no\b|never\b|more\b|less\b|very\b|quite\b|too\b|so\b|really\b|extremely\b|rather\b|pretty\b|somewhat\b|uncertain\b|doubtful\b|rumored\b|false\b|untrue\b)[A-Za-z0-9\-\'\u00C0-\u024F]+(?:\s+[A-Za-z0-9\-\'\u00C0-\u024F]+){{1,5}})\.?$',
        default_predicate=None,
        description="Captures articleless copular definitions (e.g. A line is breadthless length)"
    ),
]


# ==============================================================================
# Deterministic Clause Segmentation Helpers
# ==============================================================================

_MULTI_VALUED_PREDICATES = {'borders', 'produces'}

_KNOWN_PREFIX_VERB_PATTERN = (
    r'(?:is|are|was|were|borders|neighbors|produces|manufactures|'
    r'reports?\s+to|reported\s+to|'
    r'live|lives|lived|reside|resides|resided|work|works|worked|study|studies|studied|attend|attends|attended|'
    r'has|have|owns|possesses|holds|belongs|connects?|links?|bridges?)'
)

_TABLE_HEADER_WORDS = {'entity', 'subject', 'relation', 'predicate', 'target', 'object', 'attribute', 'value'}


def _strip_list_prefix(s: str) -> str:
    """Remove leading bullet symbols or numbered list prefixes from a sentence."""
    cleaned = re.sub(r'^[-*•▪◦‣]+\s+', '', s.strip())
    cleaned = re.sub(r'^\d{1,3}[.)]\s+(?=[A-Z\u00C0-\u024F])', '', cleaned)
    return cleaned.strip()


def _strip_parentheticals(s: str) -> str:
    """Strip inline parenthetical annotations like '(see Fig. 1)' or '(1991)' cleanly."""
    cleaned = re.sub(r'\s*\([^)]{1,80}\)', '', s)
    return re.sub(r'[ \t]+', ' ', cleaned).strip()


def _extract_np_from_clause(clause: str) -> Optional[str]:
    """Deterministically extract the trailing noun-phrase object of a preceding clause."""
    c = clause.strip().rstrip('.!,;:')
    for pat in (
        r'\b(?:is\s+the\s+capital\s+of|capital\s+of|is\s+a\s+(?:state|city|country|province|district|territory|continent)\s+in|located\s+in|situated\s+in|part\s+of|is\s+in|live\s+in|lives\s+in|lived\s+in|work\s+at|works\s+at|worked\s+at|study\s+at|studies\s+at|studied\s+at|attends?|attended|borders|produces|developed\s+by|invented\s+by|discovered\s+by|authored\s+by|written\s+by|created\s+by|founded\s+in|established\s+in)\s+(?P<np>.+)$',
        r'\b(?:is|was)\s+(?:a|an)\s+(?P<np>.+)$',
    ):
        m = re.search(pat, c, re.IGNORECASE)
        if m:
            np = m.group('np').strip().strip('"\'“”')
            np = re.sub(r'^(?:The|A|An)\s+', '', np, flags=re.IGNORECASE).strip()
            if np and len(np.split()) <= 8:
                return np
    return None


def _decompose_single_clause(clause: str, stats: Dict[str, int]) -> List[str]:
    """
    Deterministically decompose a single clause into atomic factual sub-clauses.
    Handles appositives, relative clauses (that/which/who), coordinate clauses,
    and predicate coordination without ML or probabilistic guessing.
    """
    c = clause.strip()
    if not c or c.endswith('?'):
        return []

    # Strip leading discourse adverbs/connectives (e.g., "However, ", "Furthermore, ")
    while True:
        new_c = DISCOURSE_PREFIX_RE.sub('', c).strip()
        if new_c == c:
            break
        c = new_c

    if not c or c.endswith('?'):
        return []

    # Reject speculative/hypothetical or negated clauses
    if SPECULATIVE_PREFIX_RE.match(c):
        stats['negated_or_uncertain_skipped'] += 1
        return []
    if NEGATION_RE.search(c):
        stats['negated_or_uncertain_skipped'] += 1
        return []

    # Strip bounded colon-delimited framing prefixes (e.g. "At TechCorp, the structure is as follows: Alice is the CEO.")
    m_colon_intro = re.match(r'^(?P<prefix>[^:;|]{1,90}):\s+(?P<rest>.+)$', c)
    if m_colon_intro:
        prefix = m_colon_intro.group('prefix').strip()
        rest = m_colon_intro.group('rest').strip()
        has_ungrounded_attr = bool(re.search(
            r'\b(?:according|hypothesis|hypotheses|rumor|rumour|legend|claim|claims|story|stories|myth|theory|alleged|suppos|uncertain|doubt|unverified|rejected|reported|simulation|speculation|unconfirmed|hypothetical|disputed|conditional|scenario|warning|said|says|alleges?|stated|wrote|notes?|thought|believes?|if)\b',
            prefix,
            re.IGNORECASE
        ))
        has_rest_verb = bool(re.search(rf'\b(?:also\s+)?{_KNOWN_PREFIX_VERB_PATTERN}\b', rest, re.IGNORECASE))
        if not has_ungrounded_attr and has_rest_verb:
            return _decompose_single_clause(rest, stats)

    # 0a. Safe introductory prepositional/framing phrase:
    #     "Under the revised charter, Cinder Quay is the capital of Grey Sound."
    #     "Across the road, Ochre Mill produces silk."
    m_intro = re.match(
        r'^(?P<intro>(?:Under|Across|Along|Around|At|Before|After|Behind|Beside|Between|Beyond|By|During|Following|From|In|Inside|Near|On|Outside|Over|Since|Through|Throughout|Toward|Towards|Within|Without)\s+[^,;]{1,60}?),\s+(?P<rest>.+)$',
        c,
        re.IGNORECASE
    )
    if m_intro:
        intro = m_intro.group('intro').strip()
        rest = m_intro.group('rest').strip()
        # Only discard a named spatial landmark or an operative charter/treaty.
        # A conditional or reported setting cannot support an unconditional triple.
        if re.fullmatch(
            r"(?:near|beside|across|along|behind) the (?:road|valley|quay|river|ridge|canal|shore|bridge)"
            r"|under the (?:revised|final|current|ratified) (?:charter|treaty)",
            intro, re.IGNORECASE
        ):
            return _decompose_single_clause(rest, stats)
        return []

    # 0. Leading subordinate concession/contrast clause: "While X ..., Y ..."
    m_lead_sub = re.match(
        r'^(?:while|whereas|although|though)\s+(?P<left>[^,;]+?),\s+(?P<right>.+)$',
        c,
        re.IGNORECASE
    )
    if m_lead_sub:
        left, right = m_lead_sub.group('left').strip(), m_lead_sub.group('right').strip()
        if (re.search(rf'\b(?:also\s+)?{_KNOWN_PREFIX_VERB_PATTERN}\b', left, re.IGNORECASE)
                and re.search(rf'\b(?:also\s+)?{_KNOWN_PREFIX_VERB_PATTERN}\b', right, re.IGNORECASE)):
            return _decompose_single_clause(left, stats) + _decompose_single_clause(right, stats)

    # 1. Comma-delimited appositive at subject position:
    #    "Paris, the capital of France, is located in Europe."
    m_app_cap = re.match(
        r'^(?P<subj>[A-Z0-9\u00C0-\u024F][^,;]{0,60}?),\s+(?:the\s+)?(?P<rel>capital(?:\s+city)?\s+of)\s+(?P<obj>[^,;]{1,60}?),\s+(?P<rest>.+)$',
        c, re.IGNORECASE
    )
    if m_app_cap:
        subj = m_app_cap.group('subj').strip()
        rel = m_app_cap.group('rel').strip()
        obj = m_app_cap.group('obj').strip()
        rest = m_app_cap.group('rest').strip()
        out = []
        out.extend(_decompose_single_clause(f"{subj} is the {rel} {obj}.", stats))
        out.extend(_decompose_single_clause(f"{subj} {rest}", stats))
        return out

    #    "Python, a programming language, was developed by Guido van Rossum."
    m_app_isa = re.match(
        rf'^(?P<subj>[A-Z0-9\u00C0-\u024F][^,;]{{0,60}}?),\s+(?:a|an)\s+(?P<kind>[^,;]{{1,50}}?),\s+(?P<rest>{_KNOWN_PREFIX_VERB_PATTERN}\b.+)$',
        c, re.IGNORECASE
    )
    if m_app_isa:
        subj = m_app_isa.group('subj').strip()
        kind = m_app_isa.group('kind').strip()
        rest = m_app_isa.group('rest').strip()
        out = []
        out.extend(_decompose_single_clause(f"{subj} is a {kind}.", stats))
        out.extend(_decompose_single_clause(f"{subj} {rest}", stats))
        return out

    # 2. Medial non-restrictive relative clause: "X, which <rel1>, <verb_rest>"
    m_med_which = re.match(
        rf'^(?P<subj>[A-Z0-9\u00C0-\u024F][^,;]{{0,60}}?),\s+(?:which|who)\s+(?P<rel1>[^,;]{{3,80}}?),\s+(?P<rest>{_KNOWN_PREFIX_VERB_PATTERN}\b.+)$',
        c, re.IGNORECASE
    )
    if m_med_which:
        subj = m_med_which.group('subj').strip()
        rel1 = m_med_which.group('rel1').strip()
        rest = m_med_which.group('rest').strip()
        out = []
        out.extend(_decompose_single_clause(f"{subj} {rel1}.", stats))
        out.extend(_decompose_single_clause(f"{subj} {rest}", stats))
        return out

    # 3. Coordinate conjunctions across clauses:
    #    ", and <clause>", ", while <clause>", ", whereas <clause>", ", but <clause>", "while <clause>", "whereas <clause>"
    coord_parts = re.split(
        r',\s+(?:and|while|whereas|but)\s+(?:however\s+)?|\s+(?:while|whereas)\s+',
        c,
        maxsplit=1,
        flags=re.IGNORECASE
    )
    if len(coord_parts) == 2:
        left, right = coord_parts[0].strip(), coord_parts[1].strip()
        # Only split if right side looks like a clause (starts with subject + optional adverb + verb)
        if re.search(rf'\b(?:also\s+)?{_KNOWN_PREFIX_VERB_PATTERN}\b', right, re.IGNORECASE):
            return _decompose_single_clause(left, stats) + _decompose_single_clause(right, stats)

    # 4. Trailing non-restrictive relative clause: "<main>, which <rel_rest>" or "<main>, who <rel_rest>"
    m_trail_rel = re.match(r'^(?P<main>.+?),\s+(?P<rpron>which|who)\s+(?P<rel_rest>.+)$', c, re.IGNORECASE)
    if m_trail_rel:
        main = m_trail_rel.group('main').strip()
        rpron = m_trail_rel.group('rpron').lower()
        rel_rest = m_trail_rel.group('rel_rest').strip()
        out = _decompose_single_clause(main, stats)
        antecedent = None
        if rpron == 'who':
            # Prefer subject if main looks like "Person is a role" or person subject
            m_s = re.match(r'^(?P<s>[^,]+?)\s+(?:is|was|lives|works|studies)\b', main, re.IGNORECASE)
            antecedent = _extract_np_from_clause(main)
            if m_s and antecedent and any(kw in antecedent.lower() for kw in ('scientist', 'student', 'engineer', 'physicist', 'chemist', 'mathematician', 'biologist', 'astronomer', 'programmer', 'author', 'professor', 'doctor')):
                antecedent = m_s.group('s').strip()
        else:
            antecedent = _extract_np_from_clause(main)
        if antecedent:
            out.extend(_decompose_single_clause(f"{antecedent} {rel_rest}", stats))
        return out

    # 5. Uncomma'd restrictive relative clause on IS_A:
    #    "Lang is a kind that was developed by Author"
    #    "Author is a computer scientist who works at Lab"
    m_rest_rel = re.match(
        r'^(?P<subj>.+?)\s+(?P<cop>is|was)\s+(?P<art>a|an)\s+(?P<kind>[^,;]+?)\s+(?P<rpron>that|which|who)\s+(?P<rel_rest>.+)$',
        c, re.IGNORECASE
    )
    if m_rest_rel:
        subj = m_rest_rel.group('subj').strip()
        cop = m_rest_rel.group('cop').strip()
        art = m_rest_rel.group('art').strip()
        kind = m_rest_rel.group('kind').strip()
        rel_rest = m_rest_rel.group('rel_rest').strip()
        out = []
        out.extend(_decompose_single_clause(f"{subj} {cop} {art} {kind}.", stats))
        out.extend(_decompose_single_clause(f"{subj} {rel_rest}", stats))
        return out

    # 6. Uncomma'd coordinate clause with explicit second subject + verb:
    #    "Country borders Neighbor and Country produces gold."
    m_uncomma_two_subj = re.match(
        rf'^(?P<left>.+?)\s+and\s+(?P<right>(?:I|He|She|It|[A-Z0-9\u00C0-\u024F][^\s,]*?(?:\s+[A-Z0-9\u00C0-\u024F][^\s,]*?){{0,4}})\s+{_KNOWN_PREFIX_VERB_PATTERN}\b.+)$',
        c
    )
    if m_uncomma_two_subj:
        left = m_uncomma_two_subj.group('left').strip()
        right = m_uncomma_two_subj.group('right').strip()
        # Guard against splitting inside compound noun phrases like "AI and ML engineering student"
        if re.search(rf'\b{_KNOWN_PREFIX_VERB_PATTERN}\b', left, re.IGNORECASE):
            return _decompose_single_clause(left, stats) + _decompose_single_clause(right, stats)

    # 7. Shared-subject predicate coordination:
    #    "Country borders Neighbor and produces gold."
    #    "Bob reports to Alice and is the CTO." / "Eve also reports to Charlie but is a Junior Engineer."
    _shared_verb = (
        r'(?:borders|neighbors|produces|manufactures|reports?\s+to|reported\s+to|'
        r'lives\s+in|works\s+at|studies\s+at|is\s+located\s+in|'
        r'was\s+founded\s+in|was\s+established\s+in|is\s+(?:a|an|the)|was\s+(?:a|an|the))'
    )
    m_shared_subj = re.match(
        rf'^(?:The\s+)?(?P<subj>[A-Za-z0-9\u00C0-\u024F][A-Za-z0-9\u00C0-\u024F\s\.\-\'’&]{{0,50}}?)\s+(?:also\s+)?(?P<v1>{_shared_verb}\s+[^,;]+?)(?:\s+as\s+well)?\s+(?:and|but)\s+(?:also\s+)?(?P<v2>{_shared_verb}\s+.+)$',
        c, re.IGNORECASE
    )
    if m_shared_subj:
        subj = m_shared_subj.group('subj').strip()
        v1 = m_shared_subj.group('v1').strip().rstrip('.')
        v2 = m_shared_subj.group('v2').strip().rstrip('.')
        return _decompose_single_clause(f"{subj} {v1}.", stats) + _decompose_single_clause(f"{subj} {v2}.", stats)

    # 8. Dual role / coordinated classification in IS_A:
    #    "Alan Turing was a mathematician and computer scientist."
    #    "Aurelia is a capital city and major administrative hub."
    m_dual_role = re.match(
        r'^(?P<subj>.+?)\s+(?P<cop>is|was)\s+(?P<art>a|an)\s+(?P<r1>(?:[A-Za-z]+\s+){0,2}(?:mathematician|physicist|chemist|biologist|astronomer|scientist|engineer|developer|author|writer|professor|doctor|teacher|capital\s+city|coastal\s+city|city|country|state|language|system|model|tool|framework|protocol))\s+and\s+(?P<r2>.+?)\.?$',
        c, re.IGNORECASE
    )
    if m_dual_role:
        subj = m_dual_role.group('subj').strip()
        cop = m_dual_role.group('cop').strip()
        r1 = m_dual_role.group('r1').strip()
        r2 = m_dual_role.group('r2').strip()
        if len(r1.split()) <= 4 and len(r2.split()) <= 5:
            art1 = 'an' if r1[0].lower() in 'aeiou' else 'a'
            art2 = 'an' if r2[0].lower() in 'aeiou' else 'a'
            return [f"{subj} {cop} {art1} {r1}.", f"{subj} {cop} {art2} {r2}."]

    return [c]


def segment_clauses(sentence: str, stats: Optional[Dict[str, int]] = None) -> List[str]:
    """
    Convert a raw sentence into a list of candidate atomic factual clauses.
    Handles pipe tables, list/bullet prefixes, parenthetical cleanup, semicolons,
    and deterministic intra-sentence clause decomposition.
    """
    if stats is None:
        stats = {'negated_or_uncertain_skipped': 0}

    cleaned = _strip_list_prefix(sentence)
    if not cleaned or cleaned.endswith('?'):
        return []

    # Handle structured 3-column table rows ("Entity | Relation | Target")
    if ' | ' in cleaned:
        parts = [p.strip() for p in cleaned.split('|')]
        if len(parts) == 3 and all(parts):
            p0_low, p1_low, p2_low = parts[0].lower(), parts[1].lower(), parts[2].lower()
            if p0_low in _TABLE_HEADER_WORDS and p1_low in _TABLE_HEADER_WORDS:
                return []
            if GLOBAL_RELATIONSHIP_REGISTRY.find_predicate_by_phrase(p1_low) or p1_low in ('is a', 'is an', 'located in', 'is a city in', 'is a state in'):
                if p1_low in ('located in', 'situated in', 'part of', 'component of'):
                    return [f"{parts[0]} is {parts[1]} {parts[2]}."]
                if p1_low == 'capital of':
                    return [f"{parts[0]} is the {parts[1]} {parts[2]}."]
                if p1_low in ('founded in', 'established in', 'created in', 'built in', 'started in',
                              'developed by', 'invented by', 'discovered by', 'authored by', 'written by', 'created by'):
                    return [f"{parts[0]} was {parts[1]} {parts[2]}."]
                return [f"{parts[0]} {parts[1]} {parts[2]}."]
        return []

    # Remove inline parentheticals (citations/years) safely
    cleaned = _strip_parentheticals(cleaned)
    if not cleaned:
        return []

    clauses: List[str] = []
    for semi_part in re.split(r'\s*;\s*', cleaned):
        semi_part = semi_part.strip()
        if not semi_part:
            continue
        clauses.extend(_decompose_single_clause(semi_part, stats))

    return clauses


class FactExtractor:
    """
    Deterministic rule-based extractor that scans raw text, splits it into
    sentences and atomic clauses, tests each clause against supported patterns,
    resolves unambiguous pronouns via DocumentContext, and produces Fact instances.
    """

    def __init__(self,
                 patterns: Optional[List[FactPattern]] = None,
                 relationship_registry: Optional[RelationshipRegistry] = None,
                 entity_registry: Optional[EntityRegistry] = None,
                 context_resolver: Optional[ContextResolver] = None):
        self.patterns = patterns or FACTUAL_PATTERNS
        self.rel_registry = relationship_registry or GLOBAL_RELATIONSHIP_REGISTRY
        self.entity_registry = entity_registry or GLOBAL_ENTITY_REGISTRY
        self.context_resolver = context_resolver or GLOBAL_CONTEXT_RESOLVER
        self.last_diagnostics: Dict[str, Any] = {}

    def extract_facts_with_diagnostics(self,
                                       raw_text: str,
                                       document_id: int,
                                       context: Optional[DocumentContext] = None) -> Tuple[List[Fact], Dict[str, Any]]:
        """Extract facts and return both the Fact list and extraction diagnostics."""
        facts = self.extract_facts(raw_text, document_id, context=context)
        return facts, dict(self.last_diagnostics)

    def extract_facts(self,
                      raw_text: str,
                      document_id: int,
                      context: Optional[DocumentContext] = None) -> List[Fact]:
        """
        Extract structured SPO facts from raw text for a specific document with
        speaker context, clause segmentation, and safe deterministic pronoun resolution.
        """
        if not raw_text or not raw_text.strip():
            self.last_diagnostics = {
                'total_sentences': 0,
                'matched_sentences': 0,
                'skipped_sentences': 0,
                'negated_or_uncertain_skipped': 0,
                'unresolved_pronoun_skipped': 0,
                'facts_extracted': 0,
                'duplicate_triples_skipped': 0,
            }
            return []

        sentences = split_sentences(raw_text)
        facts: List[Fact] = []
        seen_triples = set()

        diag = {
            'total_sentences': len(sentences),
            'matched_sentences': 0,
            'skipped_sentences': 0,
            'negated_or_uncertain_skipped': 0,
            'unresolved_pronoun_skipped': 0,
            'facts_extracted': 0,
            'duplicate_triples_skipped': 0,
        }

        # Build or use existing document context (Pass 1)
        doc_ctx = context or self.context_resolver.build_document_context(sentences, document_id)

        # Pass 2: Segment clauses and extract factual statements with safe reference resolution
        for sent_idx, sentence in sentences:
            clauses = segment_clauses(sentence, stats=diag)
            sentence_had_match = False
            sentence_subjects = {'person': set(), 'non_person': set()}

            for clause in clauses:
                matched_triple = None
                matched_pattern = None

                for pattern in self.patterns:
                    match_result = pattern.match(clause)
                    if match_result:
                        matched_triple = match_result
                        matched_pattern = pattern
                        break

                if not matched_triple or not matched_pattern:
                    continue

                subj, pred, obj = matched_triple

                # Perform reference & pronoun resolution
                if matched_pattern.is_speaker_declaration:
                    speaker_name = obj
                    doc_ctx.set_speaker(speaker_name)
                    subj = speaker_name
                    self.entity_registry.register_entity(canonical_name=speaker_name, entity_type="Person")
                elif subj.lower() in ('i', 'my') or subj.lower().startswith('my '):
                    resolved_subj, _ = self.context_resolver.resolve_subject_reference(subj, doc_ctx, sentence)
                    subj = resolved_subj
                elif subj.lower() in ('he', 'him', 'his', 'she', 'her', 'hers', 'it', 'its'):
                    resolved_subj, is_res = self.context_resolver.resolve_subject_reference(subj, doc_ctx, sentence)
                    if not is_res:
                        diag['unresolved_pronoun_skipped'] += 1
                        continue
                    subj = resolved_subj
                else:
                    resolved_subj, _ = self.context_resolver.resolve_subject_reference(subj, doc_ctx, sentence)
                    subj = resolved_subj

                # Decompose coordinate objects for multi-valued predicates (e.g., "Germany and Spain")
                canon_pred = self.rel_registry.get_canonical_predicate(pred)
                if canon_pred in _MULTI_VALUED_PREDICATES and re.search(r'\s+and\s+|,\s*', obj, re.IGNORECASE):
                    obj_candidates = [
                        part.strip().strip('"\'“”')
                        for part in re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+', obj, flags=re.IGNORECASE)
                        if part.strip()
                    ]
                else:
                    obj_candidates = [obj]

                # Update document entity context category after resolution
                ent_cat = infer_entity_category(subj, canon_pred, obj_candidates[0] if obj_candidates else obj)
                if ent_cat:
                    doc_ctx.record_entity_mention(subj, category=ent_cat)
                    candidates = sentence_subjects[ent_cat]
                    candidates.add(subj.casefold())
                    if ent_cat == 'person':
                        doc_ctx.person_ambiguous = len(candidates) > 1
                    else:
                        doc_ctx.non_person_ambiguous = len(candidates) > 1
                elif any(c.isupper() for c in subj):
                    # Also infer non-person for object entities in geographic/part-whole relations
                    if canon_pred in ('located in', 'capital of', 'is a city in', 'is a state in', 'is a country in', 'part of', 'borders'):
                        doc_ctx.record_entity_mention(subj, category='non_person')

                for single_obj in obj_candidates:
                    if not single_obj:
                        continue
                    # Re-check forbidden subject/object invariants
                    if subj.strip().lower() in FORBIDDEN_SUBJECTS:
                        continue

                    subj_entity = self.entity_registry.register_entity(canonical_name=subj)
                    obj_entity = self.entity_registry.register_entity(canonical_name=single_obj)

                    triple_key = (subj.lower(), pred.lower(), single_obj.lower())
                    if triple_key in seen_triples:
                        diag['duplicate_triples_skipped'] += 1
                        sentence_had_match = True
                        continue

                    seen_triples.add(triple_key)
                    sentence_had_match = True
                    facts.append(
                        Fact(
                            document_id=document_id,
                            subject=subj,
                            predicate=pred,
                            object=single_obj,
                            source_sentence=sentence,
                            sentence_index=sent_idx,
                            canonical_predicate=canon_pred,
                            subject_entity_id=subj_entity.entity_id if subj_entity else None,
                            object_entity_id=obj_entity.entity_id if obj_entity else None,
                            fact_status="asserted"
                        )
                    )

            if sentence_had_match:
                diag['matched_sentences'] += 1
            else:
                diag['skipped_sentences'] += 1

        diag['facts_extracted'] = len(facts)
        self.last_diagnostics = diag
        return facts
