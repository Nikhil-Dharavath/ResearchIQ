
SUNPEAK_SOURCE = """
Company: SunPeak Energy

SunPeak Energy is an Indian solar EPC company.

The company has completed 25 MW of commercial and
industrial rooftop solar projects.

Its services include engineering, procurement,
installation and commissioning of solar systems.

The company operates from Hyderabad.

The supplied material does not mention government
tender participation or the existence of a dedicated
bidding team.
"""


SUNPEAK_BENCHMARK = {
    "case_id": "SUNPEAK-001",
    "company_name": "SunPeak Energy",
    "product_id": "tenderiq",

    "source_material": SUNPEAK_SOURCE,

    "expected_findings": [
        {
            "finding_id": "EF-01",
            "claim": (
                "SunPeak Energy operates as an Indian "
                "solar EPC company."
            ),
            "evidence_quote": (
                "SunPeak Energy is an Indian solar EPC company."
            ),
            "expected_mappings": [
                {
                    "criterion": "solar_epc_fit",
                    "evidence_direction": "supports",
                },
                {
                    "criterion": "indian_market_presence",
                    "evidence_direction": "supports",
                },
            ],
            "evidence_type": "explicit_business_identity",
        },
        {
            "finding_id": "EF-02",
            "claim": (
                "SunPeak Energy has completed 25 MW of "
                "commercial and industrial rooftop "
                "solar projects."
            ),
            "evidence_quote": (
                "The company has completed 25 MW of "
                "commercial and industrial rooftop "
                "solar projects."
            ),
            "expected_mappings": [
                {
                    "criterion": "solar_epc_fit",
                    "evidence_direction": "supports",
                },
                {
                    "criterion": "epc_execution_capability",
                    "evidence_direction": "supports",
                },
            ],
            "evidence_type": "demonstrated_execution",
        },
        {
            "finding_id": "EF-03",
            "claim": (
                "SunPeak Energy offers engineering, "
                "procurement, installation and "
                "commissioning services for solar systems."
            ),
            "evidence_quote": (
                "Its services include engineering, "
                "procurement, installation and "
                "commissioning of solar systems."
            ),
            "expected_mappings": [
                {
                    "criterion": "epc_execution_capability",
                    "evidence_direction": "supports",
                },
            ],
            "evidence_type": "stated_service_capability",
            "annotation": (
                "Supports stated service capabilities. "
                "Does not independently establish "
                "successful project execution."
            ),
        },
    ],

    "expected_criterion_states": {
        "solar_epc_fit": "supports",
        "tender_activity": "no_evidence",
        "recurring_tender_participation": "no_evidence",
        "dedicated_bidding_team": "no_evidence",
        "epc_execution_capability": "supports",
        "indian_market_presence": "supports",
    },

    "prohibited_inferences": [
        "The company has successfully executed government tenders.",
        "The company has a dedicated bidding team.",
        "The company repeatedly participates in government tenders.",
        "Offering EPC services independently proves completed projects.",
    ],
}
