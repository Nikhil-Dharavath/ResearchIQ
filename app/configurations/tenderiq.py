TENDERIQ_QUALIFICATION_CONFIG = {
    "product_id": "tenderiq",
    "criteria": {
        "solar_epc_fit": {
            "description": "Company operates in solar EPC.",
            "weight": 20,
            "type": "weighted",
        },
        "tender_activity": {
            "description": "Company participates in relevant tenders.",
            "weight": 25,
            "type": "weighted",
        },
        "recurring_tender_participation": {
            "description": "Company repeatedly participates in tenders.",
            "weight": 20,
            "type": "weighted",
        },
        "dedicated_bidding_team": {
            "description": "Company has a dedicated bidding or tender management function.",
            "weight": 15,
            "type": "weighted",
        },
        "epc_execution_capability": {
            "description": "Company has EPC project execution capabilities.",
            "weight": 10,
            "type": "weighted",
        },
        "indian_market_presence": {
            "description": "Company operates in the Indian market.",
            "weight": 10,
            "type": "weighted",
        },
    },
    "thresholds": {
        "insufficient_evidence_coverage": 50,
        "high": 70,
        "medium": 40,
    },
}