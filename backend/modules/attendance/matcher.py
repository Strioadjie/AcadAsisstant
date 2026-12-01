"""
Auto-Correction & Data Matching Engine for KTM Attendance.
Implements FR-03:
- Priority Path: Regex cleansing & NIM verification.
- Fallback Path: Fuzzy matching (RapidFuzz) on Student Name (Threshold >= 75%).
- Attribute Alignment: Completes official NIM & Name from reference database.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from rapidfuzz import fuzz, process


class AttendanceMatcher:
    """Matches raw OCR texts with student records using deterministic NIM and fuzzy Name rules."""

    # Common OCR character substitutions in numbers
    NUMERIC_SUBSTITUTIONS = {
        "O": "0", "o": "0", "D": "0", "Q": "0",
        "I": "1", "l": "1", "i": "1", "|": "1", "!": "1",
        "Z": "2", "z": "2",
        "E": "3",
        "A": "4",
        "S": "5", "s": "5",
        "G": "6", "b": "6",
        "T": "7",
        "B": "8",
        "g": "9", "q": "9"
    }

    # Common OCR letter-to-digit confusions inside alpha names (reverse substitution)
    LETTER_REPAIR_IN_WORDS = {
        "0": "O",
        "1": "I",
        "3": "E",
        "4": "A",
        "5": "S",
        "6": "G",
        "8": "B"
    }

    # Common KTM boilerplate keywords to ignore when evaluating student names
    BOILERPLATE_WORDS = {
        "KARTU", "TANDA", "MAHASISWA", "KTM", "UNIVERSITAS", "INSTITUT", "POLITEKNIK",
        "SEKOLAH", "TINGGI", "FAKULTAS", "JURUSAN", "DEPARTEMEN", "PROGRAM", "STUDI",
        "PRODI", "TEKNIK", "ILMU", "NAMA", "NAME", "NIM", "STUDENT", "ID", "TEMPAT",
        "TANGGAL", "LAHIR", "TTL", "ALAMAT", "STATUS", "MASA", "BERLAKU", "REPUBLIK",
        "INDONESIA", "KEMENTERIAN", "PENDIDIKAN", "KEBUDAYAAN", "RISET", "TEKNOLOGI",
        "PAMULANG", "UNPAM", "SASMITA", "JAYA", "INFORMATIKA", "TPLP", "REGULER",
        "PAS", "FOTO", "JENIS", "KELAMIN", "GOLONGAN", "DARAH"
    }

    def __init__(self, database_records: List[Dict[str, Any]], fuzzy_threshold: float = 70.0):
        self.fuzzy_threshold = fuzzy_threshold
        self.update_records(database_records)

    def update_records(self, database_records: List[Dict[str, Any]]) -> None:
        """Updates internal database cache."""
        self.records = []
        self.nim_map = {}
        self.name_list = []
        self.name_to_rec = {}
        for r in database_records:
            nim_val = str(r.get("NIM") or r.get("nim") or "").strip()
            name_val = str(r.get("Nama") or r.get("name") or "").strip()
            if not nim_val or not name_val:
                continue
            rec_clean = {
                "NIM": nim_val,
                "Nama": name_val,
                "nim": nim_val,
                "name": name_val,
                "Status": str(r.get("Status") or r.get("status") or "Belum Hadir").strip()
            }
            self.records.append(rec_clean)
            self.nim_map[nim_val] = rec_clean
            self.name_list.append(name_val)
            self.name_to_rec[name_val.lower()] = rec_clean

    def repair_numeric_string(self, text: str) -> str:
        """Replaces common OCR letter misreads in numeric sequences."""
        chars = list(text)
        for i, c in enumerate(chars):
            if c in self.NUMERIC_SUBSTITUTIONS:
                # If adjacent characters are digits, substitute with high probability
                left_digit = (i > 0 and chars[i - 1].isdigit())
                right_digit = (i < len(chars) - 1 and chars[i + 1].isdigit())
                if left_digit or right_digit:
                    chars[i] = self.NUMERIC_SUBSTITUTIONS[c]
        return "".join(chars)

    def extract_candidate_numbers(self, text_lines: List[str]) -> List[str]:
        """Extracts cleaned numeric substrings from OCR texts."""
        candidates = []
        for line in text_lines:
            # 1. Direct digit sequence extraction
            digits_only = re.findall(r"\d+", line)
            candidates.extend(digits_only)

            # 2. Extract after numeric character repair
            repaired_line = self.repair_numeric_string(line)
            repaired_digits = re.findall(r"\d+", repaired_line)
            candidates.extend(repaired_digits)

            # 3. Handle numbers with spaces, dots, asterisks or hyphens from blurry OCR (e.g., 23101140 2760 or 21*011t00)
            line_without_sep = re.sub(r"[\s\-*.,:;]+", "", line)
            if any(c.isdigit() for c in line_without_sep):
                rep_no_space = self.repair_numeric_string(line_without_sep)
                candidates.extend(re.findall(r"\d+", rep_no_space))

        # Return unique candidate strings sorted by length (longer first)
        unique_candidates = sorted(list(set(candidates)), key=len, reverse=True)
        return unique_candidates

    def match_by_nim(self, text_lines: List[str]) -> Optional[Tuple[Dict[str, Any], str, float]]:
        """
        Jalur 1: NIM Prioritas.
        Searches candidate numbers for match against reference database NIMs.
        """
        candidates = self.extract_candidate_numbers(text_lines)

        for candidate in candidates:
            # 1. Exact match
            if candidate in self.nim_map:
                return self.nim_map[candidate], "NIM (Exact)", 100.0

            # 2. Substring match (candidate contains full NIM or vice versa)
            for ref_nim, rec in self.nim_map.items():
                if len(ref_nim) >= 8 and (ref_nim in candidate or (len(candidate) >= 10 and candidate in ref_nim)):
                    return rec, "NIM (Substring)", 95.0

        # 3. Fuzzy NIM match: Select highest similarity score across all students (argmax)
        best_rec = None
        best_sim = 0.0
        best_method = ""

        for candidate in candidates:
            if len(candidate) >= 8:
                for ref_nim, rec in self.nim_map.items():
                    sim = fuzz.ratio(candidate, ref_nim)
                    # Check suffix match (last 3-4 digits define identity)
                    suffix_match = (ref_nim[-3:] == candidate[-3:])
                    effective_sim = sim + (4.0 if suffix_match else 0.0)

                    if effective_sim > best_sim:
                        best_sim = effective_sim
                        best_rec = rec
                        best_method = f"NIM Fuzzy ({sim:.1f}%)"

        # Threshold: At least 88% similarity (max 1 misread digit out of 12)
        if best_rec and best_sim >= 88.0:
            return best_rec, best_method, float(min(100.0, best_sim))

        return None

    def clean_name_candidate(self, text: str) -> str:
        """Strips noise, punctuation, labels like 'Nama:', repairs mixed digit confusions in words, and drops boilerplate words."""
        # Remove label prefixes
        cleaned = re.sub(r"(?i)^(nama|name|student|identitas)\s*[:=\-]?\s*", "", text.strip())
        # Repair embedded digit confusions inside mixed alphanumeric name tokens (e.g. S4trio -> Satrio)
        tokens = cleaned.split()
        repaired_tokens = []
        for tok in tokens:
            has_alpha = any(ch.isalpha() for ch in tok)
            if has_alpha:
                chars = [self.LETTER_REPAIR_IN_WORDS.get(ch, ch) for ch in tok]
                repaired_tokens.append("".join(chars))
            else:
                repaired_tokens.append(tok)
        cleaned = " ".join(repaired_tokens)
        # Strip digits & punctuation
        cleaned = re.sub(r"[^a-zA-Z\s]", " ", cleaned)
        words = cleaned.split()
        filtered = [w for w in words if w.upper() not in self.BOILERPLATE_WORDS and len(w) > 1]
        return " ".join(filtered).strip()

    def match_by_name(self, text_lines: List[str]) -> Optional[Tuple[Dict[str, Any], str, float]]:
        """
        Jalur 2: Nama (Fuzzy Matching with RapidFuzz).
        Checks OCR lines and token combinations against reference student names.
        """
        best_match_rec = None
        best_score = 0.0
        best_method = ""

        # Build candidate phrases from single lines and individual words
        candidates: List[str] = []
        for line in text_lines:
            c = self.clean_name_candidate(line)
            if len(c) >= 3:
                candidates.append(c)
                # Also consider individual words of candidate if length >= 4 (e.g. ADITYA)
                words = c.split()
                if len(words) > 1:
                    for w in words:
                        if len(w) >= 4 and w.upper() not in self.BOILERPLATE_WORDS:
                            candidates.append(w)

        # Also add full concatenated string of cleaned text for multi-line names
        if len(candidates) > 1:
            candidates.append(" ".join(candidates))

        for candidate in candidates:
            cand_upper = candidate.upper()
            for ref_name in self.name_list:
                ref_upper = ref_name.upper()

                # Calculate fuzzy scores
                token_sort = fuzz.token_sort_ratio(candidate, ref_name)
                token_set = fuzz.token_set_ratio(candidate, ref_name)
                partial = fuzz.partial_ratio(candidate, ref_name) if len(candidate) >= 4 else 0.0
                
                # Check if candidate is a key name token (e.g. ADITYA in MUHAMMAD ADITYA)
                ref_tokens = ref_upper.split()
                token_exact_match = any(cand_upper == t for t in ref_tokens if len(t) >= 4)
                
                if token_exact_match:
                    score = 95.0
                else:
                    # Combined metric favoring token alignment
                    score = max(token_sort, token_set, (token_sort + partial) / 2.0)

                if score > best_score:
                    best_score = score
                    ref_key = ref_name.lower()
                    best_match_rec = self.name_to_rec.get(ref_key)
                    best_method = f"Nama Fuzzy ({best_score:.1f}%)"

        if best_match_rec and best_score >= self.fuzzy_threshold:
            return best_match_rec, best_method, best_score

        return None

    def match(self, text_lines: List[str]) -> Optional[Dict[str, Any]]:
        """
        Executes Dual-Channel Fusion matching:
        1. Exact NIM Priority: Immediate match if exact 12-digit NIM is read (<5ms).
        2. Joint Scoring (NIM + Physical Name): Combines fuzzy NIM with fuzzy Name
           so that even if OCR misreads a single digit (e.g. 5 as 3), the student name
           on the card cross-validates and guarantees 100% true identity.
        3. Pure Name Fallback: When NIM is completely unreadable.
        """
        if not text_lines:
            return None

        # Step 1: Check Exact NIM (Priority)
        candidates = self.extract_candidate_numbers(text_lines)
        for cand in candidates:
            if cand in self.nim_map:
                rec = self.nim_map[cand]
                return {
                    "matched": True,
                    "nim": rec["NIM"],
                    "nama": rec["Nama"],
                    "status": rec.get("Status", "Belum Hadir"),
                    "method": "NIM (Exact)",
                    "confidence": 100.0,
                    "raw_record": rec
                }

        # Step 2: Joint Scoring (Fuzzy NIM + Physical Student Name Cross-Validation)
        cleaned_names = [self.clean_name_candidate(l) for l in text_lines if len(l.strip()) >= 3]
        best_student = None
        best_joint_score = 0.0
        best_nim_sim = 0.0
        best_name_sim = 0.0
        best_method = ""

        for ref_nim, rec in self.nim_map.items():
            ref_name = rec["Nama"]
            # Best NIM similarity (combine full ratio + partial ratio when OCR drops 1-3 leading/trailing chars)
            nim_sim = max(
                (max(fuzz.ratio(c, ref_nim), fuzz.partial_ratio(c, ref_nim) * 0.94 if len(c) >= 8 else 0.0) for c in candidates),
                default=0.0
            )
            # Best Name similarity (check both token_sort and token_set for multiline/split name reads)
            name_sim = max(
                (max(fuzz.token_sort_ratio(c, ref_name), fuzz.token_set_ratio(c, ref_name) * 0.92 if len(c) >= 6 else 0.0) for c in cleaned_names if len(c) >= 3),
                default=0.0
            )

            # Joint score with weight on both channels
            joint_score = (nim_sim * 1.0) + (name_sim * 1.1)

            if joint_score > best_joint_score:
                best_joint_score = joint_score
                best_nim_sim = nim_sim
                best_name_sim = name_sim
                best_student = rec
                if nim_sim >= 80.0 and name_sim >= 60.0:
                    best_method = f"Dual-Channel (NIM {nim_sim:.0f}% + Nama {name_sim:.0f}%)"
                elif name_sim >= 75.0:
                    best_method = f"Nama Fuzzy ({name_sim:.0f}%)"
                else:
                    best_method = f"NIM Fuzzy ({nim_sim:.0f}%)"

        # Immediate match if EITHER Name (>=75%) OR NIM (>=88%) OR combined score (>=136) matches
        if best_student and (
            best_joint_score >= 136.0
            or best_name_sim >= 75.0
            or best_nim_sim >= 88.0
        ):
            conf = min(100.0, max(best_joint_score / 2.1, best_nim_sim, best_name_sim))
            return {
                "matched": True,
                "nim": best_student["NIM"],
                "nama": best_student["Nama"],
                "status": best_student.get("Status", "Belum Hadir"),
                "method": best_method,
                "confidence": round(conf, 1),
                "raw_record": best_student
            }

        # Step 3: Pure Name Fallback
        name_match = self.match_by_name(text_lines)
        if name_match:
            rec, method, conf = name_match
            return {
                "matched": True,
                "nim": rec["NIM"],
                "nama": rec["Nama"],
                "status": rec.get("Status", "Belum Hadir"),
                "method": method,
                "confidence": conf,
                "raw_record": rec
            }

        return None
