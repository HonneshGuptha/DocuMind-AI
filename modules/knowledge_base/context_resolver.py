"""
Document Context and Pronoun Resolution Module
Provides deterministic reference resolution for first-person and third-person document statements.

ACADEMIC RESTRICTION COMPLIANCE:
Strictly rule-based and deterministic.
No coreference neural models, no statistical NLP, no probabilistic guessing.
Uses explicit syntactic patterns, grammatical positions, entity types, and established document entities.
Preserves unresolved references rather than fabricating identities.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


PERSON_HONORIFICS = ('dr.', 'prof.', 'mr.', 'mrs.', 'ms.', 'sir')

PERSON_ROLE_KEYWORDS: Set[str] = {
    'student', 'scientist', 'physicist', 'chemist', 'biologist', 'astronomer',
    'mathematician', 'programmer', 'engineer', 'developer', 'author', 'writer',
    'researcher', 'professor', 'doctor', 'teacher', 'diplomat', 'scholar',
    'architect', 'founder', 'co-founder', 'inventor', 'creator', 'discoverer',
    'ceo', 'cto', 'cfo', 'coo', 'cio', 'cmo', 'ciso', 'cso', 'president',
    'director', 'manager', 'head', 'leader', 'supervisor', 'coordinator',
    'officer', 'administrator', 'dean', 'chancellor', 'provost', 'rector'
}

NON_PERSON_ROLE_KEYWORDS: Set[str] = {
    'language', 'system', 'tool', 'toolkit', 'framework', 'protocol', 'model',
    'telescope', 'chamber', 'catalog', 'generator', 'sensor', 'engine', 'machine',
    'device', 'platform', 'software', 'library', 'city', 'state', 'country',
    'continent', 'province', 'district', 'territory', 'planet', 'element',
    'star', 'satellite', 'agency', 'university', 'college', 'institute',
    'school', 'company', 'organization', 'liquid', 'mammal', 'bird', 'hub',
    'capital city', 'coastal city', 'network', 'database', 'observatory'
}

PERSON_SUBJECT_PREDICATES: Set[str] = {'has name', 'lives in', 'works at', 'studies at', 'reports to'}
NON_PERSON_SUBJECT_PREDICATES: Set[str] = {
    'capital of', 'is a state in', 'is a city in', 'is a country in',
    'is a province in', 'is a district in', 'is a territory in', 'is a continent in',
    'located in', 'part of', 'borders', 'produces', 'established in', 'founded in',
    'created in', 'built in', 'developed by', 'invented by', 'authored by',
    'written by', 'discovered by', 'created by'
}


@dataclass
class DocumentContext:
    """Tracks document-level contextual entities and speaker identity."""
    document_id: Optional[int] = None
    speaker_name: Optional[str] = None
    speaker_entity_id: Optional[str] = None
    established_entities: List[str] = field(default_factory=list)
    recent_gendered_entities: Dict[str, str] = field(default_factory=dict)  # 'male' -> Name, 'female' -> Name
    last_person_subject: Optional[str] = None
    person_ambiguous: bool = False
    last_non_person_subject: Optional[str] = None
    non_person_ambiguous: bool = False
    entity_categories: Dict[str, str] = field(default_factory=dict)  # norm_name -> 'person' | 'non_person'

    def set_speaker(self, name: str, entity_id: Optional[str] = None):
        """Establish the canonical speaker identity for this document."""
        clean_name = name.strip()
        if clean_name:
            self.speaker_name = clean_name
            self.speaker_entity_id = entity_id or f"person:{clean_name.lower().replace(' ', '_')}"
            if clean_name not in self.established_entities:
                self.established_entities.insert(0, clean_name)
            self.record_entity_mention(clean_name, category='person')

    def record_entity_mention(self, name: str, category: Optional[str] = None, gender: Optional[str] = None):
        """Record an unambiguously mentioned entity and update recency state."""
        clean_name = name.strip()
        if not clean_name:
            return
        norm = clean_name.lower()

        if clean_name not in self.established_entities:
            self.established_entities.append(clean_name)

        if category is None:
            if any(norm.startswith(h + ' ') for h in PERSON_HONORIFICS):
                category = 'person'
            else:
                category = self.entity_categories.get(norm)

        if category in ('person', 'non_person'):
            self.entity_categories[norm] = category

        if category == 'person':
            self.last_person_subject = clean_name
            self.person_ambiguous = False
            if gender in ('male', 'female'):
                self.recent_gendered_entities[gender] = clean_name
        elif category == 'non_person':
            self.last_non_person_subject = clean_name
            self.non_person_ambiguous = False


def infer_entity_category(subject: str, predicate: str, obj: str) -> Optional[str]:
    """Deterministically infer whether subject is 'person' or 'non_person' from syntactic cues."""
    s_low = (subject or '').strip().lower()
    p_low = (predicate or '').strip().lower()
    o_low = (obj or '').strip().lower()

    if any(s_low.startswith(h + ' ') for h in PERSON_HONORIFICS):
        return 'person'
    if p_low in PERSON_SUBJECT_PREDICATES:
        return 'person'
    if p_low in NON_PERSON_SUBJECT_PREDICATES:
        return 'non_person'
    if p_low == 'is a':
        if any(kw in o_low for kw in PERSON_ROLE_KEYWORDS):
            return 'person'
        if any(kw in o_low for kw in NON_PERSON_ROLE_KEYWORDS):
            return 'non_person'
    return None


class ContextResolver:
    """
    Deterministic rule-based resolver for document speaker identities and pronoun references.
    """

    # First-person speaker identification patterns
    SPEAKER_PATTERNS = [
        re.compile(r'^(?:my\s+name\s+is|i\s+am\s+called|i\s+go\s+by)\s+(?P<name>[A-Z][A-Za-z0-9_\s\.\-]+?)\.?$', re.IGNORECASE),
        re.compile(r'^i\s+am\s+(?P<name>[A-Z][A-Za-z0-9_\s\.\-]+?)\.?$', re.IGNORECASE),
    ]

    # First-person pronouns
    FIRST_PERSON_PRONOUNS = {'i', 'me', 'my', 'mine'}

    # Third-person pronouns
    THIRD_PERSON_MALE = {'he', 'him', 'his'}
    THIRD_PERSON_FEMALE = {'she', 'her', 'hers'}
    THIRD_PERSON_NEUTRAL = {'it', 'its'}
    THIRD_PERSON_PLURAL = {'they', 'them', 'their'}

    # Common non-name words after "I am" to guard against misidentifying occupations as proper names
    NON_NAME_WORDS = {
        'a', 'an', 'the', 'studying', 'working', 'living', 'from', 'in', 'at', 'with', 'student',
        'engineer', 'developer', 'manager', 'professor', 'teacher', 'doctor', 'intern', 'happy', 'pleased'
    }

    def detect_speaker_identity(self, sentence: str) -> Optional[str]:
        """
        Check if a sentence explicitly establishes the document speaker's name.
        e.g., "My name is Honnesh." -> "Honnesh"
              "I am Honnesh." -> "Honnesh"
        """
        s = sentence.strip()
        for pat in self.SPEAKER_PATTERNS:
            m = pat.match(s)
            if m:
                cand = m.group('name').strip().rstrip('.!,')
                # Check that candidate is not an occupation phrase like "a student"
                words = cand.split()
                if words and words[0].lower() in self.NON_NAME_WORDS:
                    continue
                # Proper name should have at least one capitalized character
                if any(c.isupper() for c in cand):
                    # Clean trailing articles or common punctuation
                    cand = re.sub(r'^(?:The|A|An)\s+', '', cand, flags=re.IGNORECASE).strip()
                    if cand:
                        return cand
        return None

    def build_document_context(self, sentences: List[Tuple[int, str]], document_id: Optional[int] = None) -> DocumentContext:
        """
        Scan document sentences sequentially to establish document speaker and track entities.
        """
        ctx = DocumentContext(document_id=document_id)

        # Pass 1: Identify explicit speaker establishment
        for _, sent in sentences:
            speaker = self.detect_speaker_identity(sent)
            if speaker:
                ctx.set_speaker(speaker)
                break  # Earliest explicit speaker declaration binds document context

        return ctx

    def resolve_subject_reference(self, subject: str, context: Optional[DocumentContext],
                                  sentence_hint: Optional[str] = None) -> Tuple[str, bool]:
        """
        Resolve a subject mention (including pronouns) using the document context.
        Strictly avoids misattributing third-person pronouns to non-persons or ambiguous antecedents.

        Returns:
            Tuple of (resolved_subject_name, is_resolved_from_context)
        """
        clean_subj = subject.strip()
        lower_subj = clean_subj.lower()

        # 1. First-person pronoun resolution ("I", "My name", etc.)
        if lower_subj in self.FIRST_PERSON_PRONOUNS:
            if context and context.speaker_name:
                return (context.speaker_name, True)
            return ("Document Speaker", True)

        if lower_subj.startswith("my "):
            if context and context.speaker_name:
                return (context.speaker_name, True)
            return ("Document Speaker", True)

        # 2. Third-person male pronoun resolution ("He")
        if lower_subj in self.THIRD_PERSON_MALE:
            if context:
                if 'male' in context.recent_gendered_entities:
                    return (context.recent_gendered_entities['male'], True)
                if context.last_person_subject and not context.person_ambiguous:
                    return (context.last_person_subject, True)
            return (clean_subj, False)

        # 3. Third-person female pronoun resolution ("She")
        if lower_subj in self.THIRD_PERSON_FEMALE:
            if context:
                if 'female' in context.recent_gendered_entities:
                    return (context.recent_gendered_entities['female'], True)
                if context.last_person_subject and not context.person_ambiguous:
                    return (context.last_person_subject, True)
            return (clean_subj, False)

        # 4. Third-person singular neutral pronoun resolution ("It")
        if lower_subj in self.THIRD_PERSON_NEUTRAL:
            if context and context.last_non_person_subject and not context.non_person_ambiguous:
                return (context.last_non_person_subject, True)
            return (clean_subj, False)

        # 5. Plural pronouns ("They") are left unresolved unless explicitly unambiguous
        if lower_subj in self.THIRD_PERSON_PLURAL:
            return (clean_subj, False)

        # Named entity or third-person subject: record mention safely
        if context and clean_subj not in context.established_entities:
            if any(c.isupper() for c in clean_subj):
                context.established_entities.append(clean_subj)

        return (clean_subj, False)


GLOBAL_CONTEXT_RESOLVER = ContextResolver()
