"""ClinicalTrials.gov API v2 adapter."""

import logging

import httpx

from app.config import get_settings
from app.adapters.base import BaseAdapter
from app.models.schemas import ParsedQuery, SourceResult
from app.utils.cache import get_cached, make_cache_key, set_cached, source_cache
from app.utils.rate_limiter import clinicaltrials_limiter

logger = logging.getLogger(__name__)

FIELDS = (
    "NCTId,BriefTitle,OverallStatus,Phase,EnrollmentCount,"
    "StartDate,Condition,InterventionName,LeadSponsorName,"
    "BriefSummary,StudyType"
)


class ClinicalTrialsAdapter(BaseAdapter):
    """Adapter for ClinicalTrials.gov API v2."""

    @property
    def source_name(self) -> str:
        return "clinicaltrials"

    async def search(self, query: ParsedQuery, max_results: int = 20) -> list[SourceResult]:
        """Search ClinicalTrials.gov for studies matching the query."""
        settings = get_settings()
        params = self._build_params(query, max_results)

        cache_key = make_cache_key("ct", params)
        cached = get_cached(source_cache, cache_key)
        if cached is not None:
            logger.debug("ClinicalTrials cache hit: %s", cache_key)
            return cached

        await clinicaltrials_limiter.acquire()

        try:
            response = await self.http_client.get(
                f"{settings.clinicaltrials_base_url}/studies",
                params=params,
                timeout=settings.external_api_timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("ClinicalTrials.gov API error: %s", exc)
            return []

        data = response.json()
        studies = data.get("studies", [])
        results = [self._parse_study(study) for study in studies]
        results = [r for r in results if r is not None]

        set_cached(source_cache, cache_key, results)
        logger.info("ClinicalTrials.gov returned %d results", len(results))
        return results

    def _build_params(self, query: ParsedQuery, max_results: int) -> dict:
        """Build API query parameters from parsed query."""
        params: dict = {
            "format": "json",
            "pageSize": max_results,
            "fields": FIELDS,
        }

        # Build condition query
        if query.condition:
            params["query.cond"] = query.condition

        # Build intervention query
        if query.intervention:
            params["query.intr"] = query.intervention

        # If neither condition nor intervention, use original question as general term
        if not query.condition and not query.intervention:
            params["query.term"] = query.original_question

        # Phase filter
        if query.study_phase:
            params["filter.phase"] = query.study_phase

        return params

    def _parse_study(self, study: dict) -> SourceResult | None:
        """Parse a single study from the API response into a SourceResult."""
        try:
            proto = study.get("protocolSection", {})
            ident = proto.get("identificationModule", {})
            status_mod = proto.get("statusModule", {})
            design = proto.get("designModule", {})
            desc = proto.get("descriptionModule", {})
            conditions_mod = proto.get("conditionsModule", {})
            interventions_mod = proto.get("armsInterventionsModule", {})
            sponsor_mod = proto.get("sponsorCollaboratorsModule", {})

            nct_id = ident.get("nctId", "")
            title = ident.get("briefTitle", "Untitled Study")

            # Build snippet from available data
            snippet_parts = []
            overall_status = status_mod.get("overallStatus", "")
            if overall_status:
                snippet_parts.append(f"Status: {overall_status}")

            phases = design.get("phases", [])
            if phases:
                snippet_parts.append(f"Phase: {', '.join(phases)}")

            enrollment_info = design.get("enrollmentInfo", {})
            if enrollment_info.get("count"):
                snippet_parts.append(f"Enrollment: {enrollment_info['count']}")

            conditions = conditions_mod.get("conditions", [])
            if conditions:
                snippet_parts.append(f"Conditions: {', '.join(conditions[:3])}")

            interventions = interventions_mod.get("interventions", [])
            intervention_names = [i.get("name", "") for i in interventions if i.get("name")]
            if intervention_names:
                snippet_parts.append(f"Interventions: {', '.join(intervention_names[:3])}")

            brief_summary = desc.get("briefSummary", "")
            if brief_summary:
                snippet_parts.append(brief_summary[:300])

            lead_sponsor = sponsor_mod.get("leadSponsor", {})

            return SourceResult(
                source_type="clinicaltrials",
                external_id=nct_id,
                title=title,
                url=f"https://clinicaltrials.gov/study/{nct_id}",
                snippet=" | ".join(snippet_parts),
                metadata={
                    "overall_status": overall_status,
                    "phases": phases,
                    "enrollment": enrollment_info.get("count"),
                    "conditions": conditions,
                    "interventions": intervention_names,
                    "lead_sponsor": lead_sponsor.get("name", ""),
                    "start_date": status_mod.get("startDateStruct", {}).get("date", ""),
                },
            )
        except Exception as exc:
            logger.warning("Failed to parse ClinicalTrials study: %s", exc)
            return None
