import re
from typing import List, Optional, Tuple, Dict, Any
from backend.app.ingestion.schemas import (
    CleanedPage,
    ChapterCandidate,
    TopicCandidate,
    StructureConfidence,
    DetectionSource,
)


class StructureParser:
    """
    Deterministic curriculum structure detector.
    Analyzes page content and extracted table of contents to identify:
    - Chapter candidates (e.g. Chapter 1, Unit 1, Lesson 1)
    - Topic candidates (e.g. 1.1, 1.2, section headers)
    
    CRITICAL RESEARCH INTEGRITY RULE:
    NEVER invent fake topics. If no subsections are detected within a chapter,
    the topic candidate remains an explicit chapter-level primary topic
    or marked AMBIGUOUS / LOW_CONFIDENCE.
    """

    def __init__(self):
        # Chapter pattern matches
        self.chapter_patterns = [
            # "Chapter 1 Chemical Reactions and Equations 1" or "Chapter 1 : Title"
            re.compile(r"^(?:CHAPTER|UNIT|LESSON)\s*(\d+|[IVXLCDM]+)[\s:.\-]+([^\n\d]+?)(?:\s+\d+)?$", re.IGNORECASE),
            # "1. Chemical Reactions and Equations"
            re.compile(r"^(\d+)\.\s+([A-Z][A-Za-z0-9\s,\-–\(\)]+)$"),
            # Inverted NCERT style: "1CHAPTER" or "CHAPTER 1"
            re.compile(r"^(\d+)\s*CHAPTER$", re.IGNORECASE),
            re.compile(r"^CHAPTER\s*(\d+)$", re.IGNORECASE),
        ]

        # Topic/subsection pattern matches: e.g. "1.1 Chemical Equations", "2.3 What is a Base?"
        self.topic_pattern = re.compile(
            r"^(\d+)\.(\d+)\s+([A-Z][A-Za-z0-9\s,\-–\?\(\)\/:'’&\.]+)$"
        )

    _WORD_TO_INT = {
        "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5,
        "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9, "TEN": 10,
        "ELEVEN": 11, "TWELVE": 12, "THIRTEEN": 13, "FOURTEEN": 14, "FIFTEEN": 15,
        "SIXTEEN": 16, "SEVENTEEN": 17, "EIGHTEEN": 18, "NINETEEN": 19, "TWENTY": 20,
    }

    @staticmethod
    def _normalize_spaced_keyword(line: str) -> str:
        """Collapse spaced-letter NCERT headings such as 'C H A P T E R 1' -> 'CHAPTER 1'."""
        collapsed = re.sub(
            r"\b(?:C\s+H\s+A\s+P\s+T\s+E\s+R)\b",
            "CHAPTER",
            line,
            flags=re.IGNORECASE,
        )
        collapsed = re.sub(
            r"\b(?:U\s+N\s+I\s+T)\b",
            "UNIT",
            collapsed,
            flags=re.IGNORECASE,
        )
        return re.sub(r"\s+", " ", collapsed).strip()

    @classmethod
    def _parse_chapter_num(cls, token: str) -> Optional[int]:
        tok = token.strip().upper()
        if tok.isdigit():
            return int(tok)
        return cls._WORD_TO_INT.get(tok)

    def parse_structure(
        self,
        cleaned_pages: List[CleanedPage],
    ) -> List[ChapterCandidate]:
        """
        Extracts chapter and topic candidates from the sequence of cleaned pages.
        Attempts TOC-based extraction first. If TOC is absent or insufficient,
        falls back to page-by-page heading heuristics.
        """
        # 1. Attempt TOC detection in early pages (pages 1 to 25)
        toc_chapters = self._detect_toc_structure(cleaned_pages)
        if toc_chapters and len(toc_chapters) >= 2:
            # We found a viable TOC! Refine topic candidates within the page ranges
            self._refine_topics_from_pages(toc_chapters, cleaned_pages)
            return toc_chapters

        # 2. Fallback: Scan full book for chapter title patterns
        fallback_chapters = self._scan_chapters_from_pages(cleaned_pages)
        if fallback_chapters:
            self._refine_topics_from_pages(fallback_chapters, cleaned_pages)
            return fallback_chapters

        # 3. If no chapters detected at all, create a single unsegmented chapter
        # with LOW_CONFIDENCE to avoid failing or inventing structure
        return [
            ChapterCandidate(
                chapter_number=1,
                chapter_title="General Curriculum Content",
                start_pdf_page=1,
                end_pdf_page=cleaned_pages[-1].pdf_page_number if cleaned_pages else 1,
                confidence=StructureConfidence.LOW_CONFIDENCE,
                detection_method=DetectionSource.HEURISTIC,
                topics=[
                    TopicCandidate(
                        topic_order=1,
                        topic_title="General Content",
                        start_pdf_page=1,
                        end_pdf_page=cleaned_pages[-1].pdf_page_number if cleaned_pages else 1,
                        confidence=StructureConfidence.LOW_CONFIDENCE,
                        detection_method=DetectionSource.HEURISTIC,
                    )
                ],
            )
        ]

    def _detect_toc_structure(self, early_pages: List[CleanedPage]) -> List[ChapterCandidate]:
        """
        Inspects pages for 'CONTENTS' or 'TABLE OF CONTENTS' sections.
        Supports multi-page TOCs (e.g. First Flight, Maths) and tight numeric formatting.
        """
        chapters: List[ChapterCandidate] = []
        toc_pattern_ch = re.compile(
            r"^(?:CHAPTER|UNIT|LESSON)\s*(\d+|[IVXLCDM]+)[\s:.\-]+([^\n\d]+?)\s+(\d+)\s*$",
            re.IGNORECASE,
        )
        toc_pattern_num = re.compile(
            r"^(\d+)\.\s+([^\n\d]+?)\s+(\d+)\s*$"
        )
        # Handles tight numbers: "1. Real Numbers1", "2. Polynomials10"
        toc_pattern_tight = re.compile(
            r"^(\d+)\.\s+([A-Za-z\s,\-–\(\)]+?)(\d+)\s*$"
        )
        # Handles OCR corrupted numbers e.g. "’. Madam Rides the Bus 94" -> 7
        toc_pattern_special = re.compile(
            r"^([0-9\u2018\u2019\ufffd\x91\x92]+)\.\s+([^\n\d]+?)\s+(\d+)\s*$"
        )

        # First find where TOC begins
        in_toc = False
        toc_page_indices = []
        toc_section_re = re.compile(r"^(\d+)\.(\d+)\s+.+?\s+(\d+)\s*$")
        for idx, page in enumerate(early_pages[:25]):
            if not page.cleaned_text:
                continue
            text_upper = page.cleaned_text.upper()
            if "CONTENTS" in text_upper or "INDEX" in text_upper:
                in_toc = True
                toc_page_indices.append(idx)
            elif in_toc:
                # Often TOC spans 2-3 consecutive pages without repeating the title
                has_toc_line = False
                for l in page.cleaned_text.split("\n"):
                    l_str = self._normalize_spaced_keyword(l.strip())
                    if (
                        toc_pattern_ch.match(l_str)
                        or toc_pattern_num.match(l_str)
                        or toc_pattern_tight.match(l_str)
                        or toc_pattern_special.match(l_str)
                        or toc_section_re.match(l_str)
                        or re.match(r"^CHAPTER\s+\d+\s*$", l_str, re.IGNORECASE)
                    ):
                        has_toc_line = True
                        break
                if has_toc_line:
                    toc_page_indices.append(idx)
                else:
                    in_toc = False

        # Concatenate all TOC lines in order so multi-page chapter blocks stay contiguous
        toc_lines: List[str] = []
        for idx in toc_page_indices:
            toc_lines.extend(early_pages[idx].cleaned_text.split("\n"))

        ncert_ch_header_re = re.compile(r"^(?:CHAPTER|UNIT)\s+(\d+|[A-Z]+)\s*$", re.IGNORECASE)
        appendix_re = re.compile(r"^(?:APPENDICES|ANSWERS)\s+(\d+)\s*$", re.IGNORECASE)
        back_matter_printed_page: Optional[int] = None

        i = 0
        while i < len(toc_lines):
            raw_line = toc_lines[i].strip()
            line_clean = self._normalize_spaced_keyword(raw_line)
            if not line_clean:
                i += 1
                continue

            m_app = appendix_re.match(line_clean)
            if m_app and back_matter_printed_page is None:
                back_matter_printed_page = int(m_app.group(1))
                i += 1
                continue

            # Case A: NCERT multi-line TOC block ("CHAPTER 1" -> title line(s) -> "1.1 Intro 1")
            m_hdr = ncert_ch_header_re.match(line_clean)
            if m_hdr:
                ch_num = self._parse_chapter_num(m_hdr.group(1))
                if ch_num is not None:
                    title_parts: List[str] = []
                    first_printed_page: Optional[int] = None
                    j = i + 1
                    while j < len(toc_lines):
                        nxt = self._normalize_spaced_keyword(toc_lines[j].strip())
                        if not nxt:
                            j += 1
                            continue
                        if ncert_ch_header_re.match(nxt):
                            break
                        m_sec = toc_section_re.match(nxt)
                        if m_sec and int(m_sec.group(1)) == ch_num:
                            first_printed_page = int(m_sec.group(3))
                            break
                        if not toc_section_re.match(nxt) and len(title_parts) < 3:
                            title_parts.append(nxt)
                            j += 1
                        else:
                            break
                    if title_parts and first_printed_page is not None and not any(c.chapter_number == ch_num for c in chapters):
                        chapters.append(
                            ChapterCandidate(
                                chapter_number=ch_num,
                                chapter_title=" ".join(title_parts).strip(),
                                start_pdf_page=first_printed_page,
                                end_pdf_page=first_printed_page,
                                confidence=StructureConfidence.CONFIDENT,
                                detection_method=DetectionSource.TOC,
                                source_reference=f"NCERT TOC Entry: CHAPTER {ch_num}",
                                topics=[],
                            )
                        )
                        i = j + 1
                        continue

            # Case B: Single-line TOC patterns
            m = (
                toc_pattern_ch.match(line_clean)
                or toc_pattern_num.match(line_clean)
                or toc_pattern_tight.match(line_clean)
            )
            if m:
                ch_num_str = m.group(1)
                try:
                    ch_num = int(ch_num_str)
                except ValueError:
                    ch_num = len(chapters) + 1

                title = m.group(2).strip()
                printed_page = int(m.group(3))

                if not any(c.chapter_number == ch_num for c in chapters):
                    chapters.append(
                        ChapterCandidate(
                            chapter_number=ch_num,
                            chapter_title=title,
                            start_pdf_page=printed_page,
                            end_pdf_page=printed_page,
                            confidence=StructureConfidence.CONFIDENT,
                            detection_method=DetectionSource.TOC,
                            source_reference=f"TOC Entry: {line_clean}",
                            topics=[],
                        )
                    )
                i += 1
                continue

            m2 = toc_pattern_special.match(line_clean)
            if m2:
                raw_num = m2.group(1)
                digits = re.findall(r"\d+", raw_num)
                expected_num = (chapters[-1].chapter_number + 1) if chapters else 1
                ch_num = int(digits[0]) if digits else expected_num
                title = m2.group(2).strip()
                printed_page = int(m2.group(3))

                if not any(c.chapter_number == ch_num for c in chapters):
                    chapters.append(
                        ChapterCandidate(
                            chapter_number=ch_num,
                            chapter_title=title,
                            start_pdf_page=printed_page,
                            end_pdf_page=printed_page,
                            confidence=StructureConfidence.CONFIDENT,
                            detection_method=DetectionSource.TOC,
                            source_reference=f"TOC Entry: {line_clean}",
                            topics=[],
                        )
                    )
            i += 1

        # If TOC chapters were found, sort by chapter number and align page ranges
        if chapters:
            chapters.sort(key=lambda c: c.chapter_number)
            last_toc_pdf_page = max((early_pages[idx].pdf_page_number for idx in toc_page_indices), default=0)
            self._align_toc_chapters_to_pdf_pages(
                chapters,
                early_pages,
                back_matter_printed_page=back_matter_printed_page,
                min_content_pdf_page=last_toc_pdf_page + 1,
            )

        return chapters

    def _align_toc_chapters_to_pdf_pages(
        self,
        chapters: List[ChapterCandidate],
        pages: List[CleanedPage],
        back_matter_printed_page: Optional[int] = None,
        min_content_pdf_page: int = 2,
    ):
        """
        Calibrates TOC printed page numbers to physical PDF page numbers using:
        1. Multi-anchor consensus between printed_page_number and pdf_page_number on body pages.
        2. Multi-chapter heading/title matching in top lines across all TOC chapters.
        Rejects impossible negative or pre-TOC offsets.
        """
        if not chapters:
            return

        candidate_offsets: List[int] = []

        # Signal 1: direct printed_page_number vs pdf_page_number on body pages
        for p in pages:
            if p.pdf_page_number >= min_content_pdf_page and p.printed_page_number is not None:
                off = p.pdf_page_number - p.printed_page_number
                if 0 <= off <= 80:
                    candidate_offsets.append(off)

        # Signal 2: multi-chapter title/heading anchors in top lines of body pages
        for ch in chapters:
            search_words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", ch.chapter_title)]
            if not search_words:
                search_words = [w.lower() for w in ch.chapter_title.split() if len(w) >= 3]
            if not search_words:
                continue
            for p in pages:
                if p.pdf_page_number < min_content_pdf_page or not p.cleaned_text:
                    continue
                top_lines = "\n".join(p.cleaned_text.split("\n")[:8]).lower()
                if "contents" in top_lines[:150]:
                    continue
                has_ch_hdr = bool(re.search(rf"\b(?:chapter\s+{ch.chapter_number}|{ch.chapter_number}\.\s+{re.escape(search_words[0])})\b", top_lines))
                matches = sum(1 for w in search_words if w in top_lines)
                if (has_ch_hdr or len(search_words) >= 2) and matches == len(search_words):
                    off = p.pdf_page_number - ch.start_pdf_page
                    if 0 <= off <= 80:
                        candidate_offsets.append(off)
                        break

        if candidate_offsets:
            # Consensus (mode, breaking ties by median)
            from collections import Counter
            counts = Counter(candidate_offsets)
            max_freq = max(counts.values())
            modes = sorted(k for k, v in counts.items() if v == max_freq)
            detected_offset = modes[len(modes) // 2]
        else:
            detected_offset = max(0, min_content_pdf_page - chapters[0].start_pdf_page)

        # Apply offset to all chapters and enforce strict monotonic boundaries
        max_page = pages[-1].pdf_page_number if pages else 999
        for ch in chapters:
            ch.start_pdf_page = min(max_page, max(min_content_pdf_page, ch.start_pdf_page + detected_offset))

        for i in range(len(chapters)):
            if i < len(chapters) - 1:
                next_start = chapters[i + 1].start_pdf_page
                if next_start <= chapters[i].start_pdf_page:
                    chapters[i + 1].start_pdf_page = min(max_page, chapters[i].start_pdf_page + 1)
                    next_start = chapters[i + 1].start_pdf_page
                chapters[i].end_pdf_page = max(chapters[i].start_pdf_page, next_start - 1)
            else:
                if back_matter_printed_page is not None:
                    bm_pdf_page = min(max_page, max(chapters[i].start_pdf_page, back_matter_printed_page + detected_offset - 1))
                    chapters[i].end_pdf_page = bm_pdf_page
                else:
                    chapters[i].end_pdf_page = max_page

    def _scan_chapters_from_pages(self, pages: List[CleanedPage]) -> List[ChapterCandidate]:
        """
        Scans pages sequentially for prominent chapter headings.
        """
        chapters: List[ChapterCandidate] = []
        heading_re = re.compile(r"^(?:CHAPTER|UNIT)\s*(\d+|[A-Z]+)(?:[\s:\-]+([^\n]+))?$", re.IGNORECASE)
        inverted_re = re.compile(r"^(\d+)\s*CHAPTER$", re.IGNORECASE)

        for page in pages:
            if not page.cleaned_text:
                continue
            lines = [self._normalize_spaced_keyword(l.strip()) for l in page.cleaned_text.split("\n") if l.strip()]
            for idx, line in enumerate(lines[:5]):  # Check first 5 lines of page
                m = heading_re.match(line)
                if m:
                    ch_num = self._parse_chapter_num(m.group(1))
                    if ch_num is None:
                        continue
                    title = m.group(2) if m.group(2) else ""
                    if not title and idx + 1 < len(lines):
                        # Title might be on next line
                        title = lines[idx + 1]
                    title = title.strip() if title else f"Chapter {ch_num}"

                    # Avoid duplicates on consecutive pages
                    if not chapters or chapters[-1].chapter_number != ch_num:
                        if chapters:
                            chapters[-1].end_pdf_page = max(chapters[-1].start_pdf_page, page.pdf_page_number - 1)
                        chapters.append(
                            ChapterCandidate(
                                chapter_number=ch_num,
                                chapter_title=title,
                                start_pdf_page=page.pdf_page_number,
                                end_pdf_page=page.pdf_page_number,
                                confidence=StructureConfidence.CONFIDENT,
                                detection_method=DetectionSource.HEADING,
                                topics=[],
                            )
                        )
                    break
                
                m2 = inverted_re.match(line)
                if m2:
                    ch_num = int(m2.group(1))
                    # Title is usually the lines preceding or following
                    title = lines[0] if idx > 0 else (lines[idx + 1] if idx + 1 < len(lines) else f"Chapter {ch_num}")
                    if not chapters or chapters[-1].chapter_number != ch_num:
                        if chapters:
                            chapters[-1].end_pdf_page = max(chapters[-1].start_pdf_page, page.pdf_page_number - 1)
                        chapters.append(
                            ChapterCandidate(
                                chapter_number=ch_num,
                                chapter_title=title,
                                start_pdf_page=page.pdf_page_number,
                                end_pdf_page=page.pdf_page_number,
                                confidence=StructureConfidence.CONFIDENT,
                                detection_method=DetectionSource.HEADING,
                                topics=[],
                            )
                        )
                    break

        if chapters and pages:
            chapters[-1].end_pdf_page = pages[-1].pdf_page_number

        return chapters

    def _refine_topics_from_pages(
        self,
        chapters: List[ChapterCandidate],
        pages: List[CleanedPage],
    ):
        """
        Scans pages within each chapter's boundaries to find topic candidates.
        """
        page_map = {p.pdf_page_number: p for p in pages}

        for chapter in chapters:
            topics: List[TopicCandidate] = []
            current_topic: Optional[TopicCandidate] = None
            seen_sec_nums: Dict[Tuple[int, int], int] = {}
            in_exercises = False

            for p_num in range(chapter.start_pdf_page, chapter.end_pdf_page + 1):
                page = page_map.get(p_num)
                if not page or not page.cleaned_text:
                    continue

                lines = page.cleaned_text.split("\n")
                for line in lines:
                    line_str = line.strip()
                    if re.match(r"^(?:ADDITIONAL\s+)?EXERCISES\s*$", line_str, re.IGNORECASE):
                        in_exercises = True
                        continue
                    if in_exercises:
                        continue

                    m = self.topic_pattern.match(line_str)
                    if m:
                        sec_major = int(m.group(1))
                        sec_minor = int(m.group(2))
                        if sec_major == chapter.chapter_number or len(topics) == 0:
                            topic_title = m.group(3).strip()
                            sec_key = (sec_major, sec_minor)
                            if sec_key in seen_sec_nums:
                                # Update title/page only if this is an uppercase body section heading
                                if topic_title.isupper():
                                    existing_idx = seen_sec_nums[sec_key]
                                    if existing_idx < len(topics):
                                        topics[existing_idx].topic_title = f"{sec_major}.{sec_minor} {topic_title}"
                                        topics[existing_idx].start_pdf_page = p_num
                                    elif current_topic and current_topic.topic_order - 1 == existing_idx:
                                        current_topic.topic_title = f"{sec_major}.{sec_minor} {topic_title}"
                                        current_topic.start_pdf_page = p_num
                                continue

                            if current_topic:
                                current_topic.end_pdf_page = max(current_topic.start_pdf_page, p_num - 1)
                                topics.append(current_topic)

                            seen_sec_nums[sec_key] = len(topics)
                            current_topic = TopicCandidate(
                                topic_order=len(topics) + 1,
                                topic_title=f"{sec_major}.{sec_minor} {topic_title}",
                                start_pdf_page=p_num,
                                end_pdf_page=p_num,
                                confidence=StructureConfidence.CONFIDENT,
                                detection_method=DetectionSource.HEADING,
                            )

            if current_topic:
                current_topic.end_pdf_page = chapter.end_pdf_page
                topics.append(current_topic)

            # If no numbered topics were found, create one primary topic for the chapter
            if not topics:
                topics.append(
                    TopicCandidate(
                        topic_order=1,
                        topic_title=chapter.chapter_title,
                        start_pdf_page=chapter.start_pdf_page,
                        end_pdf_page=chapter.end_pdf_page,
                        confidence=StructureConfidence.CONFIDENT,
                        detection_method=chapter.detection_method,
                    )
                )

            chapter.topics = topics
