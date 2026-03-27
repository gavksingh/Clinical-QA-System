"""PubMed E-utilities adapter (ESearch + EFetch)."""

import logging

import httpx
from lxml import etree

from app.config import get_settings
from app.adapters.base import BaseAdapter
from app.models.schemas import ParsedQuery, SourceResult
from app.utils.cache import get_cached, make_cache_key, set_cached, source_cache
from app.utils.rate_limiter import pubmed_limiter

logger = logging.getLogger(__name__)


class PubMedAdapter(BaseAdapter):
    """Adapter for PubMed via NCBI E-utilities (ESearch + EFetch)."""

    @property
    def source_name(self) -> str:
        return "pubmed"

    async def search(self, query: ParsedQuery, max_results: int = 20) -> list[SourceResult]:
        """Search PubMed: ESearch for PMIDs, then EFetch for article details."""
        search_term = self._build_search_term(query)

        cache_key = make_cache_key("pm", {"term": search_term, "max": max_results})
        cached = get_cached(source_cache, cache_key)
        if cached is not None:
            logger.debug("PubMed cache hit: %s", cache_key)
            return cached

        # Step 1: ESearch to get PMIDs
        pmids = await self._esearch(search_term, max_results)
        if not pmids:
            logger.info("PubMed ESearch returned no results for: %s", search_term)
            return []

        # Step 2: EFetch to get article details
        results = await self._efetch(pmids)

        set_cached(source_cache, cache_key, results)
        logger.info("PubMed returned %d results", len(results))
        return results

    def _build_search_term(self, query: ParsedQuery) -> str:
        """Build PubMed search term from parsed query.

        Combines condition and intervention with AND using free-text search.
        PubMed's automatic term mapping handles MeSH expansion internally.
        """
        parts = []
        if query.condition:
            parts.append(query.condition)
        if query.intervention:
            parts.append(query.intervention)

        if not parts:
            return query.original_question

        return " AND ".join(parts)

    async def _esearch(self, term: str, max_results: int) -> list[str]:
        """Run ESearch to get a list of PMIDs."""
        settings = get_settings()
        params: dict = {
            "db": "pubmed",
            "term": term,
            "retmode": "json",
            "retmax": max_results,
            "sort": "relevance",
        }
        if settings.ncbi_api_key:
            params["api_key"] = settings.ncbi_api_key

        await pubmed_limiter.acquire()

        try:
            response = await self.http_client.get(
                f"{settings.pubmed_base_url}/esearch.fcgi",
                params=params,
                timeout=settings.external_api_timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("PubMed ESearch error: %s", exc)
            return []

        data = response.json()
        return data.get("esearchresult", {}).get("idlist", [])

    async def _efetch(self, pmids: list[str]) -> list[SourceResult]:
        """Fetch article details for a list of PMIDs via EFetch XML."""
        settings = get_settings()
        params: dict = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "rettype": "abstract",
        }
        if settings.ncbi_api_key:
            params["api_key"] = settings.ncbi_api_key

        await pubmed_limiter.acquire()

        try:
            response = await self.http_client.get(
                f"{settings.pubmed_base_url}/efetch.fcgi",
                params=params,
                timeout=settings.external_api_timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("PubMed EFetch error: %s", exc)
            return []

        return self._parse_xml(response.content)

    def _parse_xml(self, xml_content: bytes) -> list[SourceResult]:
        """Parse PubMed EFetch XML response into SourceResult objects."""
        results = []
        try:
            root = etree.fromstring(xml_content)
        except etree.XMLSyntaxError as exc:
            logger.error("Failed to parse PubMed XML: %s", exc)
            return []

        for article in root.findall(".//PubmedArticle"):
            try:
                result = self._parse_article(article)
                if result:
                    results.append(result)
            except Exception as exc:
                logger.warning("Failed to parse PubMed article: %s", exc)

        return results

    def _parse_article(self, article) -> SourceResult | None:
        """Parse a single PubmedArticle XML element."""
        medline = article.find(".//MedlineCitation")
        if medline is None:
            return None

        # PMID
        pmid_el = medline.find(".//PMID")
        pmid = pmid_el.text if pmid_el is not None else ""
        if not pmid:
            return None

        # Article details
        article_el = medline.find(".//Article")
        if article_el is None:
            return None

        # Title
        title_el = article_el.find(".//ArticleTitle")
        title = title_el.text if title_el is not None else "Untitled"

        # Abstract
        abstract_parts = []
        for abstract_text in article_el.findall(".//Abstract/AbstractText"):
            label = abstract_text.get("Label", "")
            text = abstract_text.text or ""
            if label:
                abstract_parts.append(f"{label}: {text}")
            else:
                abstract_parts.append(text)
        abstract = " ".join(abstract_parts)

        # Journal
        journal_el = article_el.find(".//Journal/Title")
        journal = journal_el.text if journal_el is not None else ""

        # Authors
        authors = []
        for author in article_el.findall(".//AuthorList/Author"):
            last = author.findtext("LastName", "")
            initials = author.findtext("Initials", "")
            if last:
                authors.append(f"{last} {initials}".strip())

        # Publication date
        pub_date = article_el.find(".//Journal/JournalIssue/PubDate")
        date_str = ""
        if pub_date is not None:
            year = pub_date.findtext("Year", "")
            month = pub_date.findtext("Month", "")
            date_str = f"{year} {month}".strip()

        # DOI
        doi = ""
        for id_el in article.findall(".//PubmedData/ArticleIdList/ArticleId"):
            if id_el.get("IdType") == "doi":
                doi = id_el.text or ""
                break

        snippet = abstract[:500] if abstract else ""

        return SourceResult(
            source_type="pubmed",
            external_id=pmid,
            title=title,
            url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            snippet=snippet,
            metadata={
                "journal": journal,
                "authors": authors[:5],  # Limit to first 5 authors
                "publication_date": date_str,
                "doi": doi,
                "abstract": abstract,
            },
        )
