"""Criteria for judging whether a manufacturer could make indigenisation items.

Weights are deliberately equal. They are provisional until MSME owners and
buyers have told us which factors matter most.
"""

DEFENCE_INDIGENISATION_CONFIG = {
    "product_id": "defence_indigenisation",
    "criteria": {
        "process_capability": {
            "description": (
                "Company has manufacturing processes relevant to defence "
                "items, such as machining, casting, forging, moulding or "
                "electronics assembly."
            ),
            "weight": 10,
            "type": "weighted",
        },
        "materials_and_size_range": {
            "description": (
                "Source states the materials, sizes or tolerances the "
                "company works with."
            ),
            "weight": 10,
            "type": "weighted",
        },
        "quality_certification": {
            "description": (
                "Company holds a recognised quality approval, such as "
                "ISO 9001 or AS9100."
            ),
            "weight": 10,
            "type": "weighted",
        },
        "testing_capability": {
            "description": (
                "Company can test or inspect its products, in house or "
                "through a named laboratory."
            ),
            "weight": 10,
            "type": "weighted",
        },
        "related_supply_history": {
            "description": (
                "Company has supplied defence, aerospace, rail or another "
                "demanding sector."
            ),
            "weight": 10,
            "type": "weighted",
        },
        "production_capacity": {
            "description": (
                "Source gives evidence of production capacity, such as "
                "volumes, machines, floor area or workforce."
            ),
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
